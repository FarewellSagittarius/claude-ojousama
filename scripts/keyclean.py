"""Clean the state keyframes' outlines (every clip starts and ends on them, so their rim shows up in
every first/last frame).

The derived keyframes have proper anime line art -- a dark ink outline around everything -- plus, outside
it, a light 'sticker' glow and in places leftover backdrop colour (purple / green / teal). Only that
outside layer is peeled off: rim pixels (touching transparency) that are light and unsaturated, or
backdrop-coloured, become transparent, repeatedly, until the peel reaches the ink line (dark) or a
coloured pixel. The ink outline and everything inside it are left untouched.
Originals kept in outputs/frames_v1/<state>/open.png (re-runs always start from those).

python scripts/keyclean.py [state ...]   -> outputs/debug/keyclean.png (before | after, dark backdrop)
"""
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

O = Path(__file__).resolve().parents[1] / "outputs"
STATES = ["idle", "think", "write", "talk", "happy", "shy", "pout", "sad", "sleep", "walk_left", "walk_right"]
PEEL = 7          # px at 1024: the glow is ~3-6 px wide


def peel(f: np.ndarray) -> np.ndarray:
    rgb = f[..., :3].astype(np.float32)
    a = f[..., 3].astype(np.float32) / 255
    lum = rgb @ np.array([.299, .587, .114])
    mx, mn = rgb.max(-1), rgb.min(-1)
    sat = (mx - mn) / np.maximum(mx, 1)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    glow = (lum > 150) & (sat < 0.16)                                   # whitish / light grey halo
    backdrop = (sat > 0.18) & ((g > r + 6) | (b > r + 6))               # purple / green / teal leftovers
    removable = glow | backdrop
    lab, n = ndimage.label(a > 0.05)                                    # specks not attached to her
    if n > 1:
        sizes = ndimage.sum(np.ones_like(a), lab, range(1, n + 1))
        a = a * np.isin(lab, np.nonzero(sizes >= sizes.max() * 0.002)[0] + 1)
    for _ in range(PEEL):
        outside = ndimage.binary_dilation(a < 0.5, iterations=1)       # touching transparency
        hit = outside & (a > 0) & removable
        if not hit.any():
            break
        a = np.where(hit, 0, a)
    # semi-transparent pixels left on the outline: take the ink/colour of their solid neighbour
    solid = a > 0.95
    if solid.any():
        idx = ndimage.distance_transform_edt(~solid, return_distances=False, return_indices=True)
        soft = (a > 0) & ~solid
        rgb = np.where(soft[..., None], rgb[idx[0], idx[1]], rgb)
    return np.dstack([rgb.clip(0, 255), (a * 255).round()]).astype(np.uint8)


if __name__ == "__main__":
    tiles = []
    for s in sys.argv[1:] or STATES:
        bak = O / "frames_v1" / s / "open.png"
        bak.parent.mkdir(parents=True, exist_ok=True)
        if not bak.exists():
            shutil.copy2(O / "frames" / s / "open.png", bak)
        old = np.asarray(Image.open(bak).convert("RGBA"))
        new = peel(old)
        Image.fromarray(new, "RGBA").save(O / "frames" / s / "open.png")
        a = new[..., 3] > 128; ys, xs = np.nonzero(a); y0, y1 = ys.min(), ys.max()
        for fy in (.35, .8):
            cy = int(y0 + (y1 - y0) * fy); lx = np.nonzero(a[cy])[0].min()
            for im in (old, new):
                bg = Image.new("RGBA", (im.shape[1], im.shape[0]), (30, 32, 40, 255)); bg.alpha_composite(Image.fromarray(im, "RGBA"))
                t = bg.convert("RGB").crop((lx - 20, cy - 60, lx + 100, cy + 60)).resize((180, 180), Image.NEAREST)
                ImageDraw.Draw(t).text((3, 3), s, fill=(255, 0, 0)); tiles.append(t)
        print(s, flush=True)
    sh = Image.new("RGB", (4 * 184, ((len(tiles) + 3) // 4) * 184), "white")
    for k, t in enumerate(tiles): sh.paste(t, ((k % 4) * 184, (k // 4) * 184))
    sh.save(O / "debug" / "keyclean.png")
