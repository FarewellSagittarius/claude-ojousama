"""Compact per-frame eye sheets for arbitrary webm files: python eye_audit_files.py a.webm b.webm ...
-> outputs/debug/eyeaudit/cand_<stem>.png"""
import subprocess, sys, tempfile, numpy as np
from pathlib import Path
from PIL import Image, ImageDraw
from scipy import ndimage
R = Path(__file__).resolve().parents[2]
OUT = R / "outputs/debug/eyeaudit"; OUT.mkdir(parents=True, exist_ok=True)
TW, TH, COLS = 180, 108, 11
for src in map(Path, sys.argv[1:]):
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(src), str(d / "%03d.png")], check=True)
    fr = sorted(d.glob("*.png")); tiles = []
    for i, p in enumerate(fr):
        im = Image.open(p).convert("RGBA")
        al = np.asarray(im)[..., 3] > 40
        lab, n = ndimage.label(al)
        if n > 1: al = lab == (np.argmax(np.bincount(lab.ravel())[1:]) + 1)
        ys, xs = np.nonzero(al); y0 = ys.min(); h = ys.max() - y0
        cx = int(np.median(np.nonzero(al[y0:y0 + int(h * .30)])[1]))
        box = (cx - int(h * .15), y0 + int(h * .15), cx + int(h * .15), y0 + int(h * .33))
        bg = Image.new("RGBA", im.size, (232, 234, 240, 255)); bg.alpha_composite(im)
        t = bg.convert("RGB").crop(box).resize((TW, TH), Image.LANCZOS)
        ImageDraw.Draw(t).text((3, 3), f"{i}", fill=(220, 0, 0)); tiles.append(t)
    rows = (len(tiles) + COLS - 1) // COLS
    s = Image.new("RGB", (TW * COLS, TH * rows + 16), (255, 255, 255))
    ImageDraw.Draw(s).text((4, 2), f"{src.stem}  ({len(fr)} frames)", fill=(0, 0, 0))
    for k, t in enumerate(tiles): s.paste(t, ((k % COLS) * TW, 16 + (k // COLS) * TH))
    s.save(OUT / f"cand_{src.stem}.png"); print(src.stem, len(fr), flush=True)
