#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pack outputs/frames/* into renderer-ready desk-pet sprites.

- defringe: edge pixels (0<alpha<255) get their colour from the nearby opaque interior,
  so there is no light halo on dark wallpapers
- one transform per state (computed on its first frame) -> frames never jitter
- standing states are scaled to idle's figure height; sleep/drag keep the shared scale
- 512x512 canvas, feet anchored at (256, 500); drag is anchored at the top of the head
Outputs: assets/sprites/<state>/<frame>.png, <state>_sheet.png, manifest.json, assets/preview.gif
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

REPO = Path(__file__).resolve().parents[1]
FR = REPO / "outputs" / "frames"
DST = REPO / "assets" / "sprites"
CFG = json.loads((REPO / "scripts" / "pipeline.json").read_text(encoding="utf-8"))
CANVAS, BASE_SCALE, FOOT = 512, 0.5, (256, 500)
FREE = {"sleep", "drag"}          # not height-normalised


def box(x: np.ndarray, r: int, axis: int) -> np.ndarray:
    """Separable box filter (sum over a 2r+1 window) via cumulative sums."""
    x = np.moveaxis(x, axis, 0)
    pad = np.pad(x, [(r + 1, r)] + [(0, 0)] * (x.ndim - 1), mode="edge")
    c = np.cumsum(pad, 0, dtype=np.float64)
    out = (c[2 * r + 1:] - c[:-2 * r - 1]).astype(np.float32)
    return np.moveaxis(out, 0, axis)


def defringe(im: Image.Image, r: int = 3) -> Image.Image:
    a = np.asarray(im.getchannel("A"), dtype=np.float32) / 255
    rgb = np.asarray(im.convert("RGB"), dtype=np.float32)
    solid = (a > 0.98).astype(np.float32)
    blur = lambda x: box(box(x, r, 0), r, 1)
    num = np.stack([blur((rgb[..., c] * solid).astype(np.float32)) for c in range(3)], -1)
    den = blur(solid)[..., None]
    fill = np.where(den > 1e-3, num / np.maximum(den, 1e-3), rgb)
    edge = ((a > 0) & (a <= 0.98))[..., None]
    out = np.where(edge, fill, rgb).clip(0, 255).astype(np.uint8)
    res = Image.fromarray(out, "RGB").convert("RGBA")
    res.putalpha(im.getchannel("A"))
    return res


def bbox(im):
    return im.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()


def foot_x(im, box):
    """Horizontal centre of the lowest 8% of the figure (the feet)."""
    a = np.asarray(im.getchannel("A")) > 128
    y0 = int(box[3] - (box[3] - box[1]) * 0.08)
    cols = np.where(a[y0:box[3]].any(0))[0]
    return (cols.min() + cols.max()) / 2 if len(cols) else (box[0] + box[2]) / 2


def main():
    ref = Image.open(FR / "idle" / "open.png")
    rb = bbox(ref)
    ref_h = rb[3] - rb[1]
    manifest = {"version": 1, "canvas": [CANVAS, CANVAS], "foot_anchor": list(FOOT), "states": {}}
    previews = []
    for st, c in CFG["states"].items():
        src_dir = FR / st
        names = [n for n in c["frames"] if (src_dir / f"{n}.png").exists()]
        if not names:
            print(f"{st}: no frames, skipped")
            continue
        first = Image.open(src_dir / f"{names[0]}.png").convert("RGBA")
        b = bbox(first)
        h = b[3] - b[1]
        k = 1.0
        if st not in FREE and abs(ref_h / h - 1) > 0.04:
            k = ref_h / h
        s = BASE_SCALE * k
        if st == "drag":
            ox, oy = CANVAS / 2 - (b[0] + b[2]) / 2 * s, 24 - b[1] * s
            anchor = [CANVAS // 2, 24]
        else:
            ox, oy = FOOT[0] - foot_x(first, b) * s, FOOT[1] - b[3] * s
            anchor = list(FOOT)
        out_dir = DST / st
        out_dir.mkdir(parents=True, exist_ok=True)
        frames = []
        for n in names:
            im = defringe(Image.open(src_dir / f"{n}.png").convert("RGBA"))
            im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
            cv = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
            cv.alpha_composite(im, (round(ox), round(oy)))
            cv.save(out_dir / f"{n}.png", optimize=True)
            frames.append(cv)
        sheet = Image.new("RGBA", (CANVAS * len(frames), CANVAS), (0, 0, 0, 0))
        for i, f in enumerate(frames):
            sheet.alpha_composite(f, (i * CANVAS, 0))
        sheet.save(DST / f"{st}_sheet.png", optimize=True)
        manifest["states"][st] = {
            "frames": [f"{st}/{n}.png" for n in names], "sheet": f"{st}_sheet.png",
            "loop": c.get("loop", names), "fps": c.get("fps", 1), "anchor": anchor,
            "scale_vs_idle": round(k, 3), **({"render_hint": c["render_hint"]} if "render_hint" in c else {})}
        for n in c.get("loop", names)[:8]:
            previews.append((st, frames[names.index(n)], c.get("fps", 1)))
        print(f"{st}: {len(frames)} frames, height-norm x{k:.3f}")
    (DST / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
    gif = []
    for st, f, fps in previews:
        bg = Image.new("RGBA", (CANVAS, CANVAS), (236, 240, 245, 255))
        bg.alpha_composite(f)
        gif.append((bg.convert("RGB").resize((256, 256), Image.LANCZOS), max(150, int(1000 / fps))))
    if gif:
        gif[0][0].save(REPO / "assets" / "preview.gif", save_all=True, append_images=[g for g, _ in gif[1:]],
                       duration=[d for _, d in gif], loop=0)


if __name__ == "__main__":
    main()
