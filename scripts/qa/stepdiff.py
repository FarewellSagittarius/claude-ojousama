import subprocess, sys, tempfile, numpy as np
from pathlib import Path
from PIL import Image
R = Path(__file__).resolve().parents[2]
src = sys.argv[1]
d = Path(tempfile.mkdtemp())
subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", src, str(d / "%03d.png")], check=True)
fr = [np.asarray(Image.open(p).convert("RGBA")).astype(np.float32) for p in sorted(d.glob("*.png"))]
n = len(fr)
st = [float(np.abs(fr[(i + 1) % n] - fr[i]).mean()) for i in range(n)]
print("median step", round(float(np.median(st)), 2), "tail:", " ".join(f"{i}->{(i+1)%n}:{st[i]:.2f}" for i in range(n - 6, n)))
