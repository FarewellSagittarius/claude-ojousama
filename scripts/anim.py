#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build pixel-stable animation frames from reviewed keyframes.

For every state in scripts/pipeline.json:
  1. optional `fix`  — local Qwen-Image-2.1 edit of the keyframe's head (e.g. puff cheeks)
  2. each frame edit — local edit (blink, mouth closed) of the fixed keyframe
Only the head region that actually changed is taken from the edit, feathered and pasted
back onto the keyframe, so the body/outfit pixels are identical across frames.
Results: outputs/frames/<state>/<frame>.png (+ _edit_raw/ for inspection)

Usage: python scripts/anim.py [state ...] [--redo]
"""
import argparse
import json
import random
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

sys.path.insert(0, str(Path(__file__).parent))
import derive  # noqa: E402  (ComfyUI helpers)

REPO = derive.REPO
OUT = REPO / "outputs"
CFG = json.loads((REPO / "scripts" / "pipeline.json").read_text(encoding="utf-8"))
HEAD_FRAC = 0.45      # chibi head ≈ top 45% of the figure height
DIFF_T = 24           # per-pixel change threshold (0-255)


def on_white(im: Image.Image) -> Image.Image:
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    bg.alpha_composite(im.convert("RGBA"))
    return bg.convert("RGB")


def head_box(src: Image.Image):
    x0, y0, x1, y1 = src.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()
    return x0, y0, x1, int(y0 + (y1 - y0) * HEAD_FRAC)


def merge(src: Image.Image, edit: Image.Image):
    """Paste only the changed head pixels of `edit` onto `src`; returns (image, report)."""
    a, b = on_white(src), on_white(edit.resize(src.size))
    diff = ImageChops.difference(a, b).convert("L")
    hb = head_box(src)
    sil = src.getchannel("A").point(lambda v: 255 if v > 8 else 0)
    head = Image.new("L", src.size, 0)
    head.paste(255, hb)
    changed = diff.point(lambda v: 255 if v > DIFF_T else 0)
    mask = ImageChops.multiply(ImageChops.multiply(changed, head), sil)
    mask = mask.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.MaxFilter(15))
    mask = ImageChops.multiply(mask, head).filter(ImageFilter.GaussianBlur(4))
    # never touch anti-aliased silhouette edges: keep the keyframe's own edge colours
    interior = src.getchannel("A").point(lambda v: 255 if v > 250 else 0).filter(ImageFilter.MinFilter(5))
    mask = ImageChops.multiply(mask, interior)
    body = ImageChops.multiply(sil, ImageChops.invert(head))
    body_n = max(1, sum(body.histogram()[255:]))
    drift = sum(1 for d, m in zip(diff.getdata(), body.getdata()) if m and d > DIFF_T) / body_n
    head_changed = sum(mask.point(lambda v: 1 if v > 128 else 0).getdata()) / max(1, (hb[2]-hb[0])*(hb[3]-hb[1]))
    rgb = Image.composite(b, a, mask)
    out = rgb.convert("RGBA")
    out.putalpha(src.getchannel("A"))
    return out, {"head_changed": round(head_changed, 3), "body_drift": round(drift, 3)}


def edit(src_path: Path, instruction: str, tag: str) -> Image.Image:
    name = f"_anim_{tag}"
    # flatten on white: LoadImage drops alpha and would expose garbage RGB under transparent pixels
    on_white(Image.open(src_path)).save(derive.COMFY / "input" / "claude" / f"{name}.png")
    files = derive.run(derive.build(instruction + CFG["edit_suffix"], [name],
                                    random.randint(0, 2**48), f"claude-pet/anim/{tag}", ref_res=0))
    raw = OUT / "frames" / "_edit_raw"
    raw.mkdir(parents=True, exist_ok=True)
    shutil.copy2(derive.COMFY / "output" / files[0], raw / f"{tag}.png")
    return Image.open(raw / f"{tag}.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("states", nargs="*")
    ap.add_argument("--redo", action="store_true")
    a = ap.parse_args()
    report = {}
    for st in a.states or list(CFG["states"]):
        c = CFG["states"][st]
        if not c.get("key"):
            print(f"{st}: no keyframe yet, skipped", flush=True)
            continue
        d = OUT / "frames" / st
        d.mkdir(parents=True, exist_ok=True)
        key = Image.open(OUT / c["key"]).convert("RGBA")
        if c.get("fix"):
            fixed = d / "_key_fixed.png"
            if a.redo or not fixed.exists():
                k2, r = merge(key, edit(OUT / c["key"], c["fix"], f"{st}_fix"))
                k2.save(fixed)
                report[f"{st}/fix"] = r
            key = Image.open(fixed)
        key.save(d / "_key.png")
        for fname, instr in c["frames"].items():
            dst = d / f"{fname}.png"
            if dst.exists() and not a.redo:
                continue
            if instr is None:
                key.save(dst)
                continue
            im, r = merge(key, edit(d / "_key.png", instr, f"{st}_{fname}"))
            im.save(dst)
            report[f"{st}/{fname}"] = r
            print(f"{st}/{fname} {r}", flush=True)
    rp = OUT / "frames" / "report.json"
    old = json.loads(rp.read_text()) if rp.exists() else {}
    old.update(report)
    rp.write_text(json.dumps(old, indent=1))


if __name__ == "__main__":
    main()
