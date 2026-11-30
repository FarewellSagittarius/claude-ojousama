#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Extract the 22 individual Claude-chan reference assets from the upstream
native section slices of lmy414/ai-chan-sheets (1:1 pixels, no resampling).

Upstream slices are cut from the full board with these rules
(scripts/make_native_slices.py upstream):
    top = section.y - 30 ; x0 = min(cell.x of section) - 40
so an asset at board (x, y) sits at (x - x0, y - top) inside its slice.

Usage:
    python scripts/extract_refs.py [UPSTREAM_REPO] [OUT_DIR]
Defaults: UPSTREAM_REPO = %CLAUDE_PET_AI_ROOT%/ai-chan-sheets (D:/AI/ai-chan-sheets)
          OUT_DIR       = <repo>/refs/claude
"""
import json
import os
import sys
from pathlib import Path

from PIL import Image

Image.MAX_IMAGE_PIXELS = None
SECTION_TOP_MARGIN = 30
CELL_X_MARGIN = 40
CHAR_PREFIX = "11_"  # 11_Claude娘_Anthropic

repo_root = Path(__file__).resolve().parents[1]
ai_root = Path(os.environ.get("CLAUDE_PET_AI_ROOT", "D:/AI"))
upstream = Path(sys.argv[1]) if len(sys.argv) > 1 else ai_root / "ai-chan-sheets"
out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else repo_root / "refs" / "claude"

char_dir = next(p for p in (upstream / "设定图").iterdir()
                if p.is_dir() and p.name.startswith(CHAR_PREFIX))
idx = json.loads((char_dir / "拼接布局与素材索引.json").read_text(encoding="utf-8"))
slices = {p.name.split("_原图")[0].replace("横版完整设定图_", ""): p
          for p in (char_dir / "原图切片").glob("*_原图.png")}

out_dir.mkdir(parents=True, exist_ok=True)
manifest = []
for sec in idx["sections"]:
    g = sec["group"]
    ps = [p for p in idx["placements"] if p["group"] == g]
    top = max(0, sec["y"] - SECTION_TOP_MARGIN)
    x0 = max(0, min(p["cell"][0] for p in ps) - CELL_X_MARGIN)
    with Image.open(slices[g]) as im:
        for p in ps:
            box = (p["x"] - x0, p["y"] - top,
                   p["x"] - x0 + p["width"], p["y"] - top + p["height"])
            if box[2] > im.width or box[3] > im.height or min(box) < 0:
                raise SystemExit(f"{p['id']}: box {box} outside slice {im.size}")
            crop = im.crop(box)
            dst = out_dir / f"{p['id']}.png"
            crop.save(dst, optimize=True)
            manifest.append({"id": p["id"], "group": g, "file": dst.name,
                             "size": list(crop.size)})

(out_dir / "manifest.json").write_text(
    json.dumps({"source": "lmy414/ai-chan-sheets " + char_dir.name,
                "license": "CC BY-NC-SA 4.0, character by ZipZipPipe",
                "assets": manifest}, ensure_ascii=False, indent=2),
    encoding="utf-8")
print(f"extracted {len(manifest)} assets -> {out_dir}")
