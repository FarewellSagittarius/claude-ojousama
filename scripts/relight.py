"""Match every transition's brightness/colour to the loops it connects (12-02: returning to idle stepped
3-10 Y darker, because Wan brightens a clip over its run while loops are colour-locked to their keyframe).

For a__b: frame 0 gets the colour transform that maps it onto loop a's last frame, the last frame the one that
maps it onto loop b's first frame (per-channel mean/spread of the opaque torso+skirt band, so blinks and
mouth shapes don't count), frames in between a smoothstep blend of the two. Pure gain/offset per frame.
Always works from the untouched original in outputs/relight_bak/, so it can be re-run after a loop changes.
python scripts/relight.py [name ...]      (default: every transition and act_* clip)"""
import json, shutil, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matte import bleed  # noqa: E402

R = Path(__file__).resolve().parents[1]
A = R / "assets" / "clips"; T = A / "trans"
BAK = R / "outputs" / "relight_bak"; BAK.mkdir(parents=True, exist_ok=True)


def decode(p):
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(p), str(d / "%03d.png")], check=True)
    return [np.asarray(Image.open(f).convert("RGBA")) for f in sorted(d.glob("*.png"))]


def stats(f):
    m = f[..., 3] > 230
    ys = np.nonzero(m.any(1))[0]; y0, y1 = ys.min(), ys.max(); h = y1 - y0
    band = np.zeros_like(m); band[y0 + int(h * .35): y0 + int(h * .85)] = True
    px = f[..., :3][m & band].astype(np.float32)
    return px.mean(0), px.std(0) + 1e-3


def xform(src, ref):
    (ms, ss), (mr, sr) = stats(src), stats(ref)
    g = np.clip(sr / ss, 0.85, 1.18)
    return g, mr - ms * g                      # x -> x*g + b


def lum(f):
    m, _ = stats(f); return float(m @ np.array([.2126, .7152, .0722]))


def relight(rel, before, after, fps):
    """rel: path under assets/clips; before/after: loop frames to match (None = keep that end)."""
    src = A / rel
    bak = BAK / rel.replace("/", "__")
    if not bak.exists(): shutil.copy2(src, bak)
    fr = decode(bak)
    g0, b0 = xform(fr[0], before) if before is not None else (np.ones(3), np.zeros(3))
    g1, b1 = xform(fr[-1], after) if after is not None else (np.ones(3), np.zeros(3))
    n = len(fr)
    for it in range(2):        # pass 2 removes the small bias the VP9 round trip adds (~1.7 Y, 12-02)
        d = Path(tempfile.mkdtemp())
        for i, f in enumerate(fr):
            t = i / (n - 1) if n > 1 else 0; w = t * t * (3 - 2 * t)
            g = g0 + (g1 - g0) * w; b = b0 + (b1 - b0) * w
            o = f.copy()
            o[..., :3] = np.clip(f[..., :3].astype(np.float32) * g + b, 0, 255).astype(np.uint8)
            Image.fromarray(bleed(o), "RGBA").save(d / f"{i:03d}.png")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(d / "%03d.png"),
                        "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "24", "-row-mt", "1",
                        "-auto-alt-ref", "0", str(src)], check=True)
        out = decode(src)
        if it == 0:
            if before is not None: b0 = b0 + (stats(before)[0] - stats(out[0])[0])
            if after is not None: b1 = b1 + (stats(after)[0] - stats(out[-1])[0])
    rep = []
    if before is not None: rep.append(f"start {lum(fr[0]) - lum(before):+.2f} -> {lum(out[0]) - lum(before):+.2f}")
    if after is not None: rep.append(f"end {lum(fr[-1]) - lum(after):+.2f} -> {lum(out[-1]) - lum(after):+.2f}")
    print(f"{rel:32s} gain {np.round(g0, 3)}..{np.round(g1, 3)}  " + "  ".join(rep), flush=True)


def main():
    tj = json.loads((T / "trans.json").read_text(encoding="utf-8"))
    cj = json.loads((A / "clips.json").read_text(encoding="utf-8"))
    loops = {}
    def loop(s):
        if s not in loops: loops[s] = decode(A / f"{s}.webm") if (A / f"{s}.webm").exists() else None
        return loops[s]
    want = set(sys.argv[1:])
    for name in sorted(tj):
        if want and name not in want: continue
        a, b = name.split("__")
        la, lb = loop(a), loop(b)
        relight(f"trans/{name}.webm", la[-1] if la else None, lb[0] if lb else None, tj[name].get("fps", 16))
    # act_* clips play from idle and back to idle
    idle = loop("idle")
    for p in sorted(A.glob("act_*.webm")):
        if want and p.stem not in want: continue
        relight(p.name, idle[-1], idle[0], cj.get(p.stem, {}).get("fps", 16))


if __name__ == "__main__":
    main()
