"""Per-frame luminance by region (head 0-35 %, body 35-85 %, whole figure) for clips:
python lum_regions.py idle think trans/think__idle ...   -> prints min/max/range and the per-frame head series"""
import subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image

R = Path(__file__).resolve().parents[2]; A = R / "assets" / "clips"
W = np.array([.2126, .7152, .0722])
def frames(p):
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(p), str(d / "%03d.png")], check=True)
    return sorted(d.glob("*.png"))
def regions(png):
    a = np.asarray(Image.open(png).convert("RGBA")).astype(np.float32)
    m = a[..., 3] > 200; ys = np.nonzero(m.any(1))[0]; y0, y1 = ys.min(), ys.max(); h = y1 - y0
    y = np.arange(a.shape[0])[:, None]
    out = {}
    for k, (lo, hi) in {"head": (0, .35), "body": (.35, .85), "all": (0, 1.01)}.items():
        mm = m & (y >= y0 + h * lo) & (y < y0 + h * hi)
        out[k] = float((a[..., :3][mm] @ W).mean()) if mm.any() else np.nan
    return out
for c in sys.argv[1:]:
    fl = frames(A / f"{c}.webm"); rs = [regions(f) for f in fl]
    line = f"{c:24s} n={len(fl):3d}"
    for k in ("head", "body", "all"):
        v = np.array([r[k] for r in rs]); line += f"  {k} {v.mean():6.1f} [{v.min():6.1f}..{v.max():6.1f}] maxstep {np.abs(np.diff(v)).max():4.2f}"
    print(line)
    if len(sys.argv) <= 4:
        for k in ("head", "body", "all"):
            print(f"   {k}:", " ".join(f"{r[k]:.1f}" for r in rs))
