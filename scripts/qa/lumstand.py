"""On-screen hair brightness while she just stands (log from CLAUDE_PET_PROBE=lum:idle):
python lumstand.py console.log -> range, slow (0.5 s avg) range, biggest 0.5 s swing, per-second means"""
import re, sys
import numpy as np
t, y = [], []
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    m = re.match(r"LUM (\S+) idle:loop:idle t=\S+ Y=\S+ A=\d+ fade=1\.00 HY=(\S+)", line)
    if m and m[2] != "nan": t.append(float(m[1])); y.append(float(m[2]))
t, y = np.array(t), np.array(y)
sel = t > t[0] + 3; t, y = t[sel], y[sel]
fps = len(t) / (t[-1] - t[0]); k = max(1, int(fps * 0.5))
sm = np.convolve(y, np.ones(k) / k, "valid")
sw = max(sm[i:i + k].max() - sm[i:i + k].min() for i in range(0, len(sm) - k, max(1, k // 4)))
print(f"{t[-1]-t[0]:.0f} s standing, {fps:.0f} samples/s: hair Y {y.min():.1f}..{y.max():.1f} (raw), "
      f"0.5 s average {sm.min():.1f}..{sm.max():.1f}, biggest swing within 0.5 s {sw:.2f}")
sec = np.floor(t - t[0]).astype(int)
print("per-second:", " ".join(f"{y[sec == s].mean():.1f}" for s in range(sec.max() + 1)))
