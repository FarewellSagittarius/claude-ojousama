"""8-frame full-body overview per webm (pass 1 of ACCEPTANCE): python overview.py a.webm b.webm ...
Frames 0, n/7 ... n-1 on a mid-grey card, figure bbox height printed under each (zoom check),
first/mid/last mean RGB of the figure printed in the header (colour check).
-> outputs/debug/overview/<stem>.png"""
import subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

R = Path(__file__).resolve().parents[2]
OUT = R / "outputs/debug/overview"; OUT.mkdir(parents=True, exist_ok=True)
TH = 300
for arg in sys.argv[1:]:                      # file.webm or file.webm@a-b (every frame a..b, max 12)
    path, _, rg = arg.partition("@"); src = Path(path)
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(src), str(d / "%03d.png")], check=True)
    fr = sorted(d.glob("*.png")); n = len(fr)
    if rg:
        a, b = map(int, rg.split("-")); idx = list(range(a, min(b, n - 1) + 1))[:12]
    else:
        idx = sorted({round(i * (n - 1) / 7) for i in range(8)})
    tiles, cols = [], {}
    for i in idx:
        im = Image.open(fr[i]).convert("RGBA")
        a = np.asarray(im)
        m = a[..., 3] > 128
        ys, xs = np.nonzero(m)
        h = ys.max() - ys.min() if len(ys) else 0
        if i in (idx[0], idx[len(idx) // 2], idx[-1]):
            cols[i] = a[..., :3][m].mean(0).round(1) if m.any() else None
        bg = Image.new("RGBA", im.size, (96, 100, 108, 255)); bg.alpha_composite(im)
        t = bg.convert("RGB")
        t = t.resize((int(t.width * TH / t.height), TH), Image.LANCZOS)
        dr = ImageDraw.Draw(t)
        dr.text((4, 4), f"f{i}", fill=(255, 230, 0)); dr.text((4, TH - 14), f"h={h}", fill=(255, 230, 0))
        tiles.append(t)
    W = sum(t.width for t in tiles) + 4 * (len(tiles) - 1)
    sheet = Image.new("RGB", (W, TH + 20), (30, 30, 30))
    x = 0
    for t in tiles: sheet.paste(t, (x, 20)); x += t.width + 4
    ImageDraw.Draw(sheet).text((4, 4), f"{src.stem}  n={n}  rgb " + "  ".join(f"f{k}:{v}" for k, v in cols.items()), fill=(255, 255, 255))
    sheet.save(OUT / f"{src.stem}{'_' + rg if rg else ''}.png"); print(src.stem, n, {k: list(v) if v is not None else None for k, v in cols.items()})
