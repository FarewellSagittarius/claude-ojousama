"""Cut out grey-background keyframe candidates (BiRefNet + colour unmixing, same as the video frames) and measure
them against idle: python kf_matte.py talk_p happy_p ...
-> outputs/derive/kf2_rgba/<file>.png and a table: figure height, head width, head/height vs idle (1.00 = same).
12-05: state keyframes are edits of the idle keyframe so every state has idle's body size and head:body ratio."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "scripts"))
from matte import matte_frames  # noqa: E402

D = R / "outputs/derive"; O = D / "kf2_rgba"; O.mkdir(exist_ok=True)

def measure(a):
    al = a[..., 3] > 128; ys = np.nonzero(al.any(1))[0]; y0, y1 = ys.min(), ys.max(); h = y1 - y0
    hw = max((np.nonzero(r)[0].ptp() if r.any() else 0) for r in al[y0:y0 + int(h * .22)])
    return h, hw, y0, y1

ih, ihw, iy0, iy1 = measure(np.asarray(Image.open(R / "outputs/frames/idle/open.png").convert("RGBA")))
print(f"idle: height {ih} head {ihw} top {iy0} feet {iy1}")
for name in sys.argv[1:]:
    fs = sorted(D.glob(f"{name}_*.png"))
    if not fs: continue
    out = matte_frames([str(f) for f in fs], bg=(128, 128, 128), temporal=False)
    for f, a in zip(fs, out):
        Image.fromarray(a, "RGBA").save(O / f.name)
        h, hw, y0, y1 = measure(a)
        print(f"{f.stem:16s} height {h / ih:.3f}  head {hw / ihw:.3f}  head/height {(hw / h) / (ihw / ih):.3f}  top {y0 - iy0:+d} feet {y1 - iy1:+d}", flush=True)
