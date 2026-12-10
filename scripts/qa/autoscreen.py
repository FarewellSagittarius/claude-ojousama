"""Automatic first gate for a generated take (12-10). Looks at each eye separately, frame by frame.
python autoscreen.py clip.webm [--blinks lo-hi] [--long N] [--seam] [-v]
  --blinks lo-hi  allowed number of short closures (default 0-1)
  --long N        allowed number of long, designed closures (hmph, ^^ smile, sipping tea...; default 0)
  --seam          loop: nothing may close in the first 3 / last 9 frames
Flags (exit 1): WINK (one eye shut, the other open), SLOW (closure 4+ frames when no long one is allowed),
COUNT (too many closures), LIDS (half-closed 5+ frames in a row), POP (one-frame jump: a prop appearing
out of nothing), SEAM. Exit 0 = worth a human look; it never replaces the frame-by-frame sheet (ACCEPTANCE).
Eye openness = how many pixel rows of each eye hold dark pixels (open: lashes + pupil, tall; shut: one thin line),
relative to the clip's open-eyed level. The band follows the top of the head, so a lowered head reads low:
clips where she looks down (think, write) are reported but only WINK/POP fail them unless --strict."""
import subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image
W = np.array([.2126, .7152, .0722])
def decode(p):
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(p), str(d / "%03d.png")], check=True)
    return [np.asarray(Image.open(f).convert("RGBA")) for f in sorted(d.glob("*.png"))]
def eyes(f):
    al = f[..., 3] > 200; ys = np.nonzero(al.any(1))[0]; y0, h = ys.min(), ys.max() - ys.min()
    cx = int(np.median(np.nonzero(al[y0:y0 + int(h * .3)])[1]))
    a, b, hw, gap = y0 + int(h * .17), y0 + int(h * .30), int(h * .13), int(h * .012)
    # centre on the face, not the silhouette: the flower and bow on one side pull the silhouette's middle sideways
    row = f[a:b, max(0, cx - int(h * .3)): cx + int(h * .3)].astype(np.int16)
    skin = (row[..., 0] > 235) & (row[..., 1] > 210) & (row[..., 2] > 185) & (row[..., 3] > 200)
    if skin.sum() > 200: cx = max(0, cx - int(h * .3)) + int(np.median(np.nonzero(skin)[1]))
    out = []
    for x0, x1 in ((cx - hw, cx - gap), (cx + gap, cx + hw)):
        band = f[a:b, x0:x1]
        dark = ((band[..., :3].astype(np.float32) @ W) < 70) & (band[..., 3] > 200)
        out.append(int((dark.sum(1) >= h * .02).sum()))    # rows with a real run of dark pixels (lash line / pupil), not hair strands
    return out
def runs(mask):
    r, i = [], 0
    while i < len(mask):
        if mask[i]:
            j = i
            while j + 1 < len(mask) and mask[j + 1]: j += 1
            r.append((i, j)); i = j + 1
        else: i += 1
    return r
def screen(path, blinks=(0, 1), long=0, seam=False, strict=True, verbose=False):
    fr = decode(path); n = len(fr)
    e = np.array([eyes(f) for f in fr], dtype=float)
    base = np.maximum(np.percentile(e, 80, axis=0), 1)
    o = e / base                                            # 1 = open, ~0.3 = shut
    shut, half = o < 0.55, (o >= 0.55) & (o < 0.78)
    both, wink = shut.all(1), shut.any(1) & (o.max(1) > 0.8)
    flags = []
    for a, b in runs(wink): flags.append(f"WINK f{a}" + (f"-{b}" if b > a else ""))
    cl = runs(both | (shut.any(1) & ~wink))
    short = [r for r in cl if r[1] - r[0] + 1 <= 3]; longs = [r for r in cl if r[1] - r[0] + 1 > 3]
    if len(longs) > long: flags += [f"SLOW f{a}-{b}" for a, b in longs[long:]] if long == 0 else [f"COUNT {len(longs)} long closures"]
    if not blinks[0] <= len(short) <= blinks[1] and not (long and not short): flags.append(f"COUNT {len(short)} blinks (want {blinks[0]}-{blinks[1]})")
    for a, b in runs(half.any(1) & ~shut.any(1)):
        if b - a + 1 >= 5 and long == 0: flags.append(f"LIDS f{a}-{b}")
    if seam:
        for a, b in cl:
            if a < 3 or b > n - 10: flags.append(f"SEAM f{a}-{b}")
    # one-frame jumps (prop pops in/out): step much larger than its neighbours; step 0 of a clip is the hand-over
    d = np.array([np.abs(fr[i + 1][..., :3].astype(np.int16) - fr[i][..., :3]).mean() for i in range(n - 1)])
    med = float(np.median(d))
    for i in range(1, n - 2):
        if d[i] > 6 * max(med, 0.5) and d[i] > 2.2 * max(d[i - 1], d[i + 1]): flags.append(f"POP f{i + 1}")
    if not strict: flags = [x for x in flags if x.startswith(("WINK", "POP"))]
    if verbose:
        print(" ".join(f"{i}:{o[i, 0]:.1f}/{o[i, 1]:.1f}" for i in range(n)))
    print(f"{Path(path).name}: closures {[(a, b) for a, b in cl]} -> {'PASS' if not flags else 'FAIL ' + ', '.join(flags)}")
    return not flags
if __name__ == "__main__":
    a = sys.argv[1:]; kw = {}
    def opt(k, d=None):
        if k in a: i = a.index(k); v = a[i + 1]; del a[i:i + 2]; return v
        return d
    b = opt("--blinks", "0-1"); lo, _, hi = b.partition("-"); kw["blinks"] = (int(lo), int(hi or lo))
    kw["long"] = int(opt("--long", "0"))
    for f, k in (("--seam", "seam"), ("-v", "verbose")):
        if f in a: a.remove(f); kw[k] = True
    if "--lenient" in a: a.remove("--lenient"); kw["strict"] = False
    ok = all([screen(p, **kw) for p in a])
    sys.exit(0 if ok else 1)
