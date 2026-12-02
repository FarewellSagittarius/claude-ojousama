"""Old (HEAD) vs new eyes at the frames that were bad: -> outputs/debug/eyes_redo_compare.png"""
import subprocess, tempfile, numpy as np
from pathlib import Path
from PIL import Image, ImageDraw
R = Path(__file__).resolve().parents[2]
CASES = [("trans/write__idle", [20, 21, 22, 23, 33]), ("trans/idle__write", [4, 5, 6, 7, 8]),
         ("trans/write__think", [11, 12, 13, 14, 16]), ("act_done", [31, 32, 34, 35, 36]),
         ("act_oops", [30, 31, 32, 33, 34])]

def frames(src):
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(src), str(d / "%03d.png")], check=True)
    return sorted(d.glob("*.png"))

def eye(p, label):
    im = Image.open(p).convert("RGBA")
    al = np.asarray(im)[..., 3] > 40; ys, xs = np.nonzero(al); y0 = ys.min(); h = ys.max() - y0
    cx = int(np.median(np.nonzero(al[y0:y0 + int(h * .30)])[1]))
    box = (cx - int(h * .15), y0 + int(h * .15), cx + int(h * .15), y0 + int(h * .33))
    bg = Image.new("RGBA", im.size, (232, 234, 240, 255)); bg.alpha_composite(im)
    t = bg.convert("RGB").crop(box).resize((200, 120), Image.LANCZOS)
    ImageDraw.Draw(t).text((3, 3), label, fill=(220, 0, 0)); return t

rows = []
for rel, idx in CASES:
    tmp = Path(tempfile.mkdtemp()) / "old.webm"
    tmp.write_bytes(subprocess.run(["git", "-C", str(R), "show", f"HEAD:assets/clips/{rel}.webm"], capture_output=True, check=True).stdout)
    for tag, src in (("old", tmp), ("new", R / "assets/clips" / f"{rel}.webm")):
        fr = frames(src)
        rows.append((f"{rel.split('/')[-1]} {tag}", [eye(fr[min(i, len(fr) - 1)], f"f{i}") for i in idx]))
W = 170
s = Image.new("RGB", (W + 200 * 5, 120 * len(rows)), (255, 255, 255)); dr = ImageDraw.Draw(s)
for r, (lab, ts) in enumerate(rows):
    dr.text((6, r * 120 + 52), lab, fill=(0, 0, 0) if lab.endswith("new") else (160, 0, 0))
    for k, t in enumerate(ts): s.paste(t, (W + k * 200, r * 120))
out = R / "outputs/debug/eyes_redo_compare.png"; s.save(out); print(out)
