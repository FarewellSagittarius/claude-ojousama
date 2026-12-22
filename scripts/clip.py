#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Smooth looping animation clips: Wan 2.2 I2V 14B first-last-frame with the SAME keyframe at
both ends (seamless loop), lightx2v 4-step LoRAs, on a pure-green background, then chroma-keyed
to RGBA and encoded as transparent VP9 WebM for the Electron app (assets/clips/<state>.webm).

Usage: python scripts/clip.py idle [think ...] [--frames 81] [--seed N] [--keep]
Review frames/contact sheets land in outputs/clips/<state>/.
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
import derive  # noqa: E402
from matte import bleed, color_lock, matte_frames  # noqa: E402
from package import defringe  # noqa: E402

REPO = derive.REPO
FR = REPO / "outputs" / "frames"
OUTC = REPO / "outputs" / "clips"
ASSET = REPO / "assets" / "clips"
SIDE = 640                      # video canvas (multiple of 16)
FIG_H = 560                     # figure height in the 640 px video
GREEN = (0, 255, 0)
# 12-01 night: generate on flat neutral grey at 960 px and cut her out with BiRefNet (scripts/matte.py).
# Chroma keying green left olive/green strands in her hair that no post-processing could remove, and at
# 640 px her face is only a few dozen pixels wide (eyes deform). Assets stay 640 px: everything below
# is in 640-px coordinates; only the generation canvas is GEN.
BG = (128, 128, 128)
GEN = 960
GS = GEN / 640
# Head-size unification, baked into generation: the state keyframes were drawn with bigger heads than
# idle (talk/happy ~+10 %, sad +19 %, the sitting sleep pose stretched to standing height). Each state is
# placed this much smaller in its clips (about the feet), so a transition goes between equal-sized heads
# and Wan has no size change to invent. Clips made this way carry "disp_baked" and the app does not
# rescale them again (DISP in pet.js is only for the older clips).
KF_SCALE = {"sleep": 0.886}   # 12-05: state keyframes are now edits of idle (same body size and head ratio), the per-state shrink made the whole figure smaller (user)
FPS = 16
NEG = ("色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，JPEG压缩残留，"
       "丑陋的，残缺的，多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，"
       "杂乱的背景，背景变化，镜头移动，镜头缩放，人物走出画面，换衣服，换发型")
STATIC = " The camera is completely static, the framing never changes, the background stays plain solid neutral grey."
# Wan likes to 'push in' mid-clip (her head grows, then snaps back): forbid camera moves explicitly
ZOOM_NEG = "，镜头推进，镜头拉近，放大，特写，镜头移动，人物变大，头变大"
# Wan likes to animate mouths on its own; outside talking/laughing her mouth must stay still.
# (Only effective with --quality: the 4-step LoRA runs at cfg 1, where the negative prompt is ignored.)
MOUTH_POS = " Her mouth stays softly closed and still the whole time; she is not talking."
MOUTH_NEG = "，说话，张嘴，嘴巴一张一合，嘴唇在动，口型变化，唱歌，打哈欠"
MOUTH_FREE = {"talk", "happy"}           # states whose mouth may move
# eyes: Wan sometimes deforms them mid-blink (write->idle had half-closed, lopsided lids for two frames)
EYE_NEG = "，眼睛变形，两只眼睛不对称，一只眼睁一只眼闭，眼皮线条错乱，眼睛模糊，眨单眼，抛媚眼，斗鸡眼，对眼，眯眼坏笑，半闭着眼，慢慢闭眼，犯困"
# per-state extra negatives: the resting pose must stay calm with open eyes (blinks only)
EXTRA_NEG = {"act_stretch": "，手臂张开，举起双臂，甩动书本，书飞出去，大幅度动作",
             "act_flower": "，长时间闭眼，透明的手，多余的手",
             # batch 3 (timed): props appear in the free hand and must leave cleanly
             "act_tea": "，透明的手，多余的手，物品变形，茶水洒出，书掉落",
             "act_lunch": "，透明的手，多余的手，物品变形，吃东西，书掉落",
             "act_xmas": "，透明的手，多余的手，物品变形，书掉落",
             "act_dinner": "，吃东西，透明的手，多余的手",
             "act_newyear": "，转身，坐下，书掉落，大幅度动作",
             "act_toji": "，透明的手，多余的手，大幅度动作",
             "act_setsubun": "，透明的手，多余的手，物品变形，撒豆子，豆子飞出，吃东西，书掉落",
             "act_hanami": "，透明的手，多余的手，物品变形，花瓣飘落，漫天花瓣，书掉落",
             "act_tanabata": "，透明的手，多余的手，物品变形，文字，书掉落",
             "act_tsukimi": "，透明的手，多余的手，物品变形，吃东西，团子掉落，书掉落",
             "idle": "，长时间闭眼，眯眼，打瞌睡，低头，转头，歪头，身体摇晃，大幅度动作，手臂动作，表情变化"}


