"""Save the clip just generated (webm + its meta entry) as a numbered take: python snap_take.py <loop|trans> <name> <tag>"""
import json, shutil, sys
from pathlib import Path
R = Path(__file__).resolve().parents[2] / "assets" / "clips"
W = Path(r"D:\AI\work\basic"); W.mkdir(parents=True, exist_ok=True)
kind, name, tag = sys.argv[1:4]
base = R / "trans" if kind == "trans" else R
meta = json.loads((base / ("trans.json" if kind == "trans" else "clips.json")).read_text(encoding="utf-8"))[name]
shutil.copy2(base / f"{name}.webm", W / f"{name}_{tag}.webm")
(W / f"{name}_{tag}.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
print("saved", name, tag)
