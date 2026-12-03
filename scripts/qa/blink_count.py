"""Does a generated clip blink the way it should? python blink_count.py clip.webm <count | lo-hi> [--clip]
Full closure (no half-closed flutter = 似眨非眨) is judged by eye with eye_zoom, not here.
Exit 0 only if: the blink count is as asked (loops: 1 - user 12-03 "5 s once is about right"; transitions and
act_*: 0-1 with --clip), each short (<= 7 frames incl. the half-closed frame either side, ~0.4 s), and for loops none in the
first 3 or last 9 frames (the loop seam cross-fades the last 8 frames into frame 0: a blink there ghosts).
Blinks are chosen at generation time (clip_prompts.json state#1, trans prompt), never edited afterwards."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from blinks import decode, find_blinks

src, want = Path(sys.argv[1]), sys.argv[2]
lo, _, hi = want.partition("-"); lo = int(lo); hi = int(hi or lo)
loop = "--clip" not in sys.argv
fr = decode(src); n = len(fr)
runs, op = find_blinks(fr)
facts = [(a, b, b - a + 1, round(float(op[a:b + 1].min()), 2)) for a, b in runs]
bad = []
if not lo <= len(runs) <= hi: bad.append(f"{len(runs)} blinks, wanted {want}")
for a, b, ln, mn in facts:
    # 12-04: no automatic half-blink verdict - fully shut eyes with her thick lash line measured 0.6-0.72 (idle_x1 f26,
    # idle_x3 f15-18 were clean full blinks). Full closure is judged by eye on eye_zoom before installing.
    if ln > 7: bad.append(f"{a}-{b} too long ({ln} frames)")
    if loop and (a < 3 or b > n - 10): bad.append(f"{a}-{b} at the loop seam")
print(f"{src.name}: {n} frames, blinks (start, end, frames, min openness) {facts} -> {'OK' if not bad else 'NO: ' + '; '.join(bad)}")
sys.exit(1 if bad else 0)