def mouth_closed(*states) -> bool:
    return not any(s in MOUTH_FREE for s in states)
PROMPTS = json.loads((REPO / "scripts" / "clip_prompts.json").read_text(encoding="utf-8"))


def keyframe_on_green(state: str) -> tuple[str, dict]:
    """Place the reviewed keyframe on a green square; remember the transform for the app."""
    # one-shot idle actions ("act_*") start and end on the resting keyframe
    src = defringe(Image.open(FR / ("idle" if state.startswith("act_") else state) / "open.png").convert("RGBA"))
    bb = src.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()
    s = FIG_H / (bb[3] - bb[1])                 # figure fills most of the frame -> more face detail
    im = src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS)
    a = np.asarray(im.getchannel("A"))
    rows = np.where(a.max(1) > 128)[0]
    foot = rows.max()
    ox = (SIDE - im.width) // 2
    oy = SIDE - 30 - foot                       # feet 30 px above the bottom edge
    ks = KF_SCALE.get(state, 1.0)
    big = src.resize((round(src.width * s * GS * ks), round(src.height * s * GS * ks)), Image.LANCZOS)
    cv = Image.new("RGBA", (GEN, GEN), BG + (255,))
    cv.alpha_composite(big, (round((GEN - big.width) / 2), round((SIDE - 30) * GS) - _bbox(big)[3]))
    name = f"_clip_{state}"
    cv.convert("RGB").save(derive.COMFY / "input" / "claude" / f"{name}.png")
    # sprite (512 canvas, feet at y=500) -> clip pixel mapping, for the renderer
    k = s * 2
    if state.startswith("walk"):
        # walking keyframes come out a little taller than the standing set: show them at idle's height
        ib = Image.open(FR / "idle" / "open.png").getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()
        k *= (bb[3] - bb[1]) / (ib[3] - ib[1])
    return name, {"scale_vs_sprite": round(k, 5), "foot": [SIDE // 2, int(oy + foot)], "disp_baked": True}


def graph(img: str, prompt: str, frames: int, seed: int, prefix: str, quality: bool = False, end: str = None,
          closed: bool = False, neg_extra: str = "") -> dict:
    if closed:
        prompt = prompt.replace(STATIC, "") + MOUTH_POS + (STATIC if STATIC in prompt else "")
    g = {
        "clip": {"class_type": "CLIPLoader", "inputs": {"clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "type": "wan", "device": "default"}},
        "vae": {"class_type": "VAELoader", "inputs": {"vae_name": "wan_2.1_vae.safetensors"}},
        "pos": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["clip", 0], "text": prompt}},
        "neg": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["clip", 0], "text": NEG + ZOOM_NEG + (MOUTH_NEG if closed else "") + neg_extra}},
        "img": {"class_type": "LoadImage", "inputs": {"image": f"claude/{img}.png"}},
        "img2": {"class_type": "LoadImage", "inputs": {"image": f"claude/{end or img}.png"}},
        "flf": {"class_type": "WanFirstLastFrameToVideo", "inputs": {
            "positive": ["pos", 0], "negative": ["neg", 0], "vae": ["vae", 0], "width": GEN, "height": GEN,
            "length": frames, "batch_size": 1, "start_image": ["img", 0], "end_image": ["img2", 0]}},
    }
    for tag, unet, lora in (("hi", "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", "wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors"),
                            ("lo", "wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors", "wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors")):
        g[f"u{tag}"] = {"class_type": "UNETLoader", "inputs": {"unet_name": unet, "weight_dtype": "default"}}
        if quality:
            g[f"m{tag}"] = {"class_type": "ModelSamplingSD3", "inputs": {"model": [f"u{tag}", 0], "shift": 8.0}}
        else:
            g[f"l{tag}"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": [f"u{tag}", 0], "lora_name": lora, "strength_model": 1.0}}
            g[f"m{tag}"] = {"class_type": "ModelSamplingSD3", "inputs": {"model": [f"l{tag}", 0], "shift": 5.0}}
    steps, split, cfg = (20, 10, 3.5) if quality else (4, 2, 1.0)
    common = {"positive": ["flf", 0], "negative": ["flf", 1], "steps": steps, "cfg": cfg,
              "sampler_name": "euler", "scheduler": "simple"}
    g["k1"] = {"class_type": "KSamplerAdvanced", "inputs": {**common, "model": ["mhi", 0], "latent_image": ["flf", 2],
               "add_noise": "enable", "noise_seed": seed, "start_at_step": 0, "end_at_step": split,
               "return_with_leftover_noise": "enable"}}
    g["k2"] = {"class_type": "KSamplerAdvanced", "inputs": {**common, "model": ["mlo", 0], "latent_image": ["k1", 0],
               "add_noise": "disable", "noise_seed": 0, "start_at_step": split, "end_at_step": 10000,
               "return_with_leftover_noise": "disable"}}
    g["dec"] = {"class_type": "VAEDecode", "inputs": {"samples": ["k2", 0], "vae": ["vae", 0]}}
    g["save"] = {"class_type": "SaveImage", "inputs": {"images": ["dec", 0], "filename_prefix": prefix}}
    return g


def to_asset(paths: list, tag: str) -> list:
    """Generated GEN-px frames on grey -> 640-px RGBA (BiRefNet matte + unmixing, then downscale)."""
    rgba = matte_frames(paths, bg=BG, tag=f"{tag}_{int(time.time())}")
    if "__" not in tag:                     # loops start and end on the keyframe: hold its palette
        rgba = color_lock(rgba)
    return [np.asarray(Image.fromarray(f, "RGBA").resize((SIDE, SIDE), Image.LANCZOS)) for f in rgba]


def key_green(rgb: np.ndarray) -> np.ndarray:
    """Chroma key + despill. The design has no green, so clamping G to max(R,B) is safe everywhere."""
    f = rgb.astype(np.float32)
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    green = g - np.maximum(r, b)                      # 0 for the character, ~255 for the backdrop
    alpha = 1 - np.clip((green - 40) / (150 - 40), 0, 1)
    g2 = np.minimum(g, np.maximum(r, b))              # despill
    out = np.stack([r, g2, b, alpha * 255], -1)
    return out.clip(0, 255).astype(np.uint8)


def stabilize(frames: list, max_shift: int = 60) -> list:
    """Remove horizontal drift of a walk-in-place clip.

    bbox centres jitter with flying hair (measured: a 40/255 frame-step spike), so instead match the
    column profile of the torso band to frame 0 by cross-correlation, smooth the shifts, and only
    correct when the drift is real (> 6 px)."""
    def profile(f):
        a = f[..., 3] > 128
        rows = np.where(a.any(1))[0]
        h = rows.max() - rows.min()
        band = a[rows.min() + int(h * 0.30): rows.min() + int(h * 0.60)]
        return band.sum(0).astype(np.float32)
    p0 = profile(frames[0])
    p0 -= p0.mean()
    shifts = []
    for f in frames:
        pf = profile(f); pf -= pf.mean()
        best, arg = -1e18, 0
        for dx in range(-max_shift, max_shift + 1):
            c = float(np.dot(p0, np.roll(pf, dx)))
            if c > best:
                best, arg = c, dx
        shifts.append(arg)
    k = 9
    pad = np.pad(np.array(shifts, dtype=np.float32), k // 2, mode="wrap")
    smooth = np.convolve(pad, np.ones(k) / k, mode="valid")
    if np.abs(smooth).max() <= 6:
        return frames
    return [np.roll(f, int(round(dx)), axis=1) if round(dx) else f for f, dx in zip(frames, smooth)]


CREAM = np.array([238, 228, 212], dtype=np.float32)   # boots / frill colour on the design sheet
BROWN = np.array([150, 92, 58], dtype=np.float32)     # boot laces


def fix_boots(f: np.ndarray) -> np.ndarray:
    """Wan smears fast-moving cream boots into pink/green chroma noise (it is in the raw frames, not the key).
    In the lowest 16 % of the figure, give bright low-saturation pixels the design's cream chroma
    while keeping their brightness; saturated (orange) and dark (laces, black skirt) pixels are untouched."""
    a = f[..., 3]
    rows = np.where((a > 128).any(1))[0]
    if len(rows) == 0:
        return f
    y0 = int(rows.max() - (rows.max() - rows.min()) * 0.16)
    rgb = f[y0:, :, :3].astype(np.float32)
    mx, mn = rgb.max(-1), rgb.min(-1)
    sat = (mx - mn) / np.maximum(mx, 1)
    lum = rgb @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    w = np.clip((lum - 140) / 30, 0, 1) * np.clip((0.42 - sat) / 0.12, 0, 1)
    # off-palette hues (green, magenta/pink) don't exist on the boots at all: always recolour those,
    # bright ones to cream, darker ones to the brown of the laces
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    off = ((g > np.maximum(r, b) + 6) | ((b > g + 10) & (r > g + 10))) & (f[y0:, :, 3] > 40)
    w = np.maximum(w, off.astype(np.float32))
    cream_l = float(CREAM @ np.array([0.299, 0.587, 0.114], dtype=np.float32))
    brown_l = float(BROWN @ np.array([0.299, 0.587, 0.114], dtype=np.float32))
    ref = np.where((lum < 120)[..., None], BROWN[None, None, :] / brown_l, CREAM[None, None, :] / cream_l)
    target = ref * lum[..., None]
    out = f.copy()
    out[y0:, :, :3] = (rgb * (1 - w[..., None]) + target * w[..., None]).clip(0, 255).astype(np.uint8)
    return out


SEAM = 8   # frames (0.5 s) over which the loop end eases back into frame 0
# A blink inside the seam window gets cross-faded with frame 0's open eyes -> ghosted double eyes.
# Per state: shorter window that starts after the last blink (think blinks at raw 73-77, eyes open from 78).
SEAM_K = {"think": 2, "talk": 2}   # talk: fast mouth -> an 8-frame (and 3-frame) seam cross-fade ghosts the mouth (12-06 talk_k1/k3)


def seam(frames: list, k: int = SEAM) -> list:
    """The last generated frames snap to the conditioning image, so last->first jumped 3-5x the normal
    frame step (measured). Ease the final k frames into frame 0 (premultiplied lerp) for an invisible wrap."""
    n = len(frames)
    f0 = frames[0].astype(np.float32)
    p0 = np.concatenate([f0[..., :3] * f0[..., 3:] / 255, f0[..., 3:]], -1)
    out = list(frames)
    for j in range(k):
        i = n - k + j
        w = ease((j + 1) / (k + 1))
        f = frames[i].astype(np.float32)
        pf = np.concatenate([f[..., :3] * f[..., 3:] / 255, f[..., 3:]], -1)
        m = pf * (1 - w) + p0 * w
        a = np.maximum(m[..., 3:], 1e-3)
        out[i] = np.concatenate([m[..., :3] * 255 / a, m[..., 3:]], -1).clip(0, 255).astype(np.uint8)
    return out


def settled(frames: list, k: int = SEAM, still: float = 1.2) -> int:
    """Acts: how many of the last k frames she already stands still in. Cross-fading frames where she is still
    moving shows two outlines (12-22: act_tanabata u1, act_hanami t3, frames 40-45)."""
    p = [f[..., :3].astype(np.float32) * f[..., 3:] / 255 for f in frames[-k:]]
    n = 1
    while n < k and np.abs(p[-n] - p[-n - 1]).mean() < still:
        n += 1
    return n if n > 1 else 0


def ease(x):
    return x * x * (3 - 2 * x)


def encode(state: str, d: Path, meta: dict) -> Path:
    # edge pixels carry leftover key colour (pinkish/green fringes on the white boots after VP9 + keying):
    # recolour them from the nearby solid interior, same as the sprite packager does
    raw = [np.asarray(Image.open(f).convert("RGBA")) for f in sorted((d / "rgba").glob("*.png"))]
    loop = d / "rgba_loop"
    loop.mkdir(exist_ok=True)   # overwrite in place: OneDrive may lock files we just wrote
    for i, f in enumerate(seam(raw, SEAM_K.get(state, settled(raw) if state.startswith("act_") else SEAM))):
        Image.fromarray(bleed(f), "RGBA").save(loop / f"{i:03d}.png")
    ASSET.mkdir(parents=True, exist_ok=True)
    webm = ASSET / f"{state}.webm"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(loop / "%03d.png"),
                    "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "24", "-row-mt", "1",
                    "-auto-alt-ref", "0", str(webm)], check=True)
    meta.update({"fps": FPS, "frames": len(raw), "size": SIDE})
    if state.startswith("walk"):
        meta["ground_px"] = ground_speed(state)
    mp = ASSET / "clips.json"
    allm = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
    allm[state] = {**allm.get(state, {}), **meta}
    mp.write_text(json.dumps(allm, indent=1), encoding="utf-8")
    return webm


