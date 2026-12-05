"""Old (frames_v2_bak, with the old KF_SCALE shrink, as the pet showed them) vs new state keyframes, same scale,
feet on one line: python kf_old_new.py -> outputs/debug/kf_old_new.png (top: old, bottom: new)."""
from pathlib import Path
from PIL import Image, ImageDraw
R = Path(__file__).resolve().parents[2]
F, B = R / "outputs/frames", R / "outputs/frames_v2_bak"
OLD_K = {"talk": 0.93, "happy": 0.923, "shy": 0.96, "pout": 0.967, "sad": 0.874}
ST = ["idle", "talk", "happy", "shy", "pout", "sad", "write"]
idle = Image.open(F / "idle/open.png").convert("RGBA"); ib = idle.getbbox(); IH = ib[3] - ib[1]
def place(im, k):
    bb = im.getbbox(); fig = im.crop(bb); s = IH / (bb[3] - bb[1]) * k
    fig = fig.resize((round(fig.width * s), round(fig.height * s)), Image.LANCZOS)
    c = Image.new("RGBA", (700, ib[3] + 20), (128, 128, 128, 255)); c.alpha_composite(fig, ((700 - fig.width) // 2, ib[3] - fig.height))
    return c
rows = []
for new in (False, True):
    ts = []
    for st in ST:
        src = F if (new or st == "idle") else B
        t = place(Image.open(src / st / "open.png").convert("RGBA"), 1.0 if new else OLD_K.get(st, 1.0))
        ImageDraw.Draw(t).text((8, 8), ("new " if new else "old ") + st, fill=(255, 230, 0)); ts.append(t)
    row = Image.new("RGBA", (700 * len(ts), ts[0].height)); [row.paste(t, (i * 700, 0)) for i, t in enumerate(ts)]
    d = ImageDraw.Draw(row); d.line([(0, ib[1]), (row.width, ib[1])], fill=(255, 0, 0), width=2)
    rows.append(row)
sheet = Image.new("RGB", (rows[0].width, rows[0].height * 2)); sheet.paste(rows[0], (0, 0)); sheet.paste(rows[1], (0, rows[0].height))
sheet = sheet.resize((sheet.width // 2, sheet.height // 2), Image.LANCZOS)
out = R / "outputs/debug/kf_old_new.png"; sheet.save(out); print(out, sheet.size)
