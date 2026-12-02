import re, sys
import numpy as np
L, ev = [], []
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    m = re.match(r"LUM (\S+) (\S+) t=(\S+) Y=(\S+) A=(\d+) fade=(\S+) HY=(\S+)", line)
    if m and m[4] != "nan" and m[7] != "nan":
        L.append((float(m[1]), m[2], float(m[4]), float(m[7])))
    elif line.startswith(("ENTER", "TRANS")) and L:
        ev.append((L[-1][0], line.strip()))
t = np.array([x[0] for x in L]); Y = np.array([x[3] for x in L])     # hair luminance
# smooth over ~0.1 s to drop sampling noise
k = 7; Ys = np.convolve(np.pad(Y, k // 2, mode="edge"), np.ones(k) / k, "valid")
worst = []
for te, e in ev:
    row = []
    for dt in np.arange(-1.0, 2.01, 0.2):
        i = min(np.searchsorted(t, te + dt), len(Y) - 1); row.append(f"{Ys[i]:5.1f}")
    sel = (t > te - 1.2) & (t < te + 2.0)
    seg = Ys[sel]
    print(f"{e[:28]:28s} t={te:6.1f}  " + " ".join(row) + f"   range {seg.max() - seg.min():4.1f}")
    worst.append(seg.max() - seg.min())
print("hair Y on screen, columns -1.0s .. +2.0s every 0.2s (0 = event); whole run:",
      f"{Ys.min():.1f}..{Ys.max():.1f}, worst window range {max(worst):.1f}")