def ground_speed(state: str) -> list:
    """Per-frame travel (clip px) that keeps the planted foot fixed on the ground.

    In a walk-in-place clip the foot touching the ground slides backwards; the window has to move
    forwards by exactly that much, frame by frame (a constant speed made her skate when her feet
    paused and look slow when she stepped quickly). Measured by cross-correlating the column profile
    of the lowest 10 px of the figure between consecutive frames. Large backward jumps are the
    moment the other foot takes over the contact -> replaced by the neighbours' mean."""
    fs = sorted((OUTC / state / "rgba_loop").glob("*.png"))
    fr = [np.asarray(Image.open(f)) for f in fs]

    def prof(f, band=10):
        a = f[..., 3] > 128
        bot = np.where(a.any(1))[0].max()
        return a[bot - band + 1: bot + 1].sum(0).astype(np.float32)

    def shift(pp, q, m=30):
        best, arg = -1e18, 0
        for dx in range(-m, m + 1):
            c = float(np.dot(pp, np.roll(q, -dx)))
            if c > best:
                best, arg = c, dx
        return arg

    sign = 1 if state == "walk_left" else -1          # left walk: planted foot slides right (+x)
    pr = [prof(f) for f in fr]
    v = np.array([sign * shift(pr[i], pr[(i + 1) % len(pr)]) for i in range(len(pr))], dtype=np.float32)
    bad = v < -3
    good = np.where(~bad)[0]
    for i in np.where(bad)[0]:
        lo = good[good < i]; hi = good[good > i]
        nb = ([v[lo[-1]]] if len(lo) else []) + ([v[hi[0]]] if len(hi) else [])
        v[i] = float(np.mean(nb)) if nb else 0.0
    v = np.clip(v, 0, None)
    v = 0.25 * np.roll(v, 1) + 0.5 * v + 0.25 * np.roll(v, -1)      # circular smoothing
    return [round(float(x), 2) for x in v]


