"""One frame of each clip side by side on a neutral card, same scale — for judging brightness/tint across states.
python states_row.py out.png idle think write talk ... [--bak]   (--bak: also a row from outputs/tone_bak originals)"""
import subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

R = Path(__file__).resolve().parents[2]; A = R / "assets" / "clips"
def f0(p, k=0.5):
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(p), str(d / "%03d.png")], check=True)
    fl = sorted(d.glob("*.png")); return Image.open(fl[int((len(fl) - 1) * k)]).convert("RGBA")
def tile(im, H=330):
    a = np.asarray(im)[..., 3] > 30; ys, xs = np.nonzero(a)
    im = im.crop((xs.min() - 10, ys.min() - 10, xs.max() + 10, ys.max() + 10))
    bg = Image.new("RGBA", im.size, (236, 236, 236, 255)); bg.alpha_composite(im)
    t = bg.convert("RGB"); return t.resize((int(t.width * H / t.height), H), Image.LANCZOS)
out, names = sys.argv[1], [a for a in sys.argv[2:] if not a.startswith("--")]
rows = [[tile(f0(A / f"{n}.webm")) for n in names]]
if "--bak" in sys.argv:
    rows.insert(0, [tile(f0((R / "outputs/tone_bak" / f"{n}.webm") if (R / "outputs/tone_bak" / f"{n}.webm").exists() else A / f"{n}.webm")) for n in names])
W = max(sum(t.width + 6 for t in r) for r in rows); H = sum(r[0].height + 26 for r in rows)
s = Image.new("RGB", (W, H), (236, 236, 236)); y = 0
for r in rows:
    x = 0
    for n, t in zip(names, r): s.paste(t, (x, y + 20)); ImageDraw.Draw(s).text((x + 4, y + 4), n, fill=(0, 0, 0)); x += t.width + 6
    y += r[0].height + 26
s.save(out); print(s.size)
