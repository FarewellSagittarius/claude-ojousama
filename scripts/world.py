#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""World-space locomotion clips: the character really walks across a static wide canvas, and the app
draws every clip pixel at a fixed screen position (origin + u*k). Feet stay exactly where the video
model planted them -- no treadmill, no inferred speed.

Clip conventions (meta in assets/clips/clips.json or trans/trans.json):
  size   [w, h]       canvas size (832x480)
  foot0  [x, y]       clip px of the figure's anchor in frame 0 (image-centre x, feet y)
  end_dx              signed clip px between the first and the last keyframe (loop: per cycle)
  track_x [..]        per-frame torso offset vs frame 0 (only used to keep the figure inside the
                      pet canvas; any tracking error cancels because the frame is drawn compensated)

Usage:
  python scripts/world.py loop walk_left walk_right [--dist 360] [--fast]
  python scripts/world.py trans idle:walk_left walk_left:idle ... [--dist 80] [--fast]
  python scripts/world.py repost loop walk_left        (rebuild from ComfyUI output)
"""
import argparse
import json
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import clip as C  # noqa: E402
import derive  # noqa: E402
from package import defringe  # noqa: E402

WW, WH = 832, 480                 # clip size (app coordinates)
GX = 1.5                          # generated at 1248x720 on grey, cut out with BiRefNet, then downscaled
GW, GH = round(WW * GX), round(WH * GX)
FIG = 400                         # idle figure height in the clip
FOOT_Y = WH - 26
FPS = C.FPS
WORK = Path("D:/AI/work/world")


def _bbox(im):
    return im.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()


IDLE_H = None


def scale_for(state: str) -> float:
    """Common scale (idle figure -> FIG px); walking keyframes are shown at idle height."""
    global IDLE_H
    if IDLE_H is None:
        b = _bbox(Image.open(C.FR / "idle" / "open.png")); IDLE_H = b[3] - b[1]
    s = FIG / IDLE_H
    if state.startswith("walk"):
        b = _bbox(Image.open(C.FR / state / "open.png"))
        s *= IDLE_H / (b[3] - b[1])
    return s


def place(state: str, cx: float) -> Image.Image:
    """Keyframe on green, image centre at x=cx, feet on FOOT_Y."""
    src = defringe(Image.open(C.FR / state / "open.png").convert("RGBA"))
    s = scale_for(state) * GX * C.KF_SCALE.get(state, 1.0)
    im = src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS)
    cv = Image.new("RGBA", (GW, GH), C.BG + (255,))
    cv.alpha_composite(im, (round(cx * GX - im.width / 2), round(FOOT_Y * GX) - _bbox(im)[3]))
    return cv.convert("RGB")


# walking: eyes and feet are where the old fast-mode walks failed (lopsided lids, sliding / backwards steps)
WALK_NEG = "，滑步，脚在地上滑动，倒着走，原地踏步，脚穿过地面，腿交叉变形，多余的腿，书掉落，透明的头发，绿色的头发"


def wide_graph(a_img, b_img, prompt, frames, seed, prefix, quality, closed=False):
    g = C.graph(a_img, prompt, frames, seed, prefix, quality, end=b_img, closed=closed, neg_extra=C.EYE_NEG + WALK_NEG)
    g["flf"]["inputs"]["width"], g["flf"]["inputs"]["height"] = GW, GH
    return g


def torso_track(frames, max_shift=520):
    """x offset of the torso vs frame 0 (cross-correlation of the 30-60 % height band profile)."""
    def prof(f):
        a = f[..., 3] > 128
        rows = np.where(a.any(1))[0]
        h = rows.max() - rows.min()
        p = a[rows.min() + int(h * .3): rows.min() + int(h * .6)].sum(0).astype(np.float32)
        return p - p.mean()
    p0 = prof(frames[0])
    out = []
    for f in frames:
        c = np.correlate(np.pad(prof(f), (max_shift, max_shift)), p0, mode="valid")
        out.append(int(np.argmax(c)) - max_shift)
    return out


def shift_img(f, dx):
    out = np.zeros_like(f)
    if dx >= 0:
        out[:, dx:] = f[:, :f.shape[1] - dx]
    else:
        out[:, :dx] = f[:, -dx:]
    return out


def seam_to(frames, target, k=8):
    """Ease the last k frames into `target` (premultiplied lerp) -- loop seam onto the shifted frame 0."""
    t = target.astype(np.float32)
    pt = np.concatenate([t[..., :3] * t[..., 3:] / 255, t[..., 3:]], -1)
    out = list(frames)
    n = len(frames)
    for j in range(k):
        i = n - k + j
        w = C.ease((j + 1) / (k + 1))
        f = frames[i].astype(np.float32)
        pf = np.concatenate([f[..., :3] * f[..., 3:] / 255, f[..., 3:]], -1)
        m = pf * (1 - w) + pt * w
        a_ = np.maximum(m[..., 3:], 1e-3)
        out[i] = np.concatenate([m[..., :3] * 255 / a_, m[..., 3:]], -1).clip(0, 255).astype(np.uint8)
    return out


def _prem(f):
    f = f.astype(np.float32)
    return np.concatenate([f[..., :3] * f[..., 3:] / 255, f[..., 3:]], -1)


def find_loop(raw, track, jmin=36):
    """Loop length j: the frame whose pose, moved back by its own travel, best matches frame 0.
    Walking is periodic, so some j lands on the same gait phase; the loop then repeats with the
    origin advanced by track[j] and the feet never slide."""
    p0 = _prem(raw[0])[::2, ::2]
    best = (1e9, jmin)
    for j in range(jmin, len(raw)):
        pj = _prem(shift_img(raw[j], -track[j]))[::2, ::2]
        e = float(np.abs(pj - p0).mean())
        best = min(best, (e, j))
    print(f"  loop point j={best[1]} err={best[0]:.2f}", flush=True)
    return best[1], best[0]


def post(kind, name, files, meta, x0, end_dx, is_loop):
    """Key -> RGBA, boots fix, (loop: drop dup last frame + seam onto shifted frame 0), track, encode."""
    # frames go to a fresh folder outside OneDrive: a shorter loop must not pick up stale frames
    d = WORK / name
    if d.exists():
        shutil.rmtree(d)
    (d / "rgba_loop").mkdir(parents=True)
    mat = C.matte_frames([derive.COMFY / "output" / f for f in sorted(files)], bg=C.BG, tag=f"w_{name}_{int(time.time())}",
                         crop=True)                # 12-13: matte the figure, not the wide canvas (hair detail)
    if is_loop:                             # long walking runs drift the palette: hold frame 0's
        mat = C.color_lock(mat)
    raw = [np.asarray(Image.fromarray(f, "RGBA").resize((WW, WH), Image.LANCZOS)) for f in mat]
    # a free-run walk can carry her out of the canvas: stop at the first frame where she isn't whole
    # (an empty frame crashed torso_track and cost a whole hour-long take twice on 12-02 night)
    full = (raw[0][..., 3] > 128).sum()
    for i, f in enumerate(raw):
        al = f[..., 3] > 128
        if al.sum() < 0.85 * full or al[:, :3].any() or al[:, -3:].any():
            print(f"  {name}: figure leaves the canvas at frame {i}, keeping {i}", flush=True)
            raw = raw[:i]
            break
    track = torso_track(raw)
    if is_loop == "free":
        j, err = find_loop(raw, track)
        end_dx = track[j]
        raw = seam_to(raw[:j], shift_img(raw[0], end_dx), k=4)
        track = track[:j]
        meta = {**meta, "loop_err": round(err, 2)}
    elif is_loop:                                  # pinned: drop the duplicate end frame, plain cut
        # the FLF run already lands on frame 0 moved by end_dx (junction ~1x a normal step);
        # any cross-fade here only double-exposes the swinging boot
        raw = raw[:-1]
        track = track[:-1]
    for i, f in enumerate(raw):
        Image.fromarray(C.bleed(f), "RGBA").save(d / "rgba_loop" / f"{i:03d}.png")
    if kind == "trans":
        out = C.ASSET / "trans"; mp = out / "trans.json"; webm = out / f"{name}.webm"
    else:
        out = C.ASSET; mp = out / "clips.json"; webm = out / f"{name}.webm"
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(d / "rgba_loop" / "%03d.png"),
                    "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "24", "-row-mt", "1",
                    "-auto-alt-ref", "0", str(webm)], check=True)
    allm = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
    allm[name] = {**allm.get(name, {}), **meta, "world": True, "size": [WW, WH], "foot0": [x0, FOOT_Y],
                  "end_dx": end_dx, "track_x": track, "fps": FPS, "frames": len(raw), "disp_baked": True,
                  "matte": "crop"}      # 12-15: crop matte keeps clean edges; tone.py must not run walk_edges on it
    allm[name].pop("disp", None)
    allm[name].pop("ground_px", None); allm[name].pop("foot", None)
    mp.write_text(json.dumps(allm, indent=1), encoding="utf-8")
    return webm, track


WALK_PROMPT = ("A cute chibi anime girl with long orange hair walks to the {side} across the frame with a light, bouncy step, "
               "each boot planted firmly on the ground before the next one lifts, arms swinging a little, the book tucked "
               "under her arm, hair and skirt bouncing with each step. Fixed camera, she moves through the frame from her "
               "starting position and keeps walking." + C.STATIC)


def gen(kind, a, b, dist, quality, seed, length=None):
    """a -> b with b's keyframe displaced by `dist` along the walking direction of whichever end walks."""
    side = -1 if "walk_left" in (a, b) else 1
    end_dx = side * dist
    if kind == "loop" and not length:
        x0 = WW - 170 if side < 0 else 170       # start at the far side, leave the canvas to walk into
    else:
        x0 = WW / 2 - end_dx / 2                 # centre the whole move in the canvas
    sa, sb = scale_for(a), scale_for(b)
    place(a, x0).save(derive.COMFY / "input" / "claude" / "_w_A.png")
    place(b, x0 + end_dx).save(derive.COMFY / "input" / "claude" / "_w_B.png")
    if kind == "loop":
        name, frames = a, (length or 81)
        prompt = WALK_PROMPT.format(side="left" if side < 0 else "right")
    else:
        name, frames = f"{a}__{b}", C.TFRAMES
        prompt = ("The same cute chibi anime girl with long orange hair moves smoothly and naturally from the first pose "
                  "to the last pose, really stepping across the ground: " + C.TRANS[f"{a}:{b}"] + C.STATIC)
    g = wide_graph("_w_A", "_w_B", prompt, frames, seed, f"claude-ojousama/world/{name}/f", quality, closed=C.mouth_closed(a, b))
    if kind == "loop" and not length:
        del g["flf"]["inputs"]["end_image"]         # free run: the loop point is found afterwards
    files = derive.run(g)
    # every figure is placed FIG px tall in the clip (walking keyframes normalised to idle height),
    # so one mapping shows all of them at idle's on-screen height
    meta = {"scale_vs_sprite": round(2 * FIG / IDLE_H, 5), "seed": seed, "quality": quality, "mouth_closed": C.mouth_closed(a, b)}
    if kind == "trans":
        meta.update({"from": a, "to": b})
    mode = ("pinned" if length else "free") if kind == "loop" else False
    return post(kind, name, files, meta, round(x0), round(end_dx), mode)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["loop", "trans", "repost"])
    ap.add_argument("items", nargs="+")
    ap.add_argument("--dist", type=int)
    ap.add_argument("--fast", action="store_true", help="4-step lightning instead of the 20-step full model")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--free", action="store_true", help="loop: one free run (natural gait, loop point found afterwards), "
                    "full model unless --fast; no stride pinning")
    ap.add_argument("--match", help="loop: pin travel per cycle to this existing walk's (e.g. walk_left)")
    ap.add_argument("--tol", type=float, default=0.03, help="loop: accepted stride mismatch vs the pinned travel")
    ap.add_argument("--tries", type=int, default=8, help="loop: max free-run seeds to find a matching stride")
    a = ap.parse_args()
    if a.kind == "repost":
        kind, names = a.items[0], a.items[1:]
        mp = (C.ASSET / "trans" / "trans.json") if kind == "trans" else (C.ASSET / "clips.json")
        allm = json.loads(mp.read_text(encoding="utf-8"))
        for n in names:
            m = allm[n]
            fs = sorted(str(f.relative_to(derive.COMFY / "output")) for f in
                        (derive.COMFY / "output" / "claude-ojousama" / "world" / n).glob("f_*.png"))
            fs = fs if kind == "loop" else fs[-C.TFRAMES:]
            fs = fs[-m["frames"] - 1:] if kind == "loop" else fs
            w, tr = post(kind, n, fs, {}, m["foot0"][0], m["end_dx"], "pinned" if kind == "loop" else False)
            print(n, "reposted", w.name, "track end", tr[-1], flush=True)
        return
    if a.kind == "loop" and a.free:
        for it in a.items:
            seed = a.seed if a.seed is not None else random.randint(0, 2**48)
            t = time.time()
            w, tr = gen("loop", it, it, 0, not a.fast, seed)
            mm = json.loads((C.ASSET / "clips.json").read_text(encoding="utf-8"))[it]
            print(f"{it} seed={seed} {time.time()-t:.0f}s free -> {w.name} cycle {mm['frames']} frames "
                  f"{mm['end_dx']} px loop_err {mm.get('loop_err')}", flush=True)
        return
    if a.kind == "loop":
        D0 = abs(json.loads((C.ASSET / "clips.json").read_text(encoding="utf-8"))[a.match]["end_dx"]) if a.match else None
                           # travel per cycle of the first walk (or of --match): every later walk is pinned to the same
                           # value, so a stroll out and back (one cycle each way) ends exactly at home
        for it in a.items:
            seed = a.seed if a.seed is not None else random.randint(0, 2**48)
            t = time.time()
            # pass 1: free run (fast) -> where the gait naturally repeats
            gen("loop", it, it, 0, False, seed)
            mm = json.loads((C.ASSET / "clips.json").read_text(encoding="utf-8"))[it]
            j, dx = mm["frames"], mm["end_dx"]
            L = max(33, int(round(j / 4)) * 4 + 1)        # Wan length 4n+1 = one whole natural gait cycle
            nat = abs(dx * (L - 1) / j)                   # natural travel over that cycle
            if D0 is None:
                D = D0 = round(nat)
            else:
                # the loop must be ONE whole gait cycle (else the model has to fake the missing part of a
                # step and the stance foot slides) and travel D0 (so strolls out and back end at home).
                # Stride varies between seeds: try free runs until one's natural cycle travels ~D0.
                tries = [(abs(nat - D0) / D0, seed, j, dx, L)]
                while tries[-1][0] > a.tol and len(tries) < a.tries:
                    seed = random.randint(0, 2**48)
                    gen("loop", it, it, 0, False, seed)
                    mm = json.loads((C.ASSET / "clips.json").read_text(encoding="utf-8"))[it]
                    j, dx = mm["frames"], mm["end_dx"]
                    L = max(33, int(round(j / 4)) * 4 + 1)
                    tries.append((abs(abs(dx * (L - 1) / j) - D0) / D0, seed, j, dx, L))
                    print(f"{it}: try seed {seed}: cycle {j} frames, {abs(dx * (L - 1) / j):.0f} px at L={L} "
                          f"({tries[-1][0] * 100:.1f}% off {D0})", flush=True)
                err, seed, j, dx, L = min(tries)
                D = D0
                print(f"{it}: using seed {seed}, L={L}, pinned to {D0} ({err * 100:.1f}% foot slide)", flush=True)
            print(f"{it}: natural cycle {j} frames / {dx} px -> pinned loop L={L}, D={D}", flush=True)
            # pass 2: pinned first/last frame (end = start moved by D), full model unless --fast
            w, tr = gen("loop", it, it, D, not a.fast, seed, length=L)
            print(f"{it} seed={seed} {time.time()-t:.0f}s -> {w.name} track first/last {tr[0]} {tr[-1]}", flush=True)
        return
    for it in a.items:
        x, y = (it, it) if a.kind == "loop" else it.split(":")
        dist = a.dist if a.dist is not None else (360 if a.kind == "loop" else 80)
        seed = a.seed if a.seed is not None else random.randint(0, 2**48)
        t = time.time()
        w, tr = gen(a.kind, x, y, dist, not a.fast, seed)
        print(f"{it} seed={seed} {time.time()-t:.0f}s -> {w.name} track first/last {tr[0]} {tr[-1]}", flush=True)


if __name__ == "__main__":
    main()