def postprocess(state: str, files: list[str], meta: dict) -> Path:
    d = OUTC / state
    (d / "rgba").mkdir(parents=True, exist_ok=True)   # overwrite in place (OneDrive locks)
    paths = [derive.COMFY / "output" / f for f in sorted(files)][:-1]   # last == first: drop it for a seamless loop
    frames = paths
    keyed = to_asset(paths, state)
    if state.startswith("walk"):
        keyed = stabilize(keyed)                      # walking in place: the window does the travelling
    for i, k in enumerate(keyed):
        Image.fromarray(k, "RGBA").save(d / "rgba" / f"{i:03d}.png")
    # review sheet: every 8th frame on a dark background
    picks = list(range(0, len(frames), 8))
    sheet = Image.new("RGB", (len(picks) * 200, 200), (36, 38, 46))
    for k, i in enumerate(picks):
        im = Image.open(d / "rgba" / f"{i:03d}.png")
        bg = Image.new("RGBA", im.size, (36, 38, 46, 255)); bg.alpha_composite(im)
        sheet.paste(bg.convert("RGB").resize((200, 200)), (k * 200, 0))
    sheet.save(d / "sheet.png")
    return encode(state, d, meta)


# ---------------------------------------------------------------- transitions
TRANS = json.loads((REPO / "scripts" / "trans_prompts.json").read_text(encoding="utf-8"))
TFRAMES = 33                     # 2 s @16 fps (Wan length must be 4n+1)


