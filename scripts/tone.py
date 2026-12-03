"""One exposure/tint for every clip (12-02: idle was visibly darker and redder than every other state).

Mean brightness depends on the pose (the book in front of the white dress darkens idle), so the yardstick is
her orange hair, the same material in every state.
  loops        one constant per-channel gain per clip: median hair colour over the whole loop -> TARGET
               (constant, so nothing inside the loop or at its seam changes)
  transitions  per-frame hair gain, heavily smoothed (removes Wan's slow brightening during the run), then
  and act_*    the ends are matched exactly to the toned neighbouring loops (body-band mean/spread transform
               at frame 0 vs loop a's last frame and at the last frame vs loop b's first, smoothstep between)
Works from untouched originals (outputs/relight_bak/ or outputs/tone_bak/), so it can be re-run any time,
e.g. after a new loop is installed (run with no arguments: loops first, then everything that touches them).
python scripts/tone.py [--check] [name ...]"""
import json, shutil, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matte import bleed  # noqa: E402

R = Path(__file__).resolve().parents[1]
A = R / "assets" / "clips"
BAK = R / "outputs" / "tone_bak"; BAK.mkdir(parents=True, exist_ok=True)
RBAK = R / "outputs" / "relight_bak"
TARGET = np.array([220., 116., 68.])   # median hair colour across the states (12-02); chibi_base.png is 215/115/73
W = np.array([.2126, .7152, .0722])
TY = float(TARGET @ W)                 # 134.6: hair luminance every clip is brought to (brightness only;
                                       # per-channel gains from the hair tinted the white dress pink/yellow)
SMOOTH = 3                             # transitions snap onto the end keyframe in the last ~4 frames: follow it


def decode(p):
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(p), str(d / "%03d.png")], check=True)
    return [np.asarray(Image.open(f).convert("RGBA")) for f in sorted(d.glob("*.png"))]


def hair(f):
    a = f.astype(np.float32); r, g, b, al = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    mx = np.maximum(np.maximum(r, g), b); mn = np.minimum(np.minimum(r, g), b)
    m = (al > 230) & (r > g) & (g > b) & ((mx - mn) / (mx + 1e-3) > .55) & (r > 150) & ((g - b) > 25)
    return np.median(a[..., :3][m], 0) if m.sum() > 500 else None


def body(f):
    m = f[..., 3] > 230
    ys = np.nonzero(m.any(1))[0]; y0, y1 = ys.min(), ys.max(); h = y1 - y0
    band = np.zeros_like(m); band[y0 + int(h * .35): y0 + int(h * .85)] = True
    px = f[..., :3][m & band].astype(np.float32)
    return px.mean(0), px.std(0) + 1e-3


def smooth(g):
    n = len(g); k = min(SMOOTH, n if n % 2 else n - 1); pad = k // 2
    ext = np.concatenate([g[:1].repeat(pad, 0), g, g[-1:].repeat(pad, 0)])
    return np.stack([np.convolve(ext[:, c], np.ones(k) / k, "valid") for c in range(3)], 1)


def originals(rel):
    bs = R / "outputs" / "blink_src" / rel          # scripts/blinks.py: same frames, natural blink rate
    if bs.exists(): return bs
    rb = RBAK / rel.replace("/", "__")
    if rb.exists(): return rb
    tb = BAK / rel.replace("/", "__")
    if not tb.exists(): shutil.copy2(A / rel, tb)
    return tb


def apply(frames, G, B):
    out = []
    for f, g, b in zip(frames, G, B):
        o = f.copy(); o[..., :3] = np.clip(f[..., :3].astype(np.float32) * g + b, 0, 255).astype(np.uint8); out.append(o)
    return out


def encode(frames, fps, dst):
    d = Path(tempfile.mkdtemp())
    for i, f in enumerate(frames): Image.fromarray(bleed(f), "RGBA").save(d / f"{i:03d}.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(d / "%03d.png"),
                    "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "24", "-row-mt", "1",
                    "-auto-alt-ref", "0", str(dst)], check=True)
    return decode(dst)


def hair_med(frames):
    hs = [h for h in (hair(f) for f in frames) if h is not None]
    return np.median(np.stack(hs), 0)


