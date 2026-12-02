"""Head-size audit: per frame, head width (widest alpha row in the top 22% of the figure) relative to
the clip's first/last frame. Wan sometimes 'pushes in' mid-clip -> head grows. Prints worst ratio per clip."""
import subprocess, tempfile, numpy as np
from pathlib import Path
from PIL import Image
from scipy import ndimage
R = Path(__file__).resolve().parents[2]
rows = []
for src in sorted((R / "assets/clips").rglob("*.webm")):
    rel = src.relative_to(R / "assets/clips").with_suffix("").as_posix()
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(src), str(d / "%03d.png")], check=True)
    hw, hh = [], []
    for p in sorted(d.glob("*.png")):
        a = np.asarray(Image.open(p).convert("RGBA"))[..., 3] > 100
        lab, n = ndimage.label(a)
        if n > 1: a = lab == (np.argmax(np.bincount(lab.ravel())[1:]) + 1)
        ys = np.nonzero(a.any(1))[0]; y0, y1 = ys.min(), ys.max()
        top = a[y0:y0 + int((y1 - y0) * .22)]
        hw.append(top.sum(1).max()); hh.append(y1 - y0)
    hw = np.array(hw, float); hh = np.array(hh, float)
    ref = (hw[0] + hw[-1]) / 2
    r = hw / ref
    k = int(np.argmax(np.abs(r - 1)))
    rows.append((abs(r[k] - 1), rel, r[k], k, len(hw), hh[k] / ((hh[0] + hh[-1]) / 2)))
for s, rel, rk, k, n, hr in sorted(rows, reverse=True):
    print(f"{rel:28s} head x{rk:.3f} at f{k}/{n}  height x{hr:.3f}")
