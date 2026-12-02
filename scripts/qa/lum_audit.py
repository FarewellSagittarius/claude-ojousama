"""Brightness continuity: per-frame figure luminance of a loop, and the luminance at every junction with it.
python lum_audit.py idle [think ...]
Luminance = mean Rec.709 Y of opaque figure pixels, measured on the torso+skirt band (y 35-85 % of the figure,
face/eyes excluded so blinks don't count). Prints loop min/max/step and, for each transition touching the loop,
loop-end vs trans-start and trans-end vs loop-start differences."""
import json, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image

R = Path(__file__).resolve().parents[2]; A = R / "assets" / "clips"
_cache = {}
def frames(p):
    if p in _cache: return _cache[p]
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(p), str(d / "%03d.png")], check=True)
    _cache[p] = sorted(d.glob("*.png")); return _cache[p]
def lum(png):
    a = np.asarray(Image.open(png).convert("RGBA")).astype(np.float32)
    m = a[..., 3] > 200
    ys = np.nonzero(m.any(1))[0]; y0, y1 = ys.min(), ys.max(); h = y1 - y0
    band = np.zeros_like(m); band[y0 + int(h * .35): y0 + int(h * .85)] = True
    mm = m & band
    rgb = a[..., :3][mm]
    return float((rgb @ np.array([.2126, .7152, .0722])).mean()), rgb.mean(0)
tj = json.loads((A / "trans" / "trans.json").read_text(encoding="utf-8"))
for st in sys.argv[1:]:
    fl = frames(A / f"{st}.webm"); L = np.array([lum(f)[0] for f in fl])
    st_ = np.abs(np.diff(L))
    print(f"{st}: n={len(L)} Y min {L.min():.2f} max {L.max():.2f} range {L.ptp():.2f}  max step {st_.max():.2f} at f{st_.argmax()+1}"
          f"  seam step {abs(L[-1]-L[0]):.2f}")
    print("  per-frame Y:", " ".join(f"{v:.1f}" for v in L))
    for name in sorted(tj):
        a_, b_ = name.split("__")
        if st not in (a_, b_): continue
        tf = frames(A / "trans" / f"{name}.webm")
        if a_ == st:
            d = lum(tf[0])[0] - L[-1]; e = None
            if (A / f"{b_}.webm").exists(): e = lum(frames(A / f"{b_}.webm")[0])[0] - lum(tf[-1])[0]
            print(f"  {name:24s} start {d:+6.2f}" + (f"   end->{b_} {e:+6.2f}" if e is not None else ""))
        else:
            d = L[0] - lum(tf[-1])[0]; e = None
            if (A / f"{a_}.webm").exists(): e = lum(tf[0])[0] - lum(frames(A / f"{a_}.webm")[-1])[0]
            print(f"  {name:24s} end   {d:+6.2f}" + (f"   start<-{a_} {e:+6.2f}" if e is not None else ""))
