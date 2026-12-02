"""On-screen face size per clip frame: skin pixels (pale, low saturation) in the upper part of the figure,
scaled the way the pet draws the clip. Head width from hair outlines is unreliable for tilted/sleeping heads;
the face is not. python face_size.py idle sleep trans/idle__sleep:-1 ...  (name[:frame])"""
import json, re, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

R = Path(__file__).resolve().parents[2]; A = R / "assets" / "clips"
CM = json.loads((A / "clips.json").read_text(encoding="utf-8"))
TM = json.loads((A / "trans" / "trans.json").read_text(encoding="utf-8"))
src = (R / "app/renderer/pet.js").read_text(encoding="utf-8")
DISP = {k: float(v) for k, v in re.findall(r"(\w+): ([0-9.]+)", re.search(r"const DISP = \{([^}]*)\}", src).group(1))}
_c = {}
def frames(p):
    if p not in _c:
        d = Path(tempfile.mkdtemp())
        subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(p), str(d / "%03d.png")], check=True)
        _c[p] = sorted(d.glob("*.png"))
    return _c[p]
def face(im):
    a = np.asarray(im).astype(np.float32); r, g, b, al = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    mx = np.maximum(np.maximum(r, g), b); mn = np.minimum(np.minimum(r, g), b)
    skin = (al > 200) & (r > 215) & (g > 185) & (b > 160) & ((mx - mn) / mx < 0.22) & (r >= g) & (g >= b)
    ys = np.nonzero(al.max(1) > 200)[0]; y0, y1 = ys.min(), ys.max()
    skin[int(y0 + (y1 - y0) * .55):] = False                      # face is in the upper half
    lab, n = ndimage.label(skin)
    if not n: return np.nan, np.nan
    big = np.argmax(np.bincount(lab.ravel())[1:]) + 1; f = lab == big
    yy, xx = np.nonzero(f)
    return float(np.sqrt(f.sum())), float(xx.max() - xx.min())
if "--curve" in sys.argv:            # python face_size.py --curve file.webm|name ... : every frame, one line each
    for it in [a for a in sys.argv[1:] if a != "--curve"]:
        if it.endswith(".webm"):
            p = Path(it); m = json.loads(p.with_suffix(".json").read_text(encoding="utf-8")); disp = None
        elif it.startswith("trans/"):
            m = TM[it[6:]]; p = A / "trans" / f"{it[6:]}.webm"; disp = None if m.get("disp_baked") else m.get("disp")
        else:
            m = CM[it]; p = A / f"{it}.webm"; disp = None
        d0 = 1 if m.get("disp_baked") or "state" not in m else DISP.get(m.get("state"), 1)
        vals = []
        for i, f in enumerate(frames(p)):
            d = disp[i] if disp else d0
            vals.append(face(Image.open(f).convert("RGBA"))[0] * d / m["scale_vs_sprite"])
        v = np.array(vals)
        print(f"{Path(it).stem:20s} min {np.nanmin(v):5.1f} max {np.nanmax(v):5.1f}  " + " ".join(f"{x:.0f}" for x in v))
    sys.exit()
for it in sys.argv[1:]:
    name, _, fi = it.partition(":"); fi = int(fi or 0)
    if name.startswith("trans/"):
        n = name[6:]; m = TM[n]; p = A / "trans" / f"{n}.webm"
        d = 1 if m.get("disp_baked") else (m["disp"][fi] if "disp" in m else 1)
    else:
        m = CM[name]; p = A / f"{name}.webm"; d = 1 if m.get("disp_baked") else DISP.get(name, 1)
    k = d / m["scale_vs_sprite"]
    s, w = face(Image.open(frames(p)[fi]).convert("RGBA"))
    print(f"{it:24s} k={k:.3f}  face sqrt(area) {s * k:6.1f}px  face width {w * k:6.1f}px (screen units)")
