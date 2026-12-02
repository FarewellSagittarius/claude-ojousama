"""Loops (and transition frames) as the pet draws them on screen: scale 1/scale_vs_sprite * DISP (unless
disp_baked), feet on one ground line, side by side. python screen_side.py out.png idle sleep think trans/idle__sleep:-1
(name:frame picks a frame, default 0; -1 = last)"""
import json, re, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

R = Path(__file__).resolve().parents[2]; A = R / "assets" / "clips"
CM = json.loads((A / "clips.json").read_text(encoding="utf-8"))
TM = json.loads((A / "trans" / "trans.json").read_text(encoding="utf-8"))
src = (R / "app/renderer/pet.js").read_text(encoding="utf-8")
DISP = {k: float(v) for k, v in re.findall(r"(\w+): ([0-9.]+)", re.search(r"const DISP = \{([^}]*)\}", src).group(1))}

def frame(p, i):
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(p), str(d / "%03d.png")], check=True)
    fl = sorted(d.glob("*.png")); return Image.open(fl[i]).convert("RGBA")

out, items = sys.argv[1], sys.argv[2:]
tiles = []
for it in items:
    name, _, fi = it.partition(":"); fi = int(fi or 0)
    if name.startswith("trans/"):
        n = name[6:]; m = TM[n]; p = A / "trans" / f"{n}.webm"
        if m.get("disp_baked"): d = 1
        elif "disp" in m: d = m["disp"][fi]
        else: d = 1
    else:
        m = CM[name]; p = A / f"{name}.webm"; d = 1 if m.get("disp_baked") else DISP.get(name, 1)
    im = frame(p, fi)
    k = d / m["scale_vs_sprite"]
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    a = np.asarray(im)[..., 3] > 30; ys, xs = np.nonzero(a)
    im = im.crop((xs.min() - 8, 0, xs.max() + 8, ys.max() + 1))
    tiles.append((it, im, f"k={k:.3f}"))
H = max(t[1].height for t in tiles) + 30
W = sum(t[1].width + 10 for t in tiles)
s = Image.new("RGBA", (W, H), (236, 236, 236, 255)); x = 0
for it, im, lab in tiles:
    s.alpha_composite(im, (x, H - im.height)); dr = ImageDraw.Draw(s)
    dr.text((x + 4, 4), it, fill=(0, 0, 0)); dr.text((x + 4, 16), lab, fill=(80, 80, 80)); x += im.width + 10
# head-height guide lines from the first item
s.convert("RGB").save(out); print(out, s.size)
