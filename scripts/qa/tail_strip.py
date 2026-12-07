"""Full-body frames of a clip range on grey, same scale, one row per clip: python tail_strip.py out.png a.webm:27-32 b.webm:27-32
For judging end-of-transition snaps (the last generated frames lock onto the end keyframe)."""
import subprocess, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw
rows = []
for arg in sys.argv[2:]:
    p, _, rg = arg.rpartition(":"); a, b = map(int, rg.split("-"))
    d = Path(tempfile.mkdtemp()); subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", p, str(d / "%03d.png")], check=True)
    fs = sorted(d.glob("*.png")); ts = []
    for i in range(a, min(b, len(fs) - 1) + 1):
        im = Image.open(fs[i]).convert("RGBA"); bg = Image.new("RGBA", im.size, (128, 128, 128, 255)); bg.alpha_composite(im)
        t = bg.crop((120, 30, 520, 620)).resize((200, 295)); ImageDraw.Draw(t).text((4, 4), f"{Path(p).stem} {i}", fill=(255, 230, 0)); ts.append(t)
    row = Image.new("RGBA", (200 * len(ts), 295)); [row.paste(t, (k * 200, 0)) for k, t in enumerate(ts)]; rows.append(row)
s = Image.new("RGB", (max(r.width for r in rows), 295 * len(rows)), (40, 40, 40))
for k, r in enumerate(rows): s.paste(r, (0, k * 295))
s.save(sys.argv[1]); print(sys.argv[1], s.size)
