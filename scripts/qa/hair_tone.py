"""Exposure/tint check that doesn't depend on pose: median colour of her orange hair (same material in every
state). Mean figure brightness differs by pose (book in front of the white dress etc.), hair doesn't.
python hair_tone.py idle think trans/think__idle ...  [--png file.png ...]  -> median hair RGB + Y, first/mid/last"""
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
def hair(png):
    a = np.asarray(Image.open(png).convert("RGBA")).astype(np.float32)
    r, g, b, al = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    mx = np.maximum(np.maximum(r, g), b); mn = np.minimum(np.minimum(r, g), b)
    sat = (mx - mn) / (mx + 1e-3)
    m = (al > 230) & (r > g) & (g > b) & (sat > .55) & (r > 150) & ((g - b) > 25)
    px = a[..., :3][m]
    med = np.median(px, 0)
    return med, float(med @ W), int(m.sum())
args = sys.argv[1:]
pngs = args[args.index("--png") + 1:] if "--png" in args else []
clips = args[:args.index("--png")] if "--png" in args else args
for c in clips:
    fl = frames(A / f"{c}.webm"); idx = [0, len(fl) // 2, len(fl) - 1]
    out = [hair(fl[i]) for i in idx]
    print(f"{c:26s} " + "  ".join(f"f{i}: Y {y:6.1f} rgb {np.round(m).astype(int)}" for i, (m, y, n) in zip(idx, out)))
for p in pngs:
    m, y, n = hair(p); print(f"{Path(p).name:26s} Y {y:6.1f} rgb {np.round(m).astype(int)}  px {n}")
