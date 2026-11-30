#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Step 2 — derive desk-pet state candidates from the Claude-chan reference
sheet with Qwen-Image-2.1 (multi-reference edit) through the ComfyUI API.

Prereqs: ComfyUI running on 127.0.0.1:8188 with the Qwen-Image-2.1 int8 files,
refs copied to ComfyUI/input/claude/ (see docs/SETUP.md).

Usage:
    python scripts/derive.py                 # all states, N seeds each
    python scripts/derive.py idle sleep -n 2 # selected states
Outputs: ComfyUI/output/claude-pet/derive/<state>_*.png  (copied to outputs/derive/)
"""
import argparse
import json
import random
import shutil
import time
import urllib.request
from pathlib import Path

HOST = "http://127.0.0.1:8188"
REPO = Path(__file__).resolve().parents[1]
STATES = json.loads((REPO / "scripts" / "derive_states.json").read_text(encoding="utf-8"))
COMFY = Path(STATES["comfy_root"])
BASE_REFS = STATES["base_refs"]          # image_1 decides output size
COMMON = STATES["common_prompt"]


def build(prompt: str, refs: list[str], seed: int, prefix: str) -> dict:
    s = STATES["sampler"]
    g = {
        "unet": {"class_type": "UNETLoader",
                 "inputs": {"unet_name": s["unet"], "weight_dtype": "default"}},
        "cache": {"class_type": "QwenImage21Cache",
                  "inputs": {"model": ["unet", 0], "device": "auto", "dtype": "default"}},
        "clip": {"class_type": "CLIPLoader",
                 "inputs": {"clip_name": s["clip"], "type": "qwen_image", "device": "default"}},
        "vae": {"class_type": "VAELoader", "inputs": {"vae_name": s["vae"]}},
    }
    enc = {"clip": ["clip", 0], "vae": ["vae", 0], "prompt": prompt,
           "negative_prompt": s.get("negative", ""), "resolution": s["ref_resolution"]}
    for i, r in enumerate(refs, 1):
        g[f"ref{i}"] = {"class_type": "LoadImage", "inputs": {"image": f"claude/{r}.png"}}
        enc[f"images.image_{i}"] = [f"ref{i}", 0]
    g["enc"] = {"class_type": "TextEncodeQwenImage21", "inputs": enc}
    g["ks"] = {"class_type": "KSampler", "inputs": {
        "model": ["cache", 0], "positive": ["enc", 0], "negative": ["enc", 1],
        "latent_image": ["enc", 2], "seed": seed, "steps": s["steps"], "cfg": s["cfg"],
        "sampler_name": s["sampler"], "scheduler": s["scheduler"], "denoise": 1.0}}
    g["dec"] = {"class_type": "VAEDecode", "inputs": {"samples": ["ks", 0], "vae": ["vae", 0]}}
    g["save"] = {"class_type": "SaveImage",
                 "inputs": {"images": ["dec", 0], "filename_prefix": prefix}}
    return g


def run(graph: dict) -> list[str]:
    req = urllib.request.Request(f"{HOST}/prompt", data=json.dumps({"prompt": graph}).encode(),
                                 headers={"Content-Type": "application/json"})
    pid = json.load(urllib.request.urlopen(req))["prompt_id"]
    while True:
        time.sleep(2)
        h = json.load(urllib.request.urlopen(f"{HOST}/history/{pid}"))
        if pid in h:
            st = h[pid].get("status", {})
            if st.get("status_str") == "error":
                raise RuntimeError(json.dumps(st.get("messages"), ensure_ascii=False)[:2000])
            return [f"{im['subfolder']}/{im['filename']}"
                    for o in h[pid]["outputs"].values() for im in o.get("images", [])]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("states", nargs="*")
    ap.add_argument("-n", type=int, default=STATES["seeds_per_state"])
    a = ap.parse_args()
    names = a.states or list(STATES["states"])
    out = REPO / "outputs" / "derive"
    out.mkdir(parents=True, exist_ok=True)
    for name in names:
        st = STATES["states"][name]
        refs = BASE_REFS + st.get("extra_refs", [])
        prompt = f"{COMMON} {st['prompt']}"
        for _ in range(a.n):
            seed = random.randint(0, 2**48)
            t = time.time()
            files = run(build(prompt, refs, seed, f"claude-pet/derive/{name}"))
            for f in files:
                shutil.copy2(COMFY / "output" / f, out / Path(f).name)
            print(f"{name} seed={seed} {time.time()-t:.0f}s -> {', '.join(files)}", flush=True)


if __name__ == "__main__":
    main()
