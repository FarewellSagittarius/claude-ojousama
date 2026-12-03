"""Large eye crops for chosen frames: python eye_zoom.py clip.webm 4-12,22-27 [scale]
-> outputs/debug/eyeaudit/zoom_<stem>.png  (one row per range, 3x by default)"""
import subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

R = Path(__file__).resolve().parents[2]
OUT = R / "outputs/debug/eyeaudit"; OUT.mkdir(parents=True, exist_ok=True)
src = Path(sys.argv[1]); ranges = sys.argv[2]; S = float(sys.argv[3]) if len(sys.argv) > 3 else 3
d = Path(tempfile.mkdtemp())
subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(src), str(d / "%03d.png")], check=True)
fr = sorted(d.glob("*.png"))
rows = []
for rg in ranges.split(","):
    a, _, b = rg.partition("-"); a = int(a); b = int(b or a)
    row = []
    for i in range(a, min(b, len(fr) - 1) + 1):
        im = Image.open(fr[i]).convert("RGBA")
        al = np.asarray(im)[..., 3] > 40
        lab, n = ndimage.label(al)
        if n > 1: al = lab == (np.argmax(np.bincount(lab.ravel())[1:]) + 1)
        ys, xs = np.nonzero(al); y0 = ys.min(); h = ys.max() - y0
        cx = int(np.median(np.nonzero(al[y0:y0 + int(h * .30)])[1]))
        box = ((cx - int(h * .09), y0 + int(h * .27), cx + int(h * .09), y0 + int(h * .37)) if "--mouth" in sys.argv
               else (cx - int(h * .13), y0 + int(h * .20), cx + int(h * .13), y0 + int(h * .31)))
        bg = Image.new("RGBA", im.size, (232, 234, 240, 255)); bg.alpha_composite(im)
        t = bg.convert("RGB").crop(box)
        t = t.resize((int(t.width * S), int(t.height * S)), Image.LANCZOS)
        ImageDraw.Draw(t).text((4, 4), f"{i}", fill=(220, 0, 0)); row.append(t)
    rows.append(row)
W = max(sum(t.width + 4 for t in r) for r in rows); H = sum(r[0].height + 4 for r in rows)
sheet = Image.new("RGB", (W, H), (40, 40, 40)); y = 0
for r in rows:
    x = 0
    for t in r: sheet.paste(t, (x, y)); x += t.width + 4
    y += r[0].height + 4
sheet.save(OUT / f"zoom_{src.stem}.png"); print(OUT / f"zoom_{src.stem}.png", sheet.size)
