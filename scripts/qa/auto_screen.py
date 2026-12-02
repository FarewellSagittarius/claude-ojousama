"""Automatic pre-screen for clips (docs/ACCEPTANCE.md, section 2b). Flags candidates for the manual,
frame-by-frame review; it never passes a clip on its own.

Per clip (all CPU, base Python + opencv + scipy):
  motion     dynamic degree (VBench idea; Farneback optical flow instead of RAFT): mean flow magnitude
             inside the figure. ~0 = frozen.
  blink      eye-band darkness relative to frame 0; a blink is a dip below 0.8 that recovers.
  zoom       head width and figure height vs the first/last frame (push-in / pop).
  colour     mean figure colour vs frame 0 (Lab distance, drift over the clip).
  edge_flk   edge temporal flicker (dtSSD idea, no ground truth): alpha in a band around the outline,
             previous frame warped by the flow, mean |residual|.
  seam       loops: last->first change vs the median frame-to-frame change.
  flash      frames whose mean luminance jumps > 20/255; > 3 in any 1 s window fails (WCAG 2.3.1).
Identity vs the keyframe (DINO, VBench 'I2V subject consistency') is in dino_screen.py (needs torch).

python scripts/qa/auto_screen.py [file.webm | assets-rel ...]   (default: every clip in assets)
-> table on stdout + outputs/debug/auto_screen.json
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage

R = Path(__file__).resolve().parents[2]
A = R / "assets" / "clips"
FPS = 16
# thresholds (calibrated 12-02 against known-bad takes; see ACCEPTANCE.md)
TH = {"motion_min": 0.08, "zoom": 0.04, "colour": 6.0, "flk_spike": 4.0, "flk_abs": 0.08, "seam": 1.8, "cjump": 3.0}
# transitions change pose between two keyframes (head turns, book opens), so drift vs the straight ramp is
# looser there; a smear shows up as a one-frame colour spike (cjump) instead
TH_TRANS = {"zoom": 0.09, "colour": 13.0}


def frames(src: Path) -> list:
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(src), str(d / "%03d.png")], check=True)
    return [np.asarray(Image.open(p).convert("RGBA")) for p in sorted(d.glob("*.png"))]


def figure(a):
    m = a > 100
    lab, n = ndimage.label(m)
    return lab == (np.argmax(np.bincount(lab.ravel())[1:]) + 1) if n > 1 else m


def geometry(f):
    m = figure(f[..., 3])
    ys = np.nonzero(m.any(1))[0]; y0, y1 = ys.min(), ys.max(); h = y1 - y0
    head = float(np.median(np.sort(m[y0 + int(h * .04): y0 + int(h * .16)].sum(1))[-5:]))
    cx = int(np.median(np.nonzero(m[y0:y0 + int(h * .3)])[1]))
    return m, y0, h, head, cx


def screen(src: Path, is_loop: bool) -> dict:
    fr = frames(src)
    n = len(fr)
    g0 = geometry(fr[0]); gl = geometry(fr[-1])
    # a transition goes from one keyframe to another: compare against the straight ramp between its ends
    ramp = (lambda a, b, t: a + (b - a) * t) if not is_loop else (lambda a, b, t: (a + b) / 2)
    grey = [cv2.cvtColor(f[..., :3], cv2.COLOR_RGB2GRAY) for f in fr]
    labs = []
    motion, eye, zoom_h, zoom_b, colour, flk, steps, lum = [], [], [], [], [], [], [], []
    m0, y00, h00, _, cx0 = g0
    eye_box = (slice(y00 + int(h00 * .17), y00 + int(h00 * .31)), slice(cx0 - int(h00 * .15), cx0 + int(h00 * .15)))
    def dark(f):
        c = f[eye_box].astype(np.float32); l = c[..., :3] @ np.array([.299, .587, .114])
        return float(((l < 90) & (c[..., 3] > 128)).sum())
    d0 = max(dark(fr[0]), 1)
    for i, f in enumerate(fr):
        m, y0, h, head, cx = geometry(f)
        t = i / max(n - 1, 1)
        zoom_h.append(head / ramp(g0[3], gl[3], t)); zoom_b.append(h / ramp(g0[2], gl[2], t))
        eye.append(dark(f) / d0)
        px = f[..., :3][m].reshape(-1, 1, 3)
        lab = cv2.cvtColor(px, cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32).mean(0)
        labs.append(lab)
        lum.append(float(grey[i][m].mean()))
        if i:
            flow = cv2.calcOpticalFlowFarneback(grey[i - 1], grey[i], None, 0.5, 3, 15, 3, 5, 1.2, 0)
            mag = np.linalg.norm(flow, axis=-1)
            motion.append(float(mag[m].mean()))
            # warp previous alpha onto this frame, compare in the outline band
            hh, ww = m.shape
            gx, gy = np.meshgrid(np.arange(ww), np.arange(hh))
            back = cv2.calcOpticalFlowFarneback(grey[i], grey[i - 1], None, 0.5, 3, 15, 3, 5, 1.2, 0)
            prev_a = cv2.remap(fr[i - 1][..., 3].astype(np.float32) / 255, (gx + back[..., 0]).astype(np.float32),
                               (gy + back[..., 1]).astype(np.float32), cv2.INTER_LINEAR)
            band = ndimage.binary_dilation(m, iterations=3) & ~ndimage.binary_erosion(m, iterations=3)
            flk.append(float(np.abs(f[..., 3].astype(np.float32) / 255 - prev_a)[band].mean()))
            steps.append(float(np.abs(f.astype(np.float32) - fr[i - 1].astype(np.float32)).mean()))
    labs = np.array(labs)
    colour = [float(np.linalg.norm(labs[i] - ramp(labs[0], labs[-1], i / max(n - 1, 1)))) for i in range(n)]
    cj = [0.0] + [float(np.linalg.norm(labs[i] - (labs[i - 1] + labs[i + 1]) / 2)) for i in range(1, n - 1)] + [0.0]
    flk = np.array(flk); spike = float(flk.max() / max(np.median(flk), 1e-4))
    # blinks: dips below 0.8 that recover
    e = np.array(eye); closed = e < 0.8
    blinks = int(((~closed[:-1]) & closed[1:]).sum())
    seam = None
    if is_loop and fr[0].shape[0] == fr[0].shape[1]:      # world-space walks: seam is loop_err in clips.json
        wrap = float(np.abs(fr[0].astype(np.float32) - fr[-1].astype(np.float32)).mean())
        seam = wrap / max(float(np.median(steps)), 1e-3)
    jumps = np.nonzero(np.abs(np.diff(lum)) > 20)[0]
    flash = int(max((np.sum((jumps >= s) & (jumps < s + FPS)) for s in range(max(n - FPS, 1))), default=0))
    r = {"frames": n, "motion": round(float(np.mean(motion)), 3),
         "blinks": blinks, "eye_min": round(float(e.min()), 2),
         "zoom": round(float(max(np.abs(np.array(zoom_h) - 1).max(), np.abs(np.array(zoom_b) - 1).max())), 3),
         "zoom_at": int(np.argmax(np.abs(np.array(zoom_h) - 1))),
         "colour": round(float(max(colour)), 2), "colour_at": int(np.argmax(colour)),
         "edge_flk": round(float(flk.max()), 4), "edge_spike": round(spike, 1), "edge_flk_at": int(np.argmax(flk)) + 1,
         "cjump": round(max(cj), 2), "cjump_at": int(np.argmax(cj)),
         "seam": None if seam is None else round(seam, 2), "flash": flash}
    th = {**TH, **({} if is_loop else TH_TRANS)}
    flags = []
    if r["motion"] < TH["motion_min"]: flags.append("frozen")
    if is_loop and src.stem.startswith("idle") and blinks == 0: flags.append("no-blink")
    if r["zoom"] > th["zoom"]: flags.append(f"zoom@{r['zoom_at']}")
    if r["cjump"] > TH["cjump"]: flags.append(f"smear?@{r['cjump_at']}")
    if r["colour"] > th["colour"]: flags.append(f"colour@{r['colour_at']}")
    if spike > TH["flk_spike"] and r["edge_flk"] > TH["flk_abs"]: flags.append(f"edge-flicker@{r['edge_flk_at']}")
    if seam is not None and seam > TH["seam"]: flags.append("seam")
    if flash > 3: flags.append("FLASH")
    r["flags"] = flags
    return r


def main():
    args = sys.argv[1:]
    if not args:
        args = sorted(p.relative_to(A).with_suffix("").as_posix() for p in A.rglob("*.webm") if not p.name.startswith("_"))
    out = {}
    print(f"{'clip':32s} {'motion':>6s} {'blk':>3s} {'zoom':>6s} {'colour':>6s} {'edgeflk':>7s} {'spike':>5s} {'cjump':>5s} {'seam':>5s}  flags")
    for a in args:
        src = Path(a) if a.endswith(".webm") else A / f"{a}.webm"
        name = src.stem
        is_loop = "__" not in name and not name.startswith("act_") and src.parent.name != "trans"
        r = screen(src, is_loop)
        out[a] = r
        print(f"{name:32s} {r['motion']:6.3f} {r['blinks']:3d} {r['zoom']:6.3f} {r['colour']:6.2f} {r['edge_flk']:7.4f} {r['edge_spike']:5.1f} {r['cjump']:5.2f} "
              f"{'' if r['seam'] is None else r['seam']:>5}  {' '.join(r['flags'])}", flush=True)
    (R / "outputs" / "debug").mkdir(parents=True, exist_ok=True)
    (R / "outputs" / "debug" / "auto_screen.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