def flatten(fr):
    """Loops: the older ones are ~10 Y darker for ~1 s around the seam (frame 0 is the keyframe, Wan brightens
    away from it, the seam eases back) -> 'dark for a moment, then bright again' at every wrap (user 12-02).
    Lock the slow per-channel drift of the figure's mean to the loop's median; circular smoothing keeps the
    seam continuous and leaves fast changes (mouth, blinks, gestures) alone."""
    # measured on the hair only, brightness only: the whole-figure mean jumps when she blinks or opens her mouth,
    # and locking that dimmed the whole frame on every blink (user 12-02: 'you can see it in the hair')
    # 12-03: it isn't only exposure. Mid-loop the BLACKS lift (sleep: ribbon/skirt black 16 -> 48, idle 37 -> 44)
    # while hair and whites stay put: the blacks go milky and come back at every wrap. So: per-frame tone curve
    # (quantile mapping of the figure's pixels, per channel) onto frame 0 = the reviewed keyframe, the curves
    # smoothed over 3 frames circularly. Blinks/mouth are <1 % of the pixels and don't move the quantiles.
    Q = np.linspace(0.5, 99.5, 41)
    def quants(f):
        m = f[..., 3] > 230
        return np.stack([np.percentile(f[..., c][m], Q) for c in range(3)])          # 3 x 41
    qs = np.stack([quants(f) for f in fr]); ref = qs[0]
    qs = (np.roll(qs, 1, 0) + qs + np.roll(qs, -1, 0)) / 3
    out = []
    for f, q in zip(fr, qs):
        o = f.copy(); x = f[..., :3].astype(np.float32)
        for c in range(3):
            xs, ys_ = np.maximum.accumulate(q[c]), ref[c]
            xs = xs + np.arange(len(xs)) * 1e-3                                       # strictly increasing for interp
            y = np.interp(x[..., c], np.concatenate([[0], xs, [255]]), np.concatenate([[0], ys_, [255]]))
            o[..., c] = np.clip(y, 0, 255).astype(np.uint8)
        out.append(o)
    # second pass on the hair alone (brightness only): the whole-figure curve can still leave the hair 2-3 Y
    # brighter around the seam (12-03 talk d2: f75-f1), and the hair is what the eye tracks
    hs = [hair(f) for f in out]; ok = np.median(np.stack([h for h in hs if h is not None]), 0)
    ys = np.array([(h if h is not None else ok) @ W for h in hs])
    # 3-frame circular smoothing: per-frame gains followed the hair median's own noise and made the whole
    # figure step 2.6 Y frame to frame (tried 12-03, worse than the single-frame hair dip it removed)
    sm = np.convolve(np.concatenate([ys[-1:], ys, ys[:1]]), np.ones(3) / 3, "valid")
    g = np.clip(np.median(ys) / sm, 0.9, 1.1)
    # single-frame outliers: frame 0 (the keyframe image itself) sits ~4 Y brighter in the hair than the Wan
    # frames next to it -> one-frame flash at every loop start (12-03, talk/think). Pull such frames (and
    # only those, > 1.5 Y off their neighbours' median) onto that median.
    nb = np.median(np.stack([np.roll(ys, 1), ys, np.roll(ys, -1)]), 0)
    nb2 = (np.roll(ys, 1) + np.roll(ys, -1)) / 2
    out_ = np.abs(ys - nb2) > 1.5
    g = np.where(out_, np.clip(np.median(ys) / sm * (nb2 / ys), 0.9, 1.1), g)
    return apply(out, np.repeat(g[:, None], 3, 1), [np.zeros(3)] * len(out))


def whites(f):
    """median luminance of the near-white dress/sleeves (low saturation, bright, opaque)"""
    x = f.astype(np.float32); r, g, b, al = x[..., 0], x[..., 1], x[..., 2], x[..., 3]
    mx = np.maximum(np.maximum(r, g), b); mn = np.minimum(np.minimum(r, g), b)
    m = (al > 230) & (mx > 190) & ((mx - mn) / (mx + 1e-3) < 0.16)
    return float(np.median((x[..., :3][m]) @ W)) if m.sum() > 800 else np.nan


