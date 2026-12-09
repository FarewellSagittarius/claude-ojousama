"""Put rejected clips back to git HEAD: webm and their metadata entry. python revert_clips.py loop:idle trans:idle__write ...
A clip that is not in HEAD yet (first take of a new act) is moved to outputs/stale_bak/new_clips/ and its
metadata entry dropped (12-09: `git checkout` failed on those and left untested takes where the app loads them)."""
import json, shutil, subprocess, sys, time
from pathlib import Path
R = Path(__file__).resolve().parents[2]
for arg in sys.argv[1:]:
    kind, name = arg.split(":")
    rel = f"assets/clips/{name}.webm" if kind == "loop" else f"assets/clips/trans/{name}.webm"
    meta = "assets/clips/clips.json" if kind == "loop" else "assets/clips/trans/trans.json"
    tracked = subprocess.run(["git", "-C", str(R), "cat-file", "-e", f"HEAD:{rel}"], capture_output=True).returncode == 0
    cur = json.loads((R / meta).read_text(encoding="utf-8"))
    if tracked:
        subprocess.run(["git", "-C", str(R), "checkout", "HEAD", "--", rel], check=True)
        head = json.loads(subprocess.run(["git", "-C", str(R), "show", f"HEAD:{meta}"], capture_output=True, check=True).stdout)
        cur[name] = head[name]
    else:
        if (R / rel).exists():
            d = R / "outputs" / "stale_bak" / "new_clips"; d.mkdir(parents=True, exist_ok=True)
            shutil.move(str(R / rel), str(d / f"{name}_{time.strftime('%m%d_%H%M%S')}.webm"))
        cur.pop(name, None)
    (R / meta).write_text(json.dumps(cur, indent=1), encoding="utf-8")
    print("reverted", kind, name, "" if tracked else "(new: moved out, entry dropped)")
