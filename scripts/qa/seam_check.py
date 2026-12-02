"""Stray alpha at loop seams + fixed-box face crops of the last/first frames.
python seam_check.py <rel> -> prints stray stats, saves outputs/debug/seam_<rel>.png"""
import subprocess, sys, tempfile, numpy as np
from pathlib import Path
from PIL import Image, ImageDraw
R = Path(__file__).resolve().parents[2]
rel = sys.argv[1]
d = Path(tempfile.mkdtemp())
subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(R / "assets/clips" / f"{rel}.webm"), str(d / "%03d.png")], check=True)
fr = sorted(d.glob("*.png")); n = len(fr)
ref = np.asarray(Image.open(fr[n // 2]).convert("RGBA"))[..., 3] > 40
ys, xs = np.nonzero(ref); y0, h = ys.min(), ys.max() - ys.min()
cx = int(np.median(np.nonzero(ref[y0:y0 + int(h * .3)])[1]))
box = (cx - int(h * .2), y0 + int(h * .08), cx + int(h * .2), y0 + int(h * .40))
idx = list(range(n - 8, n)) + list(range(0, 4))
tiles = []
for i in idx:
    im = Image.open(fr[i]).convert("RGBA"); a = np.asarray(im)[..., 3]
    far = (a > 10) & ~np.pad(ref, 0)  # alpha outside the mid-frame silhouette
    print(i, "stray>10:", int(far.sum()), "max", int(a[far].max()) if far.any() else 0)
    bg = Image.new("RGBA", im.size, (232, 234, 240, 255)); bg.alpha_composite(im)
    t = bg.convert("RGB").crop(box).resize((220, 176)); ImageDraw.Draw(t).text((3, 3), str(i), fill=(220, 0, 0)); tiles.append(t)
s = Image.new("RGB", (220 * 6, 176 * 2), "white")
for k, t in enumerate(tiles): s.paste(t, ((k % 6) * 220, (k // 6) * 176))
s.save(R / f"outputs/debug/seam_{rel.replace('/', '_')}.png")
