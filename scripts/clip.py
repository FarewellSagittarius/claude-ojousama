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

REPO = derive.REPO
FR = REPO / "outputs" / "frames"
OUTC = REPO / "outputs" / "clips"
ASSET = REPO / "assets" / "clips"
SIDE = 640                      # video canvas (multiple of 16)
FIG_H = 560                     # figure height in the 640 px video
GREEN = (0, 255, 0)
FPS = 16
NEG = ("色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，JPEG压缩残留，"
       "丑陋的，残缺的，多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，"
       "杂乱的背景，背景变化，镜头移动，镜头缩放，人物走出画面，换衣服，换发型")
STATIC = " The camera is completely static, the framing never changes, the background stays plain solid green."
PROMPTS = json.loads((REPO / "scripts" / "clip_prompts.json").read_text(encoding="utf-8"))


def keyframe_on_green(state: str) -> tuple[str, dict]:
    """Place the reviewed keyframe on a green square; remember the transform for the app."""
    src = Image.open(FR / state / "open.png").convert("RGBA")
    bb = src.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()
    s = FIG_H / (bb[3] - bb[1])                 # figure fills most of the frame -> more face detail
    im = src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS)
    a = np.asarray(im.getchannel("A"))
    rows = np.where(a.max(1) > 128)[0]
    foot = rows.max()
    cv = Image.new("RGBA", (SIDE, SIDE), GREEN + (255,))
    ox = (SIDE - im.width) // 2
    oy = SIDE - 30 - foot                       # feet 30 px above the bottom edge
    cv.alpha_composite(im, (ox, oy))
    name = f"_clip_{state}"
    cv.convert("RGB").save(derive.COMFY / "input" / "claude" / f"{name}.png")
    # sprite (512 canvas, feet at y=500) -> clip pixel mapping, for the renderer
    return name, {"scale_vs_sprite": round(s * 2, 5), "foot": [SIDE // 2, int(oy + foot)]}


def graph(img: str, prompt: str, frames: int, seed: int, prefix: str) -> dict:
    g = {
        "clip": {"class_type": "CLIPLoader", "inputs": {"clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "type": "wan", "device": "default"}},
        "vae": {"class_type": "VAELoader", "inputs": {"vae_name": "wan_2.1_vae.safetensors"}},
        "pos": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["clip", 0], "text": prompt}},
        "neg": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["clip", 0], "text": NEG}},
        "img": {"class_type": "LoadImage", "inputs": {"image": f"claude/{img}.png"}},
        "flf": {"class_type": "WanFirstLastFrameToVideo", "inputs": {
            "positive": ["pos", 0], "negative": ["neg", 0], "vae": ["vae", 0], "width": SIDE, "height": SIDE,
            "length": frames, "batch_size": 1, "start_image": ["img", 0], "end_image": ["img", 0]}},
    }
    for tag, unet, lora in (("hi", "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors", "wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors"),
                            ("lo", "wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors", "wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors")):
        g[f"u{tag}"] = {"class_type": "UNETLoader", "inputs": {"unet_name": unet, "weight_dtype": "default"}}
        g[f"l{tag}"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": [f"u{tag}", 0], "lora_name": lora, "strength_model": 1.0}}
        g[f"m{tag}"] = {"class_type": "ModelSamplingSD3", "inputs": {"model": [f"l{tag}", 0], "shift": 5.0}}
    common = {"positive": ["flf", 0], "negative": ["flf", 1], "steps": 4, "cfg": 1.0,
              "sampler_name": "euler", "scheduler": "simple"}
    g["k1"] = {"class_type": "KSamplerAdvanced", "inputs": {**common, "model": ["mhi", 0], "latent_image": ["flf", 2],
               "add_noise": "enable", "noise_seed": seed, "start_at_step": 0, "end_at_step": 2,
               "return_with_leftover_noise": "enable"}}
    g["k2"] = {"class_type": "KSamplerAdvanced", "inputs": {**common, "model": ["mlo", 0], "latent_image": ["k1", 0],
               "add_noise": "disable", "noise_seed": 0, "start_at_step": 2, "end_at_step": 10000,
               "return_with_leftover_noise": "disable"}}
    g["dec"] = {"class_type": "VAEDecode", "inputs": {"samples": ["k2", 0], "vae": ["vae", 0]}}
    g["save"] = {"class_type": "SaveImage", "inputs": {"images": ["dec", 0], "filename_prefix": prefix}}
    return g


def key_green(rgb: np.ndarray) -> np.ndarray:
    """Chroma key + despill. The design has no green, so clamping G to max(R,B) is safe everywhere."""
    f = rgb.astype(np.float32)
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    green = g - np.maximum(r, b)                      # 0 for the character, ~255 for the backdrop
    alpha = 1 - np.clip((green - 40) / (150 - 40), 0, 1)
    g2 = np.minimum(g, np.maximum(r, b))              # despill
    out = np.stack([r, g2, b, alpha * 255], -1)
    return out.clip(0, 255).astype(np.uint8)


def stabilize(frames: list) -> list:
    """Remove horizontal drift: keep the upper-body centre where it is in frame 0 (vertical bob stays)."""
    def cx(f):
        a = f[..., 3] > 128
        rows = np.where(a.any(1))[0]
        top = a[rows.min(): rows.min() + int((rows.max() - rows.min()) * 0.4)]
        cols = np.where(top.any(0))[0]
        return (cols.min() + cols.max()) / 2
    c0 = cx(frames[0])
    out = []
    for f in frames:
        dx = int(round(c0 - cx(f)))
        out.append(np.roll(f, dx, axis=1) if dx else f)
    return out


def postprocess(state: str, files: list[str], meta: dict) -> Path:
    d = OUTC / state
    if d.exists():
        shutil.rmtree(d)
    (d / "rgba").mkdir(parents=True)
    frames = [Image.open(derive.COMFY / "output" / f).convert("RGB") for f in sorted(files)]
    frames = frames[:-1]                              # last == first: drop it for a seamless loop
    keyed = [key_green(np.asarray(fr)) for fr in frames]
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
    ASSET.mkdir(parents=True, exist_ok=True)
    webm = ASSET / f"{state}.webm"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(d / "rgba" / "%03d.png"),
                    "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "28", "-row-mt", "1",
                    "-auto-alt-ref", "0", str(webm)], check=True)
    meta.update({"fps": FPS, "frames": len(frames), "size": SIDE})
    mp = ASSET / "clips.json"
    allm = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
    allm[state] = meta
    mp.write_text(json.dumps(allm, indent=1), encoding="utf-8")
    return webm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("states", nargs="+")
    ap.add_argument("--frames", type=int, default=81)
    ap.add_argument("--seed", type=int)
    a = ap.parse_args()
    for st in a.states:
        img, meta = keyframe_on_green(st)
        seed = a.seed if a.seed is not None else random.randint(0, 2**48)
        t = time.time()
        files = derive.run(graph(img, PROMPTS[st] + STATIC, a.frames, seed, f"claude-pet/clips/{st}/f"))
        meta["seed"] = seed
        webm = postprocess(st, files, meta)
        print(f"{st} seed={seed} {time.time()-t:.0f}s -> {webm.name} ({webm.stat().st_size//1024} KB)", flush=True)


if __name__ == "__main__":
    main()
