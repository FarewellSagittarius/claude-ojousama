"""Hair brightness on both sides of every hand-over (the thing the eye tracks; tone.py matches the body band):
python hair_junction.py [state ...]  -> per transition: loop a last / trans first, trans last / loop b first"""
import json, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image

R = Path(__file__).resolve().parents[2]; A = R / "assets" / "clips"
W = np.array([.2126, .7152, .0722]); _c = {}
def frames(p):
    if p not in _c:
        d = Path(tempfile.mkdtemp())
        subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(p), str(d / "%04d.png")], check=True)
        _c[p] = sorted(d.glob("*.png"))
    return _c[p]
def hy(png):
    a = np.asarray(Image.open(png).convert("RGBA")).astype(np.float32); r, g, b, al = (a[..., i] for i in range(4))
    mx = np.maximum(np.maximum(r, g), b); mn = np.minimum(np.minimum(r, g), b)
    m = (al > 230) & (r > g) & (g > b) & ((mx - mn) / (mx + 1e-3) > .55) & (r > 150) & ((g - b) > 25)
    return float(np.median((a[..., :3] @ W)[m]))
tj = json.loads((A / "trans" / "trans.json").read_text(encoding="utf-8"))
want = sys.argv[1:]
for t in sorted(tj):
    a, b = t.split("__")
    if want and a not in want and b not in want: continue
    tf = frames(A / "trans" / f"{t}.webm")
    s = e = None
    if (A / f"{a}.webm").exists(): s = hy(tf[0]) - hy(frames(A / f"{a}.webm")[-1])
    if (A / f"{b}.webm").exists(): e = hy(frames(A / f"{b}.webm")[0]) - hy(tf[-1])
    print(f"{t:26s} start {s if s is None else round(s, 2):>6}  end {e if e is None else round(e, 2):>6}")
