# RETIRED 12-03: blinks are set at generation time (clip_prompts.json state#N, scripts/qa/blink_count.py),
# not edited afterwards. Kept for reference only.
"""Natural blink rate for standing loops without regenerating anything (user 12-03: 5 s loops blinked 3x =
36/min, about twice a person; one idle blink lasted 9 frames = 0.56 s).

People blink ~15-20/min at rest, ~20-26 talking, 4-8 reading; one blink ~0.1-0.4 s (2-4 frames at 16 fps).

From the generated loop's frames:
  1. find the blinks (eye openness = dark iris/pupil pixels in the eye band, vs the loop's median)
  2. the 'open' loop = all frames minus the blink frames (each cut joined with a 1-frame cross-fade)
  3. a longer loop (REPEAT copies of the open loop) with blinks put back only at chosen cut points, so the
     gaps are irregular and match RATE; blinks longer than MAXLEN frames are never used
The result replaces the clip's original in the tone pipeline (outputs/blink_src/<name>.webm, which
tone.py prefers), so re-toning keeps it. Originals stay in outputs/tone_bak.
python scripts/blinks.py idle talk think [--show]"""
import json, random, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image

R = Path(__file__).resolve().parents[1]; A = R / "assets" / "clips"
SRC = R / "outputs" / "blink_src"; SRC.mkdir(parents=True, exist_ok=True)
BAK = R / "outputs" / "tone_bak"
W = np.array([.2126, .7152, .0722])
# target seconds between blinks (min, max) and copies of the open loop in the long loop
PLAN = {"idle": ((2.6, 5.5), 4), "talk": ((2.6, 5.0), 4), "think": ((4.5, 12.0), 4)}   # docs/ACCEPTANCE.md blink gaps
MAXLEN = 5


def decode(p):
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(p), str(d / "%03d.png")], check=True)
    return [np.asarray(Image.open(f).convert("RGBA")) for f in sorted(d.glob("*.png"))]


def openness(f):
    al = f[..., 3] > 200; ys = np.nonzero(al.any(1))[0]; y0, h = ys.min(), ys.max() - ys.min()
    cx = int(np.median(np.nonzero(al[y0:y0 + int(h * .3)])[1]))
    band = f[y0 + int(h * .21): y0 + int(h * .30), cx - int(h * .13): cx + int(h * .13)]
    y = band[..., :3].astype(np.float32) @ W
    return float(((y < 70) & (band[..., 3] > 200)).sum())


def find_blinks(fr):
    # baseline = the larger of the clip median and the keyframe ends (eyes open by design): talk_x4 kept ^^ smile-closed eyes for
    # f11-56, so its median was "closed" and the long closure went unseen (12-04)
    o = np.array([openness(f) for f in fr]); med = max(float(np.median(o)), float(np.median(np.r_[o[:3], o[-3:]])))
    closed = o < 0.72 * med
    runs, i = [], 0
    while i < len(fr):
        if closed[i]:
            j = i
            while j + 1 < len(fr) and closed[j + 1]: j += 1
            a, b = max(0, i - 1), min(len(fr) - 1, j + 1)        # include the half-closed frames either side
            if runs and a <= runs[-1][1]: runs[-1] = (runs[-1][0], b)
            else: runs.append((a, b))
            i = j + 1
        else:
            i += 1
    return runs, o / med


def eye_box(f):
    al = f[..., 3] > 200; ys = np.nonzero(al.any(1))[0]; y0, h = ys.min(), ys.max() - ys.min()
    cx = int(np.median(np.nonzero(al[y0:y0 + int(h * .3)])[1]))
    return y0 + int(h * .19), y0 + int(h * .32), cx - int(h * .15), cx + int(h * .15)


