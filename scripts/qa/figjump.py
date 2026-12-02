"""One-frame teleports on screen (log from CLAUDE_PET_PROBE=stroll, FIG lines): the figure's on-screen centre
moves at walking speed (a few px per rendered frame); any step > LIMIT that is undone within 3 frames, or any
step > 2*LIMIT at all, is reported. python figjump.py console.log [limit_px]"""
import re, sys
L = float(sys.argv[2]) if len(sys.argv) > 2 else 25
rows = [(float(m[1]), m[2], float(m[3]), m[4], m[5]) for m in
        (re.match(r"FIG (\S+) (\S+) x=(\S+) w=(\S+) t=(\S+)", l) for l in open(sys.argv[1], encoding="utf-8", errors="replace")) if m]
bad = 0
for i in range(1, len(rows) - 3):
    d = rows[i][2] - rows[i - 1][2]
    if abs(d) > L:
        back = any(abs(rows[j][2] - rows[i - 1][2]) < L for j in range(i + 1, i + 4))
        if back or abs(d) > 2 * L:
            bad += 1
            print(f"{rows[i][0]:8.3f} {rows[i][1]:12s} step {d:+7.1f}px {'(undone)' if back else ''}  "
                  + " | ".join(f"{r[2]:.0f} w{r[3]} t{r[4]}" for r in rows[i - 2:i + 4]))
print(f"{len(rows)} frames, {bad} jumps > {L:.0f}px")
