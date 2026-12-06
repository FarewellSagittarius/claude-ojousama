"""Install a saved take into assets: python install_take.py trans:idle__write:r1 loop:idle:r2 ...
Also moves the clip's old originals out of the tone.py backup folders (outputs/blink_src, relight_bak, tone_bak;
transitions are stored there as trans__<name>.webm) into outputs/stale_bak/<name>_pre_<tag>/ - otherwise
tone.py re-tones the OLD clip and silently overwrites the new one (12-06: idle__talk / talk__idle)."""
import json, shutil, sys
from pathlib import Path
REPO = Path(r"D:\OneDrive\claude\claude-ojousama")
R = REPO / "assets" / "clips"
W = Path(r"D:\AI\work\basic")
O = REPO / "outputs"
for arg in sys.argv[1:]:
    kind, name, tag = arg.split(":")
    rel = f"trans/{name}.webm" if kind == "trans" else f"{name}.webm"
    stale = O / "stale_bak" / f"{name}_pre_{tag}"
    for d in ("blink_src", "relight_bak", "tone_bak"):
        for cand in (O / d / rel, O / d / rel.replace("/", "__")):
            if cand.exists():
                stale.mkdir(parents=True, exist_ok=True)
                shutil.move(str(cand), str(stale / f"{d}__{cand.name}"))
                print("  moved old original", cand.relative_to(O))
    base = R / "trans" if kind == "trans" else R
    mp = base / ("trans.json" if kind == "trans" else "clips.json")
    shutil.copy2(W / f"{name}_{tag}.webm", base / f"{name}.webm")
    allm = json.loads(mp.read_text(encoding="utf-8"))
    allm[name] = json.loads((W / f"{name}_{tag}.json").read_text(encoding="utf-8"))
    mp.write_text(json.dumps(allm, indent=1), encoding="utf-8")
    print("installed", arg)
