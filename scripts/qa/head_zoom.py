"""Head crops (whole face incl. the area around the eyes) for chosen frames, on the grey background:
python head_zoom.py clip.webm 2-13,22-28 [scale]  -> outputs/debug/eyeaudit/head_<stem>.png
For checking pasted eye bands (blinks.py open_eyes): any seam shows at the band edge, outside eye_zoom's box."""
import subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

R = Path(__file__).resolve().parents[2]
OUT = R / "outputs/debug/eyeaudit"; OUT.mkdir(parents=True, exist_ok=True)
src = Path(sys.argv[1]); ranges = sys.argv[2]; S = float(sys.argv[3]) if len(sys.argv) > 3 else 1
d = Path(tempfile.mkdtemp())
subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(src), str(d / "%04d.png")], check=True)
fr = sorted(d.glob("*.png"))
rows = []
for rg in ranges.split(","):
    a, _, b = rg.partition("-"); a = int(a); b = int(b or a)
    row = []
    for i in range(a, min(b, len(fr) - 1) + 1):
        im = Image.open(fr[i]).convert("RGBA")
        al = np.asarray(im)[..., 3] > 200
        ys = np.nonzero(al.any(1))[0]; y0 = ys.min(); h = ys.max() - y0
        cx = int(np.median(np.nonzero(al[y0:y0 + int(h * .3)])[1]))
        box = (cx - int(h * .22), y0 + int(h * .08), cx + int(h * .22), y0 + int(h * .42))
        bg = Image.new("RGBA", im.size, (232, 234, 240, 255)); bg.alpha_composite(im)
        t = bg.convert("RGB").crop(box)
        t = t.resize((int(t.width * S), int(t.height * S)), Image.LANCZOS)
        ImageDraw.Draw(t).text((4, 2), str(i), fill=(255, 0, 0))
        row.append(t)
    rows.append(row)
W = max(sum(t.width for t in r) for r in rows); H = sum(r[0].height for r in rows)
sheet = Image.new("RGB", (W, H), (40, 40, 40)); y = 0
for r in rows:
    x = 0
    for t in r: sheet.paste(t, (x, y)); x += t.width
    y += r[0].height
p = OUT / f"head_{src.stem}.png"; sheet.save(p); print(p, sheet.size)
