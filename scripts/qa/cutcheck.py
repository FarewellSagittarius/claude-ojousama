"""Frame-to-frame change of a loop (mean abs RGB diff inside the figure, 0-255) incl. the wrap; marks steps
bigger than 2.5x the median: python cutcheck.py assets/clips/idle.webm [...]
For blink-edited loops (scripts/blinks.py) the removed-blink joints must not stand out from normal motion."""
import subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image
for p in sys.argv[1:]:
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", p, str(d / "%04d.png")], check=True)
    fr = [np.asarray(Image.open(f).convert("RGBA")).astype(np.int16) for f in sorted(d.glob("*.png"))]
    st = []
    for i in range(len(fr)):
        a, b = fr[i - 1], fr[i]
        m = (a[..., 3] > 128) | (b[..., 3] > 128)
        st.append(float(np.abs(a[..., :3] - b[..., :3])[m].mean()))
    st = np.array(st); med = np.median(st)
    big = [(i, round(s, 2)) for i, s in enumerate(st) if s > 2.5 * med]
    print(f"{Path(p).stem}: {len(fr)} fr, median step {med:.2f}, max {st.max():.2f} at f{st.argmax()}, steps >2.5x: {big}")