def tone_loop(rel, fps):
    fr = flatten(decode(originals(rel)))
    before = hair_med(fr)
    g = np.full(3, np.clip(TY / (before @ W), 0.85, 1.18))
    n = len(fr)
    out = encode(apply(fr, [g] * n, [np.zeros(3)] * n), fps, A / rel)
    corr = TY / (hair_med(out) @ W)                     # VP9 round-trip bias
    if abs(corr - 1) > 0.004:
        g = g * corr; out = encode(apply(fr, [g] * n, [np.zeros(3)] * n), fps, A / rel)
    print(f"{rel:32s} loop  hair Y {before @ W:6.1f} -> {hair_med(out) @ W:6.1f}  gain {np.round(g, 3)}", flush=True)


def xform(src, ref):
    (ms, ss), (mr, sr) = body(src), body(ref)
    g = np.clip(sr / ss, 0.85, 1.18)
    return g, mr - ms * g


def lum(f): return float(body(f)[0] @ W)


def tone_clip(rel, fps, before, after):
    """transition / act: de-drift on hair, then match the ends to the (already toned) neighbours"""
    fr = decode(originals(rel)); n = len(fr)
    hs = [hair(f) for f in fr]; ok = np.median(np.stack([h for h in hs if h is not None]), 0)
    y = np.stack([h if h is not None else ok for h in hs]) @ W
    G = smooth(np.repeat(np.clip(TY / y, 0.85, 1.18)[:, None], 3, 1))
    mid = apply(fr, G, [np.zeros(3)] * n)
    return tone_clip_curves(rel, fps, before, after, fr, mid)   # 12-03; the gain/offset match below is kept
                                                                 # for reference only (left hair/body off by ~4 Y)
    g0, b0 = xform(mid[0], before) if before is not None else (np.ones(3), np.zeros(3))
    g1, b1 = xform(mid[-1], after) if after is not None else (np.ones(3), np.zeros(3))
    w = np.array([(t * t * (3 - 2 * t)) for t in np.linspace(0, 1, n)])[:, None]
    for it in range(2):
        Gs = (g0 + (g1 - g0) * w) * G; Bs = b0 + (b1 - b0) * w
        out = encode(apply(fr, Gs, Bs), fps, A / rel)
        if it == 0:                                     # VP9 round-trip bias at the ends
            if before is not None: b0 = b0 + (body(before)[0] - body(out[0])[0])
            if after is not None: b1 = b1 + (body(after)[0] - body(out[-1])[0])
    # then the hair: matching the body band left the hair up to 4 Y off at the hand-over (12-03 on screen:
    # entering think/talk/idle dipped ~3 Y for a moment, then brightened). Brightness ramp on top, twice
    # (second pass removes the VP9 bias).
    hyf = lambda f: float(hair(f) @ W) if hair(f) is not None else None
    H = np.ones((n, 1))
    for it in range(2):
        h0 = hyf(before) / hyf(out[0]) if before is not None and hyf(out[0]) else 1.0
        h1 = hyf(after) / hyf(out[-1]) if after is not None and hyf(out[-1]) else 1.0
        if abs(h0 - 1) < 0.002 and abs(h1 - 1) < 0.002: break
        H = H * (h0 + (h1 - h0) * w)
        out = encode(apply(fr, Gs * H, Bs * H), fps, A / rel)
    rep = []
    if before is not None and hyf(out[0]): rep.append(f"hair start {hyf(out[0]) - hyf(before):+5.2f}")
    if after is not None and hyf(out[-1]): rep.append(f"hair end {hyf(out[-1]) - hyf(after):+5.2f}")
    if before is not None: rep.append(f"start {lum(fr[0]) - lum(before):+6.2f} -> {lum(out[0]) - lum(before):+5.2f}")
    if after is not None: rep.append(f"end {lum(fr[-1]) - lum(after):+6.2f} -> {lum(out[-1]) - lum(after):+5.2f}")
    hy = np.stack([h for h in (hair(f) for f in out) if h is not None]) @ W
    print(f"{rel:32s} clip  hair Y {hy.min():5.1f}..{hy.max():5.1f}  " + "  ".join(rep), flush=True)


QS = np.linspace(0.5, 99.5, 41)


def lut(src, ref):
    """per-channel tone curve (256-entry LUTs) mapping src's figure-pixel distribution onto ref's"""
    ms, mr = src[..., 3] > 230, ref[..., 3] > 230
    L = np.zeros((3, 256), np.float32); x = np.arange(256)
    for c in range(3):
        qs = np.maximum.accumulate(np.percentile(src[..., c][ms], QS)) + np.arange(len(QS)) * 1e-3
        qr = np.percentile(ref[..., c][mr], QS)
        L[c] = np.interp(x, np.concatenate([[0], qs, [255]]), np.concatenate([[0], qr, [255]]))
    return L


