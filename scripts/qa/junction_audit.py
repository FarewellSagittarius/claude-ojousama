"""Size + position continuity at every hand-over, as the app draws it (k = S/scale_vs_sprite * disp).
For each transition a__b: compare its first frame with loop a's last frame and its last frame with loop b's
first frame: on-screen figure height, head width and feet-relative x of the torso. Also idle loop motion."""
import json, subprocess, tempfile, numpy as np
from pathlib import Path
from PIL import Image
from scipy import ndimage
R = Path(__file__).resolve().parents[2] / "assets" / "clips"
CM = json.loads((R / "clips.json").read_text(encoding="utf-8"))
TM = json.loads((R / "trans/trans.json").read_text(encoding="utf-8"))
DISP = {"talk": 0.93, "happy": 0.923, "shy": 0.96, "pout": 0.967, "sad": 0.874, "sleep": 0.886}
cache = {}
def fr(path):
    if path not in cache:
        d = Path(tempfile.mkdtemp())
        subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(path), str(d / "%03d.png")], check=True)
        cache[path] = [np.asarray(Image.open(p).convert("RGBA"))[..., 3] > 100 for p in sorted(d.glob("*.png"))]
    return cache[path]
def meas(a, m, k, i, wraps=0):
    lab, n = ndimage.label(a)
    if n > 1: a = lab == (np.argmax(np.bincount(lab.ravel())[1:]) + 1)
    ys = np.nonzero(a.any(1))[0]; y0, y1 = ys.min(), ys.max()
    hw = float(np.median(np.sort(a[y0 + int((y1 - y0) * .04): y0 + int((y1 - y0) * .16)].sum(1))[-5:]))
    band = a[y0 + int((y1 - y0) * .3): y0 + int((y1 - y0) * .6)]
    cx = float(np.nonzero(band)[1].mean())
    foot = m.get("foot0") or m.get("foot") or [320, 610]
    return (y1 - y0) * k, hw * k, (cx - foot[0]) * k
S = 1.0
def km(m, disp): return 1.21607 / m["scale_vs_sprite"] * disp
rows = []
for key, m in TM.items():
    a, b = m["from"], m["to"]
    if a not in CM or b not in CM: continue
    t = fr(R / "trans" / f"{key}.webm"); la = fr(R / f"{a}.webm"); lb = fr(R / f"{b}.webm")
    dt = m.get("disp", [DISP.get(a, 1)] * len(t) if False else None)
    d0, d1 = (1, 1) if m.get("disp_baked") else ((m["disp"][0], m["disp"][-1]) if "disp" in m else (DISP.get(a, 1), DISP.get(b, 1)))
    ma, mb = CM[a], CM[b]
    A_end = meas(la[-1], ma, km(ma, 1 if ma.get("disp_baked") else DISP.get(a, 1)), -1); T0 = meas(t[0], m, km(m, d0), 0)
    T1 = meas(t[-1], m, km(m, d1), -1); B0 = meas(lb[0], mb, km(mb, 1 if mb.get("disp_baked") else DISP.get(b, 1)), 0)
    rows.append((key, T0[0] / A_end[0], T0[1] / A_end[1], T0[2] - A_end[2], T1[0] / B0[0], T1[1] / B0[1], T1[2] - B0[2]))
print(f"{'transition':26s} start: height head dx   | end: height head dx")
for r in sorted(rows, key=lambda r: -max(abs(r[1] - 1), abs(r[4] - 1), abs(r[2] - 1), abs(r[5] - 1))):
    print(f"{r[0]:26s} {r[1]:.3f} {r[2]:.3f} {r[3]:+6.1f}   | {r[4]:.3f} {r[5]:.3f} {r[6]:+6.1f}")
# idle loop: per-frame torso x and height (screen units at k=0.5) -> any sudden shake?
la = fr(R / "idle.webm"); m = CM["idle"]
xs = [meas(f, m, 1, i) for i, f in enumerate(la)]
cx = np.array([x[2] for x in xs]); h = np.array([x[0] for x in xs])
st = np.abs(np.diff(np.r_[cx, cx[0]]))
print("idle torso x range", cx.min().round(1), cx.max().round(1), "max step", st.max().round(1), "at", int(st.argmax()),
      "height range", h.min(), h.max())
print("idle per-frame torso x:", " ".join(f"{v:.0f}" for v in cx))
