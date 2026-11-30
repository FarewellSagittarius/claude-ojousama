#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Export the reviewed frames as a dsh-desktop-pet pet (Codex-pet sheet format).

Spec (sereinmono/dsh-desktop-pet docs/adding-a-pet.md): pet.json + spritesheet,
1536x1872 px, 8 cols x 9 rows of 192x208 cells, transparent, unused cells empty.
Rows: idle6 running-right8 running-left8 waving4 jumping5 failed8 waiting6 running6 review6
Semantic use in the plugin: idle=IDLE/SLEEPING, waving=STARTING, running=THINKING/CODING/WORKING,
waiting=WAITING_FOR_USER, review=SUCCESS, failed=ERROR.

Usage: python scripts/export_dsh_pet.py [--install]
  --install copies the pet to ~/.dsh/desktop-pet/pets/claude-chan/
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from package import bbox, defringe, foot_x  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
FR = REPO / "outputs" / "frames"
OUT = REPO / "dsh-pet" / "claude-chan"
PREV = REPO / "dsh-pet" / "preview"
CW, CH, COLS = 192, 208, 8
FOOT = (96, 203)
IDLE_H = 176                      # figure height in the cell; leaves headroom for the jump
PET_ID = "claude-chan"

# (state, frame[, effect]) per cell; effect: ("squash",) or ("lift", px)
SQ = ("squash",)
ROWS = [
    ("idle", [("idle", "open")] * 5 + [("idle", "blink")]),
    ("running-right", [("walk", f) for f in ("step_l", "open", "step_r", "open") * 2]),
    ("running-left", [("walk", f) for f in ("step_l", "open", "step_r", "open") * 2]),
    # no dedicated wave yet: the raised-hand talk pose reads as a greeting
    ("waving", [("talk", "open"), ("talk", "closed"), ("talk", "open"), ("talk", "closed")]),
    ("jumping", [("idle", "open", SQ), ("drag", "open", ("lift", 10)), ("drag", "open", ("lift", 22)),
                 ("drag", "open", ("lift", 10)), ("idle", "open", SQ)]),
    ("failed", [("sad", "open")] * 3 + [("sad", "blink")] + [("sad", "open")] * 3 + [("sad", "blink")]),
    ("waiting", [("talk", "open"), ("talk", "closed")] * 2 + [("talk", "closed")] * 2),
    ("running", [("think", "open")] * 5 + [("think", "blink")]),
    ("review", [("happy", "open")] * 2 + [("happy", "blink")] + [("happy", "open")] * 2 + [("happy", "blink")]),
]

_cache = {}


def frame(state, name):
    k = (state, name)
    if k not in _cache:
        _cache[k] = defringe(Image.open(FR / state / f"{name}.png").convert("RGBA"))
    return _cache[k]


def place(state, name, effect, s, anchor_src):
    """Render one cell. The transform comes from the state's anchor frame so frames never jitter."""
    im = frame(state, name)
    b = bbox(anchor_src)
    fx, fy = foot_x(anchor_src, b), b[3]
    sx = sy = s
    lift = 0
    if effect and effect[0] == "squash":
        sx, sy = s * 1.05, s * 0.93
    elif effect and effect[0] == "lift":
        lift = effect[1]
    w, h = round(im.width * sx), round(im.height * sy)
    small = im.resize((w, h), Image.LANCZOS)
    cell = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    cell.alpha_composite(small, (round(FOOT[0] - fx * sx), round(FOOT[1] - lift - fy * sy)))
    return cell


def clipped(cell: Image.Image) -> bool:
    a = cell.getchannel("A")
    edges = [a.crop((0, 0, CW, 1)), a.crop((0, 0, 1, CH)), a.crop((CW - 1, 0, CW, CH))]
    return any(e.getextrema()[1] > 16 for e in edges)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--install", action="store_true")
    a = ap.parse_args()
    ib = bbox(frame("idle", "open"))
    s = IDLE_H / (ib[3] - ib[1])
    sheet = Image.new("RGBA", (CW * COLS, CH * len(ROWS)), (0, 0, 0, 0))
    PREV.mkdir(parents=True, exist_ok=True)
    problems = []
    for r, (row, cells) in enumerate(ROWS):
        imgs = []
        for i, spec in enumerate(cells):
            st, name = spec[0], spec[1]
            effect = spec[2] if len(spec) > 2 else None
            anchor = frame(st, "open")
            cell = place(st, name, effect, s, anchor)
            if cell.getchannel("A").getextrema()[1] == 0:
                problems.append(f"{row}[{i}] empty")
            if clipped(cell):
                problems.append(f"{row}[{i}] touches cell edge")
            sheet.alpha_composite(cell, (i * CW, r * CH))
            imgs.append(cell)
        g = []
        for c in imgs:
            bg = Image.new("RGBA", (CW, CH), (236, 240, 245, 255))
            bg.alpha_composite(c)
            g.append(bg.convert("RGB").resize((CW * 2, CH * 2), Image.NEAREST))
        g[0].save(PREV / f"{r}_{row}.gif", save_all=True, append_images=g[1:], duration=160, loop=0)
        print(f"row {r} {row}: {len(cells)} frames")
    OUT.mkdir(parents=True, exist_ok=True)
    sheet.save(OUT / "spritesheet.webp", lossless=True, quality=100, method=6)
    sheet.save(PREV / "spritesheet.png", optimize=True)
    (OUT / "pet.json").write_text(json.dumps({
        "id": PET_ID,
        "displayName": "Claude 大小姐",
        "description": "Chibi Claude-chan. Unofficial fan pet; character design (c) ZipZipPipe, "
                       "sheets from lmy414/ai-chan-sheets, CC BY-NC-SA 4.0, non-commercial.",
        "spritesheetPath": "spritesheet.webp"}, ensure_ascii=False, indent=2), encoding="utf-8")
    chk = Image.open(OUT / "spritesheet.webp")
    assert chk.size == (1536, 1872), chk.size
    print("sheet", chk.size, chk.mode, "| problems:", problems or "none")
    if a.install:
        dst = Path.home() / ".dsh" / "desktop-pet" / "pets" / PET_ID
        dst.mkdir(parents=True, exist_ok=True)
        for f in ("pet.json", "spritesheet.webp"):
            shutil.copy2(OUT / f, dst / f)
        print("installed ->", dst)


if __name__ == "__main__":
    main()