def _bbox(im):
    return im.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()


def place_common(state: str, s0: float) -> Image.Image:
    """Keyframe on green with a scale shared by both ends of a transition.
    Same conventions as the loops: image centre at x=320, figure feet at y=610."""
    src = defringe(Image.open(FR / state / "open.png").convert("RGBA"))
    k = s0 * KF_SCALE.get(state, 1.0)
    if state.startswith("walk"):      # walk loops are shown at idle height
        k *= (_bbox(Image.open(FR / "idle" / "open.png"))[3] - _bbox(Image.open(FR / "idle" / "open.png"))[1]) / \
             (_bbox(src)[3] - _bbox(src)[1])
    im = src.resize((round(src.width * k * GS), round(src.height * k * GS)), Image.LANCZOS)
    cv = Image.new("RGBA", (GEN, GEN), BG + (255,))
    cv.alpha_composite(im, (round((GEN - im.width) / 2), round((SIDE - 30) * GS) - _bbox(im)[3]))
    return cv.convert("RGB")


# 12-03: half-closed flutters in transitions read as 似眨非眨 (user). A 2 s move needs no blink at all.
TRANS_EYES = (" Her eyes stay open the whole time; she does not blink. Both eyes always move together and look the same way,"
              " pupils centred, never cross-eyed; she never winks, never closes just one eye and never narrows her eyes into a smirk.")


