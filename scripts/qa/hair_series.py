"""Per-frame hair brightness of clips (median hair luminance, plus the mean of the hair band only in the upper
head so the face/eyes never count): python hair_series.py assets/clips/idle.webm [other.webm ...]"""
import subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image

W = np.array([.2126, .7152, .0722])
def frames(p):
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(p), str(d / "%03d.png")], check=True)
    return sorted(d.glob("*.png"))
def hair(png):
    a = np.asarray(Image.open(png).convert("RGBA")).astype(np.float32)
    r, g, b, al = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    mx = np.maximum(np.maximum(r, g), b); mn = np.minimum(np.minimum(r, g), b)
    m = (al > 230) & (r > g) & (g > b) & ((mx - mn) / (mx + 1e-3) > .55) & (r > 150) & ((g - b) > 25)
    ys = np.nonzero((al > 230).any(1))[0]; y0, h = ys.min(), ys.max() - ys.min()
    top = np.zeros_like(m); top[y0: y0 + int(h * .12)] = True          # crown of the head: hair only
    y = a[..., :3] @ W
    return float(np.median(y[m])), float(y[m & top].mean())
for p in sys.argv[1:]:
    hs = np.array([hair(f) for f in frames(p)])
    for k, name in enumerate(("hair median", "crown mean")):
        v = hs[:, k]
        print(f"{Path(p).stem:14s} {name:11s} {v.min():6.1f}..{v.max():6.1f} range {v.max()-v.min():4.1f}  max step {np.abs(np.diff(v)).max():4.2f}")
        print("   " + " ".join(f"{x:.1f}" for x in v))