def tone_clip_curves(rel, fps, before, after, fr, mid):
    """12-03: a brightness/contrast match of the body band left the hair up to 4 Y off at the hand-over
    (on screen: entering think/talk/idle dipped ~3 Y, then brightened); matching the hair instead put the
    body 4.7 Y off. The end frame and the loop's frame 0 are the same pose, so match their whole tone
    curves: LUT(start) ramps into LUT(end) with a smoothstep. Second pass takes out the VP9 bias."""
    n = len(fr); ident = np.tile(np.arange(256, dtype=np.float32), (3, 1))
    L0 = lut(mid[0], before) if before is not None else ident
    L1 = lut(mid[-1], after) if after is not None else ident
    w = np.array([(t * t * (3 - 2 * t)) for t in np.linspace(0, 1, n)])
    def render(L0, L1):
        out = []
        for f, wi in zip(mid, w):
            L = (1 - wi) * L0 + wi * L1; o = f.copy()
            for c in range(3): o[..., c] = np.clip(L[c][f[..., c]], 0, 255).astype(np.uint8)
            out.append(o)
        return encode(out, fps, A / rel)
    out = render(L0, L1)
    # VP9 round trip: compose a correction curve from what came out vs the target
    if before is not None: L0 = np.stack([np.interp(L0[c], np.arange(256), lut(out[0], before)[c]) for c in range(3)])
    if after is not None: L1 = np.stack([np.interp(L1[c], np.arange(256), lut(out[-1], after)[c]) for c in range(3)])
    out = render(L0, L1)
    hyf = lambda f: float(hair(f) @ W) if hair(f) is not None else float("nan")
    rep = []
    if before is not None: rep.append(f"start hair {hyf(out[0]) - hyf(before):+5.2f} body {lum(out[0]) - lum(before):+5.2f}")
    if after is not None: rep.append(f"end hair {hyf(out[-1]) - hyf(after):+5.2f} body {lum(out[-1]) - lum(after):+5.2f}")
    hy = np.stack([h for h in (hair(f) for f in out) if h is not None]) @ W
    print(f"{rel:32s} clip  hair Y {hy.min():5.1f}..{hy.max():5.1f}  " + "  ".join(rep), flush=True)


def main():
    want = [a for a in sys.argv[1:] if not a.startswith("--")]
    cj = json.loads((A / "clips.json").read_text(encoding="utf-8"))
    tj = json.loads((A / "trans" / "trans.json").read_text(encoding="utf-8"))
    loops = [s for s in sorted(cj) if not s.startswith("act_") and (A / f"{s}.webm").exists()]
    acts = sorted(p.stem for p in A.glob("act_*.webm"))
    trans = [t for t in sorted(tj) if (A / "trans" / f"{t}.webm").exists()]
    if "--check" in sys.argv:
        for rel in [f"{s}.webm" for s in loops + acts] + [f"trans/{t}.webm" for t in trans]:
            if want and Path(rel).stem not in want: continue
            hy = np.stack([h for h in (hair(f) for f in decode(A / rel)) if h is not None]) @ W
            print(f"{rel:32s} hair Y {hy.mean():6.1f} [{hy.min():5.1f}..{hy.max():5.1f}]", flush=True)
        return
    sel = lambda name: not want or name in want
    for s in loops:
        if "--clips" in sys.argv: break      # transitions/acts only (loops already toned)
        if sel(s): tone_loop(f"{s}.webm", cj[s].get("fps", 16))
    cache = {}
    def lp(s):
        if s not in cache: cache[s] = decode(A / f"{s}.webm") if (A / f"{s}.webm").exists() else None
        return cache[s]
    for t in trans:
        a, b = t.split("__")
        if sel(t) or (want and (a in want or b in want)):
            la, lb = lp(a), lp(b)
            tone_clip(f"trans/{t}.webm", tj[t].get("fps", 16), la[-1] if la else None, lb[0] if lb else None)
    for s in acts:
        if sel(s) or (want and "idle" in want):
            idle = lp("idle")
            tone_clip(f"{s}.webm", cj.get(s, {}).get("fps", 16), idle[-1], idle[0])


if __name__ == "__main__":
    main()
