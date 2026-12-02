"""Loop frame 0 of each state as drawn on screen (scale S/scale_vs_sprite, feet aligned), side by side."""
import json, subprocess, tempfile, sys
from pathlib import Path
from PIL import Image, ImageDraw
R = Path(__file__).resolve().parents[2]
CM = json.loads((R / "assets/clips/clips.json").read_text(encoding="utf-8"))
DISP = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
sts = ["idle", "talk", "happy", "shy", "pout", "sad", "sleep", "think", "write"]
W, H = 260, 330
s = Image.new("RGB", (W * len(sts), H + 20), (40, 42, 50)); dr = ImageDraw.Draw(s)
for i, st in enumerate(sts):
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(R / "assets/clips" / f"{st}.webm"),
                    "-frames:v", "1", str(d / "0.png")], check=True)
    im = Image.open(d / "0.png").convert("RGBA")
    k = 0.5 * 1.21607 / CM[st]["scale_vs_sprite"] * DISP.get(st, 1)
    im = im.resize((round(640 * k), round(640 * k)))
    fx, fy = 320 * k, 610 * k
    s.paste(im, (round(i * W + W / 2 - fx), round(H - 6 - fy)), im)
    dr.line([(i * W, 70), (i * W + W, 70)], fill=(90, 90, 90)); dr.text((i * W + 4, H + 4), st, fill=(255, 255, 255))
s.save(R / "outputs/debug/states_side.png"); print("ok")
