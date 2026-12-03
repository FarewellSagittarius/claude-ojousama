"""Blink audit of every installed clip: python blink_audit.py
Loops (not sleep): exactly 1 full, short blink away from the seam (user 12-03: one blink per 5 s loop).
Transitions / act_*: 0 or 1 blink, full and short (a half-closed flutter reads as 似眨非眨).
Same blink detector and limits as blink_count.py."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(R / "scripts"))
from blinks import decode, find_blinks

A = R / "assets/clips"
cm = json.loads((A / "clips.json").read_text(encoding="utf-8"))
items = [(k, A / f"{k}.webm", "act" if k.startswith("act_") else "loop") for k in cm if (A / f"{k}.webm").exists()]
items += [(p.stem, p, "trans") for p in sorted((A / "trans").glob("*.webm"))]
bad = []
for k, p, kind in items:
    if k == "sleep" or "sleep" in k: continue                    # eyes closed by design
    fr = decode(p); n = len(fr)
    runs, op = find_blinks(fr)
    facts = [(a, b, b - a + 1, round(float(op[a:b + 1].min()), 2)) for a, b in runs]
    why = []
    if kind == "loop" and len(runs) != 1: why.append(f"{len(runs)} blinks (want 1)")
    if kind != "loop" and len(runs) > 1: why.append(f"{len(runs)} blinks (want 0-1)")
    for a, b, ln, mn in facts:
        if mn >= 0.6: why.append(f"half blink {a}-{b} ({mn})")
        if ln > 7: why.append(f"long {a}-{b} ({ln} fr)")
        if kind == "loop" and (a < 3 or b > n - 10): why.append(f"seam {a}-{b}")
    print(f"{'OK ' if not why else 'NO '} {kind:5s} {k:24s} {facts}  {'; '.join(why)}", flush=True)
    if why: bad.append(k)
print(f"\n{len(bad)} of {len(items)} fail: {bad}")
