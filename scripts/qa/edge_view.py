"""Edge check: a frame of each clip on dark + light backgrounds, plus 3x zoom of the outline.
python edge_view.py rel[:frame] ... -> outputs/debug/edges.png"""
import subprocess, sys, tempfile, numpy as np
from pathlib import Path
from PIL import Image, ImageDraw
R = Path(__file__).resolve().parents[2]
rows = []
for arg in sys.argv[1:]:
    rel, _, fi = arg.partition(":")
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(R / "assets/clips" / f"{rel}.webm"), str(d / "%03d.png")], check=True)
    fr = sorted(d.glob("*.png")); im = Image.open(fr[int(fi) if fi else len(fr) // 2]).convert("RGBA")
    a = np.asarray(im)[..., 3]
    ys, xs = np.nonzero(a > 40); box = (xs.min() - 8, ys.min() - 8, xs.max() + 8, ys.max() + 8)
    tiles = []
    for bgc in ((30, 32, 40), (245, 245, 245), (60, 120, 200)):
        bg = Image.new("RGBA", im.size, bgc + (255,)); bg.alpha_composite(im)
        tiles.append(bg.convert("RGB").crop(box).resize((300, int(300 * (box[3] - box[1]) / (box[2] - box[0])))))
    # zoom: left edge of the hair/body at mid height, dark bg
    cy = (ys.min() + ys.max()) // 2; row = np.nonzero(a[cy] > 40)[0]; lx = row.min()
    bg = Image.new("RGBA", im.size, (30, 32, 40, 255)); bg.alpha_composite(im)
    z = bg.convert("RGB").crop((lx - 20, cy - 40, lx + 60, cy + 40)).resize((320, 320), Image.NEAREST)
    tiles.append(z)
    h = max(t.height for t in tiles)
    r = Image.new("RGB", (sum(t.width for t in tiles) + 40, h + 18), "white")
    ImageDraw.Draw(r).text((4, 2), arg, fill=(0, 0, 0))
    x = 0
    for t in tiles: r.paste(t, (x, 18)); x += t.width + 10
    rows.append(r)
s = Image.new("RGB", (max(r.width for r in rows), sum(r.height for r in rows)), "white")
y = 0
for r in rows: s.paste(r, (0, y)); y += r.height
s.save(R / "outputs/debug/edges.png"); print(s.size)
