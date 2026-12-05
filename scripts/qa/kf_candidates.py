"""Keyframe candidates next to idle, at the same canvas scale (no rescaling: the edit keeps image 1's canvas):
python kf_candidates.py talk_p happy_p ...  -> outputs/debug/kf_cand_<name>.png, one row per state.
Grey card so a white or transparent background both show; a line at idle's head top and feet."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw
R = Path(__file__).resolve().parents[2]
D = R / "outputs/derive"
idle = Image.open(R / "outputs/frames/idle/open.png").convert("RGBA")
H = 460
def tile(im, label):
    im = im.convert("RGBA")
    s = H / im.height
    im = im.resize((round(im.width * s), H), Image.LANCZOS)
    t = Image.new("RGBA", im.size, (128, 128, 128, 255)); t.alpha_composite(im)
    ImageDraw.Draw(t).text((4, 4), label, fill=(255, 230, 0))
    return t
ib = idle.getbbox(); s = H / idle.height
lines = [round(ib[1] * s), round(ib[3] * s)]
rows = []
for name in sys.argv[1:]:
    ts = [tile(idle, "idle")] + [tile(Image.open(p), p.stem) for p in sorted(D.glob(f"{name}_*.png"))]
    row = Image.new("RGBA", (sum(t.width for t in ts), H), (40, 40, 40, 255)); x = 0
    for t in ts: row.paste(t, (x, 0)); x += t.width
    dr = ImageDraw.Draw(row)
    for y in lines: dr.line([(0, y), (row.width, y)], fill=(255, 0, 0), width=1)
    rows.append(row)
sheet = Image.new("RGB", (max(r.width for r in rows), H * len(rows)), (40, 40, 40))
for i, r in enumerate(rows): sheet.paste(r.convert("RGB"), (0, i * H))
out = R / "outputs/debug" / f"kf_cand_{'_'.join(sys.argv[1:])[:40]}.png"; sheet.save(out); print(out, sheet.size)
