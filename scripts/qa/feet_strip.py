"""Foot-slide check for walk clips: the boots of consecutive frames stacked vertically in FIXED clip
coordinates with a grid. A planted (stance) boot must stay on the same grid column while the other one swings.
python feet_strip.py walk.webm [first-last] -> outputs/debug/feet_<stem>.png"""
import subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

R = Path(__file__).resolve().parents[2]; OUT = R / "outputs/debug"
src = Path(sys.argv[1]); rg = sys.argv[2] if len(sys.argv) > 2 else "0-23"
d = Path(tempfile.mkdtemp())
subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(src), str(d / "%03d.png")], check=True)
fl = sorted(d.glob("*.png")); a, b = map(int, rg.split("-")); idx = list(range(a, min(b, len(fl) - 1) + 1))
ims = [Image.open(fl[i]).convert("RGBA") for i in idx]
al = np.stack([np.asarray(im)[..., 3] > 60 for im in ims]).any(0)
ys, xs = np.nonzero(al); y1 = ys.max(); y0 = y1 - 46
x0, x1 = xs[(ys > y0)].min() - 10, xs[(ys > y0)].max() + 10
rows = []
for i, im in zip(idx, ims):
    t = Image.new("RGBA", (x1 - x0, y1 - y0 + 2), (236, 236, 236, 255))
    t.alpha_composite(im.crop((x0, y0, x1, y1 + 2)))
    t = t.resize((t.width * 2, t.height * 2), Image.NEAREST); dr = ImageDraw.Draw(t)
    for gx in range(0, t.width, 20): dr.line([(gx, 0), (gx, t.height)], fill=(150, 150, 255, 255))
    dr.text((3, 3), f"{i}", fill=(200, 0, 0, 255)); rows.append(t)
s = Image.new("RGB", (rows[0].width, sum(r.height + 2 for r in rows)), (40, 40, 40)); y = 0
for r in rows: s.paste(r.convert("RGB"), (0, y)); y += r.height + 2
s.save(OUT / f"feet_{src.stem}.png"); print(OUT / f"feet_{src.stem}.png", s.size)
