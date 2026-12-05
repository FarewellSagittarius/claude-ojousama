"""Head/body proportions of the state keyframes: python kf_proportions.py
Per keyframe (FR/<state>/open.png): figure height, head width (widest alpha row in the top 22 %), head
height (top of hair to chin, from the skin band) and the ratio head width / figure height, all relative to
idle. A state whose head:body ratio differs from idle can't be matched to idle by one scale factor:
scaling to the same height leaves the head bigger, scaling to the same head shrinks the whole figure
(KF_SCALE, the 12-05 complaint). Prints, and saves a side-by-side sheet at equal head width."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
R = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(R / "scripts"))
import clip  # noqa: E402  (FR, KF_SCALE)

def measure(p):
    a = np.asarray(Image.open(p).convert("RGBA"))[..., 3] > 128
    ys = np.nonzero(a.any(1))[0]; y0, y1 = ys.min(), ys.max(); h = y1 - y0
    top = a[y0:y0 + int(h * .22)]
    hw = max((np.nonzero(r)[0].ptp() if r.any() else 0) for r in top)
    return h, hw

rows = []
for d in sorted(Path(clip.FR).iterdir()):
    p = d / "open.png"
    if not p.exists(): continue
    h, hw = measure(p)
    rows.append((d.name, h, hw, p))
base = {n: (h, hw) for n, h, hw, _ in rows}["idle"]
print(f"{'state':12s} {'height':>7s} {'head w':>7s} {'h/idle':>7s} {'headw/idle':>10s} {'ratio(hw/h)/idle':>17s} KF_SCALE")
for n, h, hw, _ in rows:
    print(f"{n:12s} {h:7d} {hw:7d} {h / base[0]:7.3f} {hw / base[1]:10.3f} {(hw / h) / (base[1] / base[0]):17.3f} {clip.KF_SCALE.get(n, 1.0)}")
# sheet: every keyframe scaled to idle's HEIGHT (what a body-size match would look like)
tiles = []
for n, h, hw, p in rows:
    im = Image.open(p).convert("RGBA"); bb = im.getbbox(); im = im.crop(bb)
    s = 400 / base[0] * (base[0] / h)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    t = Image.new("RGBA", (260, 440), (40, 42, 50, 255)); t.alpha_composite(im, ((260 - im.width) // 2, 430 - im.height))
    ImageDraw.Draw(t).text((4, 4), n, fill=(255, 220, 0)); tiles.append(t)
sheet = Image.new("RGBA", (260 * len(tiles), 440)); [sheet.paste(t, (i * 260, 0)) for i, t in enumerate(tiles)]
out = R / "outputs/debug/kf_same_height.png"; sheet.convert("RGB").save(out); print(out)
