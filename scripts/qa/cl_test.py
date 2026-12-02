import subprocess, sys, tempfile, numpy as np
from pathlib import Path
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from matte import color_lock
out = []
for src in sys.argv[1:]:
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", src, str(d / "%03d.png")], check=True)
    fr = [np.asarray(Image.open(p).convert("RGBA")) for p in sorted(d.glob("*.png"))]
    lk = color_lock(fr)
    n = len(fr); idx = [0, n // 3, 2 * n // 3]
    for row in (fr, lk):
        tiles = []
        for i in idx:
            bg = Image.new("RGBA", (row[i].shape[1], row[i].shape[0]), (240, 240, 240, 255)); bg.alpha_composite(Image.fromarray(row[i], "RGBA"))
            tiles.append(bg.convert("RGB").resize((row[i].shape[1] // 2, row[i].shape[0] // 2)))
        out.append(np.concatenate([np.asarray(t) for t in tiles], 1))
w = max(o.shape[1] for o in out)
out = [np.pad(o, ((0, 0), (0, w - o.shape[1]), (0, 0)), constant_values=255) for o in out]
Image.fromarray(np.concatenate(out, 0)).save(str(Path(__file__).resolve().parents[2] / "outputs" / "debug") + r"\cl_test.png")
print("ok")