def make_transition(a: str, b: str, seed: int, quality: bool) -> Path:
    ib = _bbox(Image.open(FR / "idle" / "open.png"))
    s0 = FIG_H / (ib[3] - ib[1])
    for st, tag in ((a, "A"), (b, "B")):
        place_common(st, s0).save(derive.COMFY / "input" / "claude" / f"_trans_{tag}.png")
    name = f"{a}__{b}"
    prompt = ("The same cute chibi anime girl with long orange hair moves smoothly and naturally from the first pose "
              "to the last pose: " + TRANS[f"{a}:{b}"] + TRANS_EYES + STATIC)
    files = derive.run(graph("_trans_A", prompt, TFRAMES, seed, f"claude-ojousama/trans/{name}/f", quality, end="_trans_B",
                             closed=mouth_closed(a, b), neg_extra=EYE_NEG))
    return post_transition(a, b, files, {"scale_vs_sprite": round(2 * s0, 5), "seed": seed, "quality": quality,
                                         "mouth_closed": mouth_closed(a, b), "disp_baked": True})


def post_transition(a: str, b: str, files: list, meta: dict) -> Path:
    name = f"{a}__{b}"
    d = OUTC / "trans" / name
    (d / "rgba").mkdir(parents=True, exist_ok=True)
    frames = [bleed(f) for f in to_asset([derive.COMFY / "output" / f for f in sorted(files)], name)]
    # the last frames snap onto the end keyframe: ease them in (same idea as the loop seam, toward the end)
    for i, f in enumerate(frames):
        Image.fromarray(f, "RGBA").save(d / "rgba" / f"{i:03d}.png")
    out = ASSET / "trans"
    out.mkdir(parents=True, exist_ok=True)
    webm = out / f"{name}.webm"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(d / "rgba" / "%03d.png"),
                    "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "24", "-row-mt", "1",
                    "-auto-alt-ref", "0", str(webm)], check=True)
    mp = out / "trans.json"
    allm = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
    allm.get(name, {}).pop("disp", None)              # per-frame size fix of an older take
    allm[name] = {**allm.get(name, {}), "from": a, "to": b, "foot": [SIDE // 2, SIDE - 30],
                  "size": SIDE, "fps": FPS, "frames": len(frames), **meta}
    mp.write_text(json.dumps(allm, indent=1), encoding="utf-8")
    return webm


def ease_end(frames: list, k: int = 6) -> list:
    """Blend the final k frames toward the last frame so the snap onto the end keyframe is gradual."""
    last = frames[-1].astype(np.float32)
    pl = np.concatenate([last[..., :3] * last[..., 3:] / 255, last[..., 3:]], -1)
    out = list(frames)
    n = len(frames)
    for j in range(k):
        i = n - 1 - k + j
        w = ease((j + 1) / (k + 1))
        f = frames[i].astype(np.float32)
        pf = np.concatenate([f[..., :3] * f[..., 3:] / 255, f[..., 3:]], -1)
        m = pf * (1 - w) + pl * w
        a = np.maximum(m[..., 3:], 1e-3)
        out[i] = np.concatenate([m[..., :3] * 255 / a, m[..., 3:]], -1).clip(0, 255).astype(np.uint8)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("states", nargs="*")
    ap.add_argument("--trans", nargs="+", metavar="A:B", help="make transition clips")
    ap.add_argument("--frames", type=int, default=81)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--quality", action="store_true", help="20-step full model (slow, cleaner fast motion)")
    ap.add_argument("--prompt", help="clip_prompts.json key to use instead of the state's own (blink variants: idle#0/#1/#2)")
    ap.add_argument("--reencode", action="store_true", help="rebuild the WebM from saved frames only")
    ap.add_argument("--repost", action="store_true", help="with --reencode: redo keying/stabilising from ComfyUI output")
    a = ap.parse_args()
    if a.trans:
        pairs = list(TRANS) if a.trans == ["all"] else a.trans
        for pr in pairs:
            if pr.startswith("_"):
                continue
            x, y = pr.split(":")
            seed = a.seed if a.seed is not None else random.randint(0, 2**48)
            t = time.time()
            if a.repost:
                fs = sorted(str(f.relative_to(derive.COMFY / "output")) for f in
                            (derive.COMFY / "output" / "claude-ojousama" / "trans" / f"{x}__{y}").glob("f_*.png"))[-TFRAMES:]
                w = post_transition(x, y, fs, {})
            else:
                w = make_transition(x, y, seed, a.quality)
            print(f"{pr} seed={seed} {time.time()-t:.0f}s -> {w.name}", flush=True)
        return
    if a.reencode:
        for st in a.states:
            if a.repost:
                files = sorted(str(f.relative_to(derive.COMFY / "output")) for f in
                               (derive.COMFY / "output" / "claude-ojousama" / "clips" / st).glob("f_*.png"))[-a.frames:]
                w = postprocess(st, files, {})
            else:
                w = encode(st, OUTC / st, {})
            print(f"{st}: re-encoded {w.name} ({w.stat().st_size // 1024} KB)", flush=True)
        return
    for st in a.states:
        img, meta = keyframe_on_green(st)
        seed = a.seed if a.seed is not None else random.randint(0, 2**48)
        t = time.time()
        key = a.prompt or st                     # e.g. idle#1: same keyframe/state, a blink-count variant of the prompt
        files = derive.run(graph(img, PROMPTS[key] + STATIC, a.frames, seed, f"claude-ojousama/clips/{st}/f", a.quality,
                                 closed=mouth_closed(st),
                                 neg_extra=EXTRA_NEG.get(st, "") + (EYE_NEG if st != "sleep" else "")))
        meta.update(seed=seed, quality=a.quality, mouth_closed=mouth_closed(st), prompt=key)
        webm = postprocess(st, files, meta)
        print(f"{st} seed={seed} {time.time()-t:.0f}s -> {webm.name} ({webm.stat().st_size//1024} KB)", flush=True)


if __name__ == "__main__":
    main()
