"""Heads at on-screen scale, every Nth frame, next to idle's head, on a grid — for judging head size by eye
(skin-area metrics get fooled by closed eyes, hands over the face and tilts).
python head_strip.py out.png idle trans/sleep__idle D:/AI/work/basic/sleep__idle_s1.webm ... [--step 3]"""
import json, re, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

R = Path(__file__).resolve().parents[2]; A = R / "assets" / "clips"
CM = json.loads((A / "clips.json").read_text(encoding="utf-8"))
TM = json.loads((A / "trans" / "trans.json").read_text(encoding="utf-8"))
src = (R / "app/renderer/pet.js").read_text(encoding="utf-8")
DISP = {k: float(v) for k, v in re.findall(r"(\w+): ([0-9.]+)", re.search(r"const DISP = \{([^}]*)\}", src).group(1))}
args = [a for a in sys.argv[2:] if not a.startswith("--")]
step = int(sys.argv[sys.argv.index("--step") + 1]) if "--step" in sys.argv else 3
if "--step" in sys.argv: args.remove(str(step))
def frames(p):
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(p), str(d / "%03d.png")], check=True)
    return sorted(d.glob("*.png"))
def meta(it):
    if it.endswith(".webm"):
        p = Path(it); return p, json.loads(p.with_suffix(".json").read_text(encoding="utf-8")), None, Path(it).stem
    if it.startswith("trans/"):
        m = TM[it[6:]]; return A / "trans" / f"{it[6:]}.webm", m, (None if m.get("disp_baked") else m.get("disp")), it
    m = CM[it]; return A / f"{it}.webm", m, None, it
HH = 150                                   # head crop height at screen scale (px)
rows = []
for it in args:
    p, m, disp, label = meta(it)
    d0 = 1 if m.get("disp_baked") else (DISP.get(it, 1) if not it.startswith("trans/") and not it.endswith(".webm") else 1)
    fl = frames(p); idx = list(range(0, len(fl), step)) if len(fl) < 40 else [0, len(fl) // 2]
    tiles = []
    for i in idx:
        im = Image.open(fl[i]).convert("RGBA")
        d = disp[i] if disp else d0
        k = d / m["scale_vs_sprite"]
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        a = np.asarray(im)[..., 3] > 40; ys, xs = np.nonzero(a); y0 = ys.min()
        top = a[y0:y0 + HH]; cx = int(np.median(np.nonzero(top)[1]))
        t = Image.new("RGBA", (170, HH), (236, 236, 236, 255))
        t.alpha_composite(im.crop((cx - 85, y0 - 4, cx + 85, y0 - 4 + HH)))
        dr = ImageDraw.Draw(t)
        for gx in range(0, 170, 20): dr.line([(gx, 0), (gx, HH)], fill=(200, 200, 255, 255))
        dr.text((3, 3), f"{i}", fill=(200, 0, 0, 255)); tiles.append(t)
    rows.append((label, tiles))
W = 150 + max(len(t) for _, t in rows) * 174; H = len(rows) * (HH + 6)
s = Image.new("RGB", (W, H), (255, 255, 255)); y = 0
for label, tiles in rows:
    ImageDraw.Draw(s).text((4, y + HH // 2), label[-22:], fill=(0, 0, 0)); x = 150
    for t in tiles: s.paste(t.convert("RGB"), (x, y)); x += 174
    y += HH + 6
s.save(sys.argv[1]); print(sys.argv[1], s.size)
