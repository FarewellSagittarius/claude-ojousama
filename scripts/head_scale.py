"""Per-frame display scale for transitions so her head never balloons.

Wan often enlarges the head (or the whole figure) early in a transition, well before the pose has
changed. A plain size ramp between the two states can't follow that, so measure the head in every
frame and choose a display factor that keeps the on-screen head on a smooth path between the two
states' (already size-corrected) heads. Written into trans.json as "disp": [per-frame factor].

Head width: median of the 5 widest alpha rows 4-16% down the figure (skips flower/ribbon peaks).
python scripts/head_scale.py   (all transitions between idle and the resized states)
"""
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

REPO = Path(__file__).resolve().parents[1]
ASSET = REPO / "assets" / "clips"
# keep in sync with DISP in app/renderer/pet.js
DISP = {"talk": 0.93, "happy": 0.923, "shy": 0.96, "pout": 0.967, "sad": 0.874, "sleep": 0.886}


def frames(path: Path) -> list:
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(path), str(d / "%03d.png")], check=True)
    return [np.asarray(Image.open(p).convert("RGBA"))[..., 3] > 100 for p in sorted(d.glob("*.png"))]


def head(a: np.ndarray) -> float:
    lab, n = ndimage.label(a)
    if n > 1:
        a = lab == (np.argmax(np.bincount(lab.ravel())[1:]) + 1)
    ys = np.nonzero(a.any(1))[0]
    y0, y1 = ys.min(), ys.max()
    return float(np.median(np.sort(a[y0 + int((y1 - y0) * .04): y0 + int((y1 - y0) * .16)].sum(1))[-5:]))


def main():
    tp = ASSET / "trans" / "trans.json"
    TM = json.loads(tp.read_text(encoding="utf-8"))
    CM = json.loads((ASSET / "clips.json").read_text(encoding="utf-8"))
    S0 = CM["idle"]["scale_vs_sprite"]
    for key, m in TM.items():
        a, b = m["from"], m["to"]
        if m.get("disp_baked") or (a not in DISP and b not in DISP):
            m.pop("disp", None)
            continue
        hs = np.array([head(f) for f in frames(ASSET / "trans" / f"{key}.webm")])
        hs = ndimage.median_filter(hs, size=5, mode="nearest")
        k = S0 / m["scale_vs_sprite"]                     # what the app already applies
        h0, h1 = hs[0] * k * DISP.get(a, 1), hs[-1] * k * DISP.get(b, 1)   # on-screen heads at both ends
        n = len(hs)
        t = np.arange(n) / (n - 1)
        e = t * t * (3 - 2 * t)
        want = h0 + (h1 - h0) * e
        f = np.clip(want / (hs * k), 0.75, 1.15)
        f = ndimage.uniform_filter1d(f, 5, mode="nearest")
        f[0], f[-1] = DISP.get(a, 1), DISP.get(b, 1)        # exact at the ends: seamless with the loops
        m["disp"] = [round(float(x), 4) for x in f]
        print(f"{key:16s} min {f.min():.3f} max {f.max():.3f}  head range x{hs.max() / hs.min():.2f}")
    tp.write_text(json.dumps(TM, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