def open_eyes(fr, a, b):
    """frames a..b (a skipped blink) with the eye band taken from the nearest open frame (a-1 or b+1).
    The open frame is aligned by an integer shift search on the ring around the band (the band itself
    differs: open vs closed eyes), then pasted through a feathered rectangle. Every body/hair frame stays."""
    import cv2
    n = len(fr); out = []
    for i in range(a, b + 1):
        src = fr[a - 1] if (i - a) <= (b - a) / 2 else fr[(b + 1) % n]
        cur = fr[i]
        y0, y1, x0, x1 = eye_box(cur)
        k = max(4, (y1 - y0) // 4)                     # solid paste covers the band + k, feathered outside it only
        y0, y1, x0, x1 = y0 - k, y1 + k, x0 - k, x1 + k
        p = (y1 - y0) // 2; R = 10
        ya, yb, xa, xb = y0 - p, y1 + p, x0 - p, x1 + p
        ring = np.ones((yb - ya, xb - xa), bool); ring[p:p + y1 - y0, p:p + x1 - x0] = False
        c = cur[ya:yb, xa:xb, :3].astype(np.float32)
        best = None
        for dy in range(-R, R + 1):
            for dx in range(-R, R + 1):
                s = src[ya - dy:yb - dy, xa - dx:xb - dx, :3].astype(np.float32)
                e = float(np.abs(s - c)[ring].mean())
                if best is None or e < best[0]: best = (e, dx, dy)
        _, dx, dy = best
        sh = np.roll(src, (dy, dx), axis=(0, 1))
        m = np.zeros(cur.shape[:2], np.float32)
        m[y0:y1, x0:x1] = 1
        m = cv2.dilate(m, np.ones((k, k), np.uint8))
        m = cv2.GaussianBlur(m, (0, 0), k / 3)
        m[y0:y1, x0:x1] = 1
        m = m[..., None]
        o = cur.copy()
        o[..., :3] = (sh[..., :3] * m + cur[..., :3] * (1 - m)).round().astype(np.uint8)
        out.append(o)
    return out

def blend(a, b, t):
    return (a.astype(np.float32) * (1 - t) + b.astype(np.float32) * t).round().astype(np.uint8)


def build(name, show=False):
    src = BAK / f"{name}.webm" if (BAK / f"{name}.webm").exists() else A / f"{name}.webm"
    fr = decode(src); n = len(fr); fps = 16
    runs, op = find_blinks(fr)
    print(f"{name}: {n} frames, blinks {runs}  (openness min per run: {[round(float(op[a:b+1].min()), 2) for a, b in runs]})")
    if show: return
    cut = set(i for a, b in runs for i in range(a, b + 1))
    # open loop: list of (frame index) with slot markers where a blink was removed
    seq = []
    for i in range(n):
        if i in cut:
            if not seq or seq[-1] != ("slot", runs_index(runs, i)): seq.append(("slot", runs_index(runs, i)))
            continue
        seq.append(i)
    (lo, hi), rep = PLAN.get(name, ((2.6, 5.5), 4))       # other resting states: like idle
    usable = [k for k, (a, b) in enumerate(runs) if b - a + 1 <= MAXLEN + 2]
    # every slot occurrence across the copies; pick which ones get a blink: gaps within [lo*0.75, hi*1.25]
    # (wrap included), rate inside the plan, as irregular as possible (std of the gaps), deterministic seed
    # a slot whose cut would jump (she moves during that blink: frame before vs after differ by > 2x a normal
    # step) must keep its blink every time; skipping it showed as a ghosted double frame (12-03 shy f55)
    def step(x, y):
        m = (x[..., 3] > 128) | (y[..., 3] > 128)
        return float(np.abs(x[..., :3].astype(np.int16) - y[..., :3].astype(np.int16))[m].mean())
    med = np.median([step(fr[i - 1], fr[i]) for i in range(n)])
    # compare each cut with what a normal span of the same length moves (non-blink frames): 12-03 only shy
    # (61,64) stood out (4.9 vs 2.5); every other cut was within 1.4x of its own baseline
    ratio = {k: step(fr[a - 1], fr[(b + 1) % n]) / med for k, (a, b) in enumerate(runs)}
    forced = set()      # skipped blinks whose cut would jump are painted open (open_eyes), none has to stay
    print("  cut step / normal step per slot: " + ", ".join(f"{k}:{r:.2f}" for k, r in ratio.items()))
    if forced: print(f"  slots that must keep their blink (cut would jump): {sorted(forced)}")
    occ = [(c, j) for c in range(rep) for j, s in enumerate(seq) if isinstance(s, tuple) and s[1] in usable]
    must = {(c, j) for c, j in occ if seq[j][1] in forced}
    def times(sel):
        t, ev = 0, []
        for c in range(rep):
            for j, s in enumerate(seq):
                if isinstance(s, tuple):
                    if (c, j) in sel: ev.append(t / fps)
                    if (c, j) in sel or ratio[s[1]] > 2.0: t += runs[s[1]][1] - runs[s[1]][0] + 1
                else: t += 1
        return ev, t / fps
    rng = random.Random(sum(map(ord, name))); best, bscore = set(), -1
    import itertools
    free = [o for o in occ if o not in must]
    cands = (set(c) | must for r in range(len(free) + 1) for c in itertools.combinations(free, r)) \
        if len(free) <= 16 else ({o for o in free if rng.random() < 0.5} | must for _ in range(20000))
    for sel in cands:                                   # exhaustive: 4000 random draws missed the only good plans
        ev, tot = times(sel)
        if not ev: continue
        g = np.diff(ev + [ev[0] + tot])
        # gaps: ACCEPTANCE range, an occasional longer pause allowed (people do pause); irregular and not too sparse
        if g.min() < lo * 0.9 or g.max() > min(hi * 1.25, hi + 1.5): continue
        rate = len(ev) / tot * 60
        if not (60 / hi <= rate <= 60 / lo): continue
        sc = g.std() + 0.1 * rate + 0.01 * rng.random()
        if sc > bscore: best, bscore = sel, sc
    if not best:
        print("  no plan fits the constraints with the forced slots: keeping every blink"); best = set(occ)
    out, events, keys = [], [], []
    for c in range(rep):
        keys.append(round(len(out) / fps, 4))         # frame 0 of the original = the keyframe pose: hand-over points
        for j, s in enumerate(seq):
            if isinstance(s, tuple):
                a, b = runs[s[1]]
                if (c, j) in best:
                    events.append(round(len(out) / fps, 2)); out.extend(fr[a:b + 1])
                elif ratio[s[1]] > 2.0:
                    # cutting this blink out would squeeze its motion into one step (> 2x a normal step): keep
                    # every frame and paint the eyes open instead. (12-03: a cross-fade at the cut ghosted the hair)
                    out.extend(open_eyes(fr, a, b))
                # otherwise plain cut
                continue
            out.append(fr[s])
    total = len(out) / fps
    gaps = np.diff(events + [events[0] + total]) if events else []
    print(f"  -> {len(out)} frames ({total:.1f} s), blinks at {events} s, gaps {np.round(gaps, 2).tolist()}, "
          f"{len(events) / total * 60:.0f}/min")
    dst = SRC / f"{name}.webm"
    if "--meta" in sys.argv: return meta(name, len(out), events, keys)
    d = Path(tempfile.mkdtemp())
    for i, f in enumerate(out): Image.fromarray(f, "RGBA").save(d / f"{i:04d}.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(d / "%04d.png"),
                    "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "20", "-row-mt", "1",
                    "-auto-alt-ref", "0", str(dst)], check=True)
    meta(name, len(out), events, keys)
    return dst


def meta(name, frames, events, keys):
    """keys_at: times where the loop shows the original frame 0 (keyframe pose). The pet hands over to
    transitions / acts there, not only at the (now 16 s) wrap."""
    mp = A / "clips.json"; cj = json.loads(mp.read_text(encoding="utf-8"))
    cj[name].update({"frames": frames, "blinks_at": events, "keys_at": keys, "blink_edit": True})
    mp.write_text(json.dumps(cj, indent=1), encoding="utf-8")
    print(f"  keys_at {keys}")


def runs_index(runs, i):
    return next(k for k, (a, b) in enumerate(runs) if a <= i <= b)


if __name__ == "__main__":
    show = "--show" in sys.argv
    for nm in [a for a in sys.argv[1:] if not a.startswith("--")]: build(nm, show)
