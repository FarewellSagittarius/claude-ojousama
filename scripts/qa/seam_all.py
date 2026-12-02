"""Loop wraps of every loop clip on one sheet: frames n-9..n-1, 0..2 at a fixed face box.
-> outputs/debug/seams_all.png"""
import subprocess, tempfile, numpy as np
from pathlib import Path
from PIL import Image, ImageDraw
R = Path(__file__).resolve().parents[2]
LOOPS = ["idle", "think", "write", "talk", "happy", "shy", "pout", "sad", "sleep", "walk_left", "walk_right"]
TW, TH = 150, 120
rows = []
for rel in LOOPS:
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(R / "assets/clips" / f"{rel}.webm"), str(d / "%03d.png")], check=True)
    fr = sorted(d.glob("*.png")); n = len(fr)
    ref = np.asarray(Image.open(fr[n // 2]).convert("RGBA"))[..., 3] > 40
    ys, xs = np.nonzero(ref); y0, h = ys.min(), ys.max() - ys.min()
    cx = int(np.median(np.nonzero(ref[y0:y0 + int(h * .3)])[1]))
    box = (cx - int(h * .2), y0 + int(h * .1), cx + int(h * .2), y0 + int(h * .42))
    tiles = []
    for i in list(range(n - 9, n)) + [0, 1, 2]:
        im = Image.open(fr[i]).convert("RGBA")
        bg = Image.new("RGBA", im.size, (232, 234, 240, 255)); bg.alpha_composite(im)
        t = bg.convert("RGB").crop(box).resize((TW, TH)); ImageDraw.Draw(t).text((3, 3), f"{rel} {i}", fill=(220, 0, 0))
        tiles.append(t)
    rows.append(tiles)
s = Image.new("RGB", (TW * 12, TH * len(rows)), "white")
for r, ts in enumerate(rows):
    for k, t in enumerate(ts): s.paste(t, (k * TW, r * TH))
s.save(R / "outputs/debug/seams_all.png"); print("ok")
