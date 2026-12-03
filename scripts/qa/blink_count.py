"""Does a generated loop blink the way its prompt asked? python blink_count.py clip.webm <expected count>
Exit 0 only if: exactly <expected> blinks, each a full close (eye openness min < 0.6 of the median), each short
(<= 7 frames incl. the half-closed frame either side, i.e. ~0.4 s), none in the first 3 or last 9 frames (the loop
seam cross-fades the last 8 frames into frame 0: a blink there ghosts). Prints the facts either way.
12-03: blinks are chosen at generation time (prompt variants idle#0/#1/#2 ...), never edited afterwards."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from blinks import decode, find_blinks

src, want = Path(sys.argv[1]), int(sys.argv[2])
fr = decode(src); n = len(fr)
runs, op = find_blinks(fr)
facts = [(a, b, b - a + 1, round(float(op[a:b + 1].min()), 2)) for a, b in runs]
bad = []
if len(runs) != want: bad.append(f"{len(runs)} blinks, wanted {want}")
for a, b, ln, mn in facts:
    if mn >= 0.6: bad.append(f"{a}-{b} half blink (openness {mn})")
    if ln > 7: bad.append(f"{a}-{b} too long ({ln} frames)")
    if a < 3 or b > n - 10: bad.append(f"{a}-{b} at the loop seam")
print(f"{src.name}: {n} frames, blinks (start, end, frames, min openness) {facts} -> {'OK' if not bad else 'NO: ' + '; '.join(bad)}")
sys.exit(1 if bad else 0)
