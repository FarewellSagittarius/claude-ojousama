"""Clean the cut-out edges of finished clips (WebM in -> WebM out).

Why: the chroma key leaves a 1-2 px rim that is part green backdrop (dark/greenish after despill), and
VP9's yuva420p subsamples chroma 2x2, so the RGB hidden under fully transparent pixels (dark despilled
green) bleeds into the outline. Seen as a dark / green halo, worst on the walk clips.

Per frame:
  1. drop stray specks (anything not connected to the figure)
  2. pull the alpha in by ~1 px (soft erosion) so the contaminated outer ring goes
  3. despill (the design has no green) and recolour the remaining edge band from the solid interior
  4. bleed interior colours outwards under the transparent area so chroma subsampling has nothing dark to mix in
  5. re-encode (crf 24, a notch finer than the generator's 28 since this is a second generation)

python scripts/edges.py [clip rel ...]   (default: every clip; writes in place, originals in outputs/edges_bak)
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

REPO = Path(__file__).resolve().parents[1]
ASSET = REPO / "assets" / "clips"
BAK = REPO / "outputs" / "edges_bak"
FPS = 16


def refine(f: np.ndarray) -> np.ndarray:
    rgb = f[..., :3].astype(np.float32)
    a = f[..., 3].astype(np.float32) / 255
    # 1. only the figure (largest component) and anything touching it
    lab, n = ndimage.label(a > 0.05)
    if n > 1:
        sizes = ndimage.sum(np.ones_like(a), lab, range(1, n + 1))
        keep = np.isin(lab, np.nonzero(sizes >= max(sizes.max() * 0.002, 40))[0] + 1)
        a = a * keep
    # 2. soft erosion: min over a 3x3 neighbourhood, blended back half-way, then a small contrast lift
    amin = ndimage.minimum_filter(a, size=3)
    a = np.clip((0.5 * a + 0.5 * amin - 0.12) / 0.80, 0, 1)
    # 3a. backdrop showing through between hair strands survives the key as teal / green / blue pixels
    #     (her palette has none: orange, cream, brown, black, white, gold). Near the outline they are
    #     holes -> transparent; deeper inside they are repainted from the surrounding clean colours.
    mx, mn = rgb.max(-1), rgb.min(-1)
    sat = (mx - mn) / np.maximum(mx, 1)
    # olive / yellow-green counts too (G close to R); her gold trims stay below G = 0.88 R
    hole = (sat > 0.18) & ((rgb[..., 1] > rgb[..., 0] + 6) | (rgb[..., 2] > rgb[..., 0] + 6)) & (a > 0)
    cool = hole | ((sat > 0.18) & (rgb[..., 1] > rgb[..., 0] * 0.93) & (a > 0))
    if cool.any():
        dist = ndimage.distance_transform_edt(a > 0.5)
        a = np.where(hole & (dist < 9), 0, a)          # only true green/teal becomes a hole; olive is repainted
        ok = (~cool & (a > 0.98)).astype(np.float32)
        num = np.stack([ndimage.uniform_filter(rgb[..., c] * ok, 15) for c in range(3)], -1)
        den = ndimage.uniform_filter(ok, 15)[..., None]
        rgb = np.where(cool[..., None] & (den > 1e-3), num / np.maximum(den, 1e-3), rgb)
    # 3b. despill + recolour the edge band from pixels well inside the figure
    rgb[..., 1] = np.minimum(rgb[..., 1], np.maximum(rgb[..., 0], rgb[..., 2]))
    solid = ndimage.binary_erosion(a > 0.98, iterations=2)
    w = solid.astype(np.float32)
    num = np.stack([ndimage.uniform_filter(rgb[..., c] * w, 7) for c in range(3)], -1)
    den = ndimage.uniform_filter(w, 7)[..., None]
    fill = np.where(den > 1e-3, num / np.maximum(den, 1e-3), rgb)
    band = (a > 0) & ~solid
    near = ndimage.binary_dilation(a < 0.98, iterations=1) & (a > 0)        # outermost opaque ring too
    rgb = np.where((band | near)[..., None] & (den > 1e-3), fill, rgb)
    # 4. bleed colours into the transparent area (nearest figure pixel)
    inside = a > 0.5
    if inside.any() and (~inside).any():
        idx = ndimage.distance_transform_edt(~inside, return_distances=False, return_indices=True)
        out_rgb = rgb[idx[0], idx[1]]
        rgb = np.where(inside[..., None], rgb, out_rgb)
    return np.dstack([rgb.clip(0, 255), (a * 255).round()]).astype(np.uint8)


DONE = ASSET / "edges_done.json"   # sha1 of each clip as this script left it: never erode a clip twice


def sha(p: Path) -> str:
    import hashlib
    return hashlib.sha1(p.read_bytes()).hexdigest()


def process(rel: str, force: bool = False):
    import json
    src = ASSET / f"{rel}.webm"
    done = json.loads(DONE.read_text(encoding="utf-8")) if DONE.exists() else {}
    if not force and done.get(rel) == sha(src):
        print(rel, "already clean", flush=True)
        return
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(src), str(d / "%03d.png")], check=True)
    out = d / "out"; out.mkdir()
    for p in sorted(d.glob("*.png")):
        Image.fromarray(refine(np.asarray(Image.open(p).convert("RGBA"))), "RGBA").save(out / p.name)
    bak = BAK / f"{rel}.webm"
    bak.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, bak)                     # the raw (pre-clean) version of this take
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(out / "%03d.png"),
                    "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "24", "-row-mt", "1",
                    "-auto-alt-ref", "0", str(src)], check=True)
    done = json.loads(DONE.read_text(encoding="utf-8")) if DONE.exists() else {}
    done[rel] = sha(src)
    DONE.write_text(json.dumps(done, indent=1, sort_keys=True), encoding="utf-8")
    print(rel, src.stat().st_size // 1024, "KB", flush=True)


if __name__ == "__main__":
    rels = sys.argv[1:] or sorted(p.relative_to(ASSET).with_suffix("").as_posix() for p in ASSET.rglob("*.webm")
                                  if not p.name.startswith("_"))
    for r in rels:
        process(r)
