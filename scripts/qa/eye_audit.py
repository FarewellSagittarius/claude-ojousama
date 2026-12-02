"""Every frame's eyes, zoomed: python eye_audit.py <clip rel path> [step] -> outputs/debug/eyes_<name>.png
Eye band located on the frame's own alpha (head top + fixed fraction of figure height)."""
import subprocess, sys, tempfile, numpy as np
from pathlib import Path
from PIL import Image, ImageDraw
R = Path(__file__).resolve().parents[2]
rel = sys.argv[1]; step = int(sys.argv[2]) if len(sys.argv) > 2 else 1
d = Path(tempfile.mkdtemp())
subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(R / "assets/clips" / f"{rel}.webm"), str(d / "%03d.png")], check=True)
fr = sorted(d.glob("*.png"))
tiles = []
for i in range(0, len(fr), step):
    im = Image.open(fr[i]).convert("RGBA")
    al = np.asarray(im)[..., 3] > 40; ys, xs = np.nonzero(al); y0 = ys.min(); h = ys.max() - y0
    top = al[y0:y0 + int(h * .30)]; cx = int(np.median(np.nonzero(top)[1]))
    box = (cx - int(h * .15), y0 + int(h * .15), cx + int(h * .15), y0 + int(h * .33))
    bg = Image.new("RGBA", im.size, (232, 234, 240, 255)); bg.alpha_composite(im)
    t = bg.convert("RGB").crop(box).resize((240, 144), Image.LANCZOS)
    ImageDraw.Draw(t).text((3, 3), f"f{i}", fill=(220, 0, 0)); tiles.append(t)
cols = 8
s = Image.new("RGB", (240 * cols, 144 * ((len(tiles) + cols - 1) // cols)), (255, 255, 255))
for k, t in enumerate(tiles): s.paste(t, ((k % cols) * 240, (k // cols) * 144))
out = R / "outputs/debug" / f"eyes_{rel.replace('/', '_')}.png"
s.save(out); print(out.name, len(fr), "frames")
