"""Blink class of loop takes: python blink_class.py a.webm b.webm ...  -> "<file> <n>" per take, n = number of
blinks if every blink is short (<= 7 frames) and away from the loop seam, else -1 (unusable).
12-04: Wan rarely obeys 'blink once' (talk: 0 of 6 seeds); takes with 0 and with 2 clean blinks are paired as
loop variants (pet.js variant_of, picked at random per cycle) so the average is one blink per 5 s loop.
Full closure (no half blink) is still judged by eye with eye_zoom."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from blinks import decode, find_blinks

for f in sys.argv[1:]:
    fr = decode(Path(f)); n = len(fr)
    runs, _ = find_blinks(fr)
    ok = all(b - a + 1 <= 7 and a >= 3 and b <= n - 10 for a, b in runs)
    if len(runs) == 2 and ok and runs[1][0] - runs[0][1] < 16: ok = False      # two blinks < 1 s apart: a flutter
    print(Path(f).name, len(runs) if ok else -1, runs, flush=True)
