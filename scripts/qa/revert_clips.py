"""Put rejected clips back to git HEAD: webm and their metadata entry. python revert_clips.py loop:idle trans:idle__write ..."""
import json, subprocess, sys
from pathlib import Path
R = Path(__file__).resolve().parents[2]
for arg in sys.argv[1:]:
    kind, name = arg.split(":")
    rel = f"assets/clips/{name}.webm" if kind == "loop" else f"assets/clips/trans/{name}.webm"
    meta = "assets/clips/clips.json" if kind == "loop" else "assets/clips/trans/trans.json"
    subprocess.run(["git", "-C", str(R), "checkout", "HEAD", "--", rel], check=True)
    head = json.loads(subprocess.run(["git", "-C", str(R), "show", f"HEAD:{meta}"], capture_output=True, check=True).stdout)
    cur = json.loads((R / meta).read_text(encoding="utf-8"))
    cur[name] = head[name]
    (R / meta).write_text(json.dumps(cur, indent=1), encoding="utf-8")
    print("reverted", kind, name)
