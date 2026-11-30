#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cheap technical pre-checks + review contact sheets (Claude does the actual judging).

Flags per image:  OPAQUE (no usable alpha) · EDGE (figure touches canvas edge = cropped)
                  SMALL / BIG (figure height off vs chibi_base by >25%, standing states only)
Usage: python scripts/qc.py DIR [--out outputs/review/NAME] [--states idle blink ...]
Writes one sheet per state (all candidates in a row) + metrics.json.
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[1]
BASE = REPO / "assets" / "reference" / "chibi_base.png"
SEATED = {"sleep", "drag"}


def fig_bbox(im: Image.Image):
    a = im.getchannel("A") if im.mode == "RGBA" else None
    hist = a.histogram() if a else None
    if a is None or sum(hist[:10]) / sum(hist) < 0.05:
        g = im.convert("L").point(lambda v: 255 if v < 235 else 0)   # non-white = figure
        return g.getbbox(), True
    return a.point(lambda v: 255 if v > 128 else 0).getbbox(), False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--out", default=str(REPO / "outputs" / "review" / "latest"))
    ap.add_argument("--states", nargs="*")
    ap.add_argument("--thumb", type=int, default=360)
    a = ap.parse_args()
    src, out = Path(a.dir), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    base_h = fig_bbox(Image.open(BASE))[0]
    base_h = base_h[3] - base_h[1]
    files = sorted(p for p in src.glob("*.png") if not p.name.startswith(("base_", "_")))
    states = a.states or sorted({p.name.rsplit("_", 2)[0] for p in files})
    try:
        font = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    metrics = {}
    for st in states:
        group = [p for p in files if p.name.rsplit("_", 2)[0] == st]
        if not group:
            continue
        T = a.thumb
        sheet = Image.new("RGB", (len(group) * (T + 8), T + 34), "white")
        for i, p in enumerate(group):
            im = Image.open(p).convert("RGBA") if Image.open(p).mode == "RGBA" else Image.open(p).convert("RGB")
            box, opaque = fig_bbox(im)
            W, H = im.size
            flags = []
            if opaque:
                flags.append("OPAQUE")
            if box and (box[0] <= 2 or box[1] <= 2 or box[2] >= W - 2 or box[3] >= H - 2):
                flags.append("EDGE")
            if box and st not in SEATED:
                r = (box[3] - box[1]) / base_h
                if r < 0.75:
                    flags.append(f"SMALL{r:.2f}")
                elif r > 1.25:
                    flags.append(f"BIG{r:.2f}")
            metrics[p.name] = {"bbox": box, "flags": flags}
            bg = Image.new("RGBA", im.size, (205, 225, 205, 255))
            bg.alpha_composite(im.convert("RGBA"))
            t = bg.convert("RGB").resize((T, int(T * H / W)))
            x = i * (T + 8)
            sheet.paste(t, (x, 30))
            d = ImageDraw.Draw(sheet)
            d.text((x + 4, 4), f"{p.stem.split('_')[-2] if p.stem.endswith('_') else p.stem}  {' '.join(flags)}",
                   fill=(200, 40, 0) if flags else (0, 0, 0), font=font)
        sheet.save(out / f"{st}.png")
    (out / "metrics.json").write_text(json.dumps(metrics, indent=1), encoding="utf-8")
    print(f"{len(metrics)} images, {sum(1 for m in metrics.values() if m['flags'])} flagged -> {out}")


if __name__ == "__main__":
    main()
