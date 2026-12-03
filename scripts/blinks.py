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
PLAN = {"idle": ((3.0, 6.0), 4), "talk": ((2.6, 5.0), 4), "think": ((6.0, 12.0), 4)}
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
    o = np.array([openness(f) for f in fr]); med = np.median(o)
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
    (lo, hi), rep = PLAN.get(name, ((3.0, 6.0), 4))       # other resting states: like idle
    usable = [k for k, (a, b) in enumerate(runs) if b - a + 1 <= MAXLEN + 2]
    # every slot occurrence across the copies; pick which ones get a blink: gaps within [lo*0.75, hi*1.25]
    # (wrap included), rate inside the plan, as irregular as possible (std of the gaps), deterministic seed
    occ = [(c, j) for c in range(rep) for j, s in enumerate(seq) if isinstance(s, tuple) and s[1] in usable]
    def times(sel):
        t, ev = 0, []
        for c in range(rep):
            for j, s in enumerate(seq):
                if isinstance(s, tuple):
                    if (c, j) in sel: ev.append(t / fps); t += runs[s[1]][1] - runs[s[1]][0] + 1
                else: t += 1
        return ev, t / fps
    rng = random.Random(sum(map(ord, name))); best, bscore = set(), -1
    for _ in range(4000):
        sel = {o for o in occ if rng.random() < 0.5}
        ev, tot = times(sel)
        if not ev: continue
        g = np.diff(ev + [ev[0] + tot])
        if g.min() < lo * 0.75 or g.max() > hi * 1.25: continue
        rate = len(ev) / tot * 60
        if not (60 / hi <= rate <= 60 / lo): continue
        sc = g.std() + 0.01 * rng.random()
        if sc > bscore: best, bscore = sel, sc
    out, events, keys = [], [], []
    for c in range(rep):
        keys.append(round(len(out) / fps, 4))         # frame 0 of the original = the keyframe pose: hand-over points
        for j, s in enumerate(seq):
            if isinstance(s, tuple):
                a, b = runs[s[1]]
                if (c, j) in best:
                    events.append(round(len(out) / fps, 2)); out.extend(fr[a:b + 1])
                elif out:                                      # blink skipped: soften the joint over one frame
                    out[-1] = blend(out[-1], fr[(b + 1) % n], 0.35)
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
