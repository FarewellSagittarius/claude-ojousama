"""Re-cut the state keyframes with BiRefNet (12-01 night).

The keyframes in outputs/frames/<state>/open.png were cut out early with a Qwen 'remove background' pass;
their hair edges carry leftover backdrop and every clip starts/ends on them. Here each keyframe is cut
again from its derived source image (the one with its backdrop, found by matching, outputs/debug/
kf_source.json), unmixed against the measured backdrop, and placed exactly where the old cut-out was
(same height and feet), so all downstream geometry stays valid.

python scripts/rekey.py            -> outputs/frames_v2/<state>/open.png + outputs/debug/rekey.png
python scripts/rekey.py --apply    -> copy frames_v2 over outputs/frames (old ones kept in frames_v1)
"""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).parent))
from matte import matte_frames  # noqa: E402

O = Path(__file__).resolve().parents[1] / "outputs"
V2 = O / "frames_v2"


def bbox(a):
    ys, xs = np.nonzero(a)
    return xs.min(), ys.min(), xs.max(), ys.max()


def main_figure(alpha):
    lab, n = ndimage.label(alpha > 0.5)
    if n <= 1:
        return alpha > 0.5
    return lab == (np.argmax(np.bincount(lab.ravel())[1:]) + 1)


def foot_x(a):
    x0, y0, x1, y1 = bbox(a)
    band = a[y1 - int((y1 - y0) * .08): y1 + 1]
    cols = np.nonzero(band.any(0))[0]
    return (cols.min() + cols.max()) / 2


def rekey(state, src):
    old = np.asarray(Image.open(O / "frames" / state / "open.png").convert("RGBA"))
    srcim = Image.open(src).convert("RGB")
    c = np.asarray(srcim, np.float32)
    corners = np.concatenate([c[:16, :16].reshape(-1, 3), c[:16, -16:].reshape(-1, 3), c[-16:, :16].reshape(-1, 3), c[-16:, -16:].reshape(-1, 3)])
    bg = tuple(int(v) for v in np.median(corners, 0))
    new = matte_frames([src], bg=bg, tag=f"rekey_{state}", temporal=False)[0]
    # keep only the figure (and what touches it)
    keep = ndimage.binary_dilation(main_figure(new[..., 3] / 255), iterations=3)
    new = new.copy(); new[..., 3] = (new[..., 3] * keep).astype(np.uint8)
    # fit to the old cut-out's geometry (height + feet x + feet y); identity when the source is the same image
    ao, an = main_figure(old[..., 3] / 255), main_figure(new[..., 3] / 255)
    bo, bn = bbox(ao), bbox(an)
    s = (bo[3] - bo[1]) / (bn[3] - bn[1])
    im = Image.fromarray(new, "RGBA")
    if abs(s - 1) > 0.002 or im.size != (old.shape[1], old.shape[0]):
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    an = main_figure(np.asarray(im)[..., 3] / 255)
    dx = round(foot_x(ao) - foot_x(an)); dy = bo[3] - bbox(an)[3]
    out = Image.new("RGBA", (old.shape[1], old.shape[0]), (0, 0, 0, 0))
    out.alpha_composite(im, (0, 0)) if (dx, dy) == (0, 0) else out.paste(im, (dx, dy), im)
    (V2 / state).mkdir(parents=True, exist_ok=True)
    out.save(V2 / state / "open.png")
    return old, np.asarray(out), bg, s, dx, dy


def sheet(rows):
    tiles = []
    for state, old, new in rows:
        a = main_figure(new[..., 3] / 255); x0, y0, x1, y1 = bbox(a); h = y1 - y0
        cy = int(y0 + h * .3); lx = np.nonzero(a[cy])[0].min()
        for im in (old, new):
            for bgc in ((30, 32, 40), (245, 245, 245)):
                bg = Image.new("RGBA", (im.shape[1], im.shape[0]), bgc + (255,)); bg.alpha_composite(Image.fromarray(im, "RGBA"))
                t = bg.convert("RGB").crop((lx - 20, cy - 60, lx + 100, cy + 60)).resize((180, 180), Image.NEAREST)
                ImageDraw.Draw(t).text((3, 3), state, fill=(255, 0, 0)); tiles.append(t)
    s = Image.new("RGB", (4 * 184, ((len(tiles) + 3) // 4) * 184), "white")
    for k, t in enumerate(tiles): s.paste(t, ((k % 4) * 184, (k // 4) * 184))
    s.save(O / "debug" / "rekey.png")


if __name__ == "__main__":
    if "--apply" in sys.argv:
        for d in V2.iterdir():
            bak = O / "frames_v1" / d.name; bak.mkdir(parents=True, exist_ok=True)
            if not (bak / "open.png").exists():
                shutil.copy2(O / "frames" / d.name / "open.png", bak / "open.png")
            shutil.copy2(d / "open.png", O / "frames" / d.name / "open.png")
            print("applied", d.name)
        sys.exit()
    src = json.loads((O / "debug" / "kf_source.json").read_text())
    rows = []
    for state, best in src.items():
        if state in sys.argv[1:] or len(sys.argv) == 1:
            old, new, bg, s, dx, dy = rekey(state, best[0][1])
            print(f"{state:11s} bg {bg} scale {s:.3f} shift {dx},{dy}  src {Path(best[0][1]).name}", flush=True)
            rows.append((state, old, new))
    sheet(rows)
