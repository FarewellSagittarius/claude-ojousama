"""Stack candidate eye sheets per clip: python stack.py clip1 clip2 ... -> eyeaudit/combo_<clip>.png"""
import sys
from pathlib import Path
from PIL import Image
D = Path(__file__).resolve().parents[2] / "outputs" / "debug" / "eyeaudit"
for c in sys.argv[1:]:
    ims = [Image.open(p) for p in sorted(D.glob(f"cand_{c}_v*.png"))]
    s = Image.new("RGB", (max(i.width for i in ims), sum(i.height for i in ims) + 8 * len(ims)), (40, 40, 40))
    y = 0
    for i in ims: s.paste(i, (0, y)); y += i.height + 8
    s.save(D / f"combo_{c}.png"); print(c, s.size)
