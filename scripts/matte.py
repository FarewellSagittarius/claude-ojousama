"""BiRefNet matte for raw Wan frames (ComfyUI built-in RemoveBackground) + colour unmixing against the backdrop.

    from matte import matte_frames
    rgba = matte_frames([paths...], bg=(r,g,b))   -> list of HxWx4 uint8

Alpha: BiRefNet mask (soft, good on hair). Colour: C = a*F + (1-a)*B  ->  F = (C - (1-a)*B) / a, so
semi-transparent hair keeps its own colour instead of a backdrop tint. Temporal: alpha is lightly
smoothed with the neighbouring frames' alphas where it is soft (hair), never at solid pixels.
"""
import json, os, shutil, time, urllib.request, uuid
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

COMFY = Path(os.environ.get("COMFY_ROOT", r"D:\AI\ComfyUI"))
API = "http://127.0.0.1:8188"


def _post(path, data):
    req = urllib.request.Request(API + path, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req).read())


def _crop_box(p, bg, margin=48):
    """Square box around the figure (pixels clearly off the flat backdrop), padded. BiRefNet works at a fixed
    1024 px: on the wide walk canvas the small figure's loose hair got only a few pixels and was cut apart
    (12-13). Giving it just the figure roughly doubles the detail it sees."""
    c = np.asarray(Image.open(p).convert("RGB"), dtype=np.int16)
    fg = (np.abs(c - np.array(bg, np.int16)).max(-1) > 30)
    fg = ndimage.binary_opening(fg, iterations=2)
    ys, xs = np.nonzero(fg)
    y0, y1, x0, x1 = ys.min() - margin, ys.max() + margin, xs.min() - margin, xs.max() + margin
    side = max(y1 - y0, x1 - x0); cy, cx = (y0 + y1) // 2, (x0 + x1) // 2
    return cx - side // 2, cy - side // 2, cx - side // 2 + side, cy - side // 2 + side


def _masks(paths, tag, crop=False, bg=(128, 128, 128)):
    inp = COMFY / "input" / "claude" / "mat" / tag
    inp.mkdir(parents=True, exist_ok=True)
    ids, boxes = [], []
    for i, p in enumerate(paths):
        if crop:
            box = _crop_box(p, bg); boxes.append(box)
            Image.open(p).convert("RGB").crop(box).save(inp / f"{i:03d}.png")   # outside the image -> black, refilled below
            im = Image.open(inp / f"{i:03d}.png"); full = Image.open(p).convert("RGB")
            cv = Image.new("RGB", im.size, tuple(bg)); cv.paste(full.crop((max(box[0], 0), max(box[1], 0), min(box[2], full.width), min(box[3], full.height))),
                                                                (max(-box[0], 0), max(-box[1], 0)))
            cv.save(inp / f"{i:03d}.png")
        else:
            shutil.copy2(p, inp / f"{i:03d}.png")
        g = {"m": {"class_type": "LoadBackgroundRemovalModel", "inputs": {"bg_removal_name": "birefnet.safetensors"}},
             "img": {"class_type": "LoadImage", "inputs": {"image": f"claude/mat/{tag}/{i:03d}.png"}},
             "rb": {"class_type": "RemoveBackground", "inputs": {"bg_removal_model": ["m", 0], "image": ["img", 0]}},
             "mi": {"class_type": "MaskToImage", "inputs": {"mask": ["rb", 0]}},
             "s": {"class_type": "SaveImage", "inputs": {"images": ["mi", 0], "filename_prefix": f"claude-ojousama/mat/{tag}/{i:03d}"}}}
        ids.append(_post("/prompt", {"prompt": g, "client_id": str(uuid.uuid4())})["prompt_id"])
    out = []
    for pid in ids:
        while True:
            h = json.loads(urllib.request.urlopen(f"{API}/history/{pid}").read())
            if pid in h and h[pid].get("status", {}).get("status_str") == "error":
                raise RuntimeError("BiRefNet failed: " + json.dumps(h[pid]["status"].get("messages"))[-600:])
            if pid in h and h[pid].get("outputs"):
                im = h[pid]["outputs"]["s"]["images"][0]
                out.append(COMFY / "output" / im["subfolder"] / im["filename"]); break
            time.sleep(0.3)
    ms = [np.asarray(Image.open(p).convert("L"), dtype=np.float32) / 255 for p in out]
    if not crop:
        return ms
    res = []
    for p, m, (x0, y0, x1, y1) in zip(paths, ms, boxes):
        W, H = Image.open(p).size
        if m.shape != (y1 - y0, x1 - x0):
            m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((x1 - x0, y1 - y0), Image.BILINEAR), np.float32) / 255
        full = np.zeros((H, W), np.float32)
        sx0, sy0, sx1, sy1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
        full[sy0:sy1, sx0:sx1] = m[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0]
        res.append(full)
    return res


def matte_frames(paths, bg=(0, 255, 0), tag=None, temporal=True, crop=False):
    tag = tag or uuid.uuid4().hex[:8]
    A = _masks(paths, tag, crop=crop, bg=bg)
    if temporal and len(A) > 2:
        S = []
        for i, a in enumerate(A):
            nb = (A[max(i - 1, 0)] + 2 * a + A[min(i + 1, len(A) - 1)]) / 4
            soft = (a > 0.02) & (a < 0.98)
            S.append(np.where(soft, nb, a))
        A = S
    res = []
    for p, a in zip(paths, A):
        c = np.asarray(Image.open(p).convert("RGB"), dtype=np.float32)
        # the rendered backdrop is never exactly the colour asked for: measure it, locally (blurred
        # backdrop pixels spread inwards), so each edge pixel is unmixed against what is really behind it
        bgm = (a < 0.02).astype(np.float32)
        num = np.stack([ndimage.uniform_filter(c[..., k] * bgm, 41) for k in range(3)], -1)
        den = ndimage.uniform_filter(bgm, 41)[..., None]
        glob = np.median(c[a < 0.02], 0) if (a < 0.02).any() else np.array(bg, np.float32)
        B = np.where(den > 1e-3, num / np.maximum(den, 1e-3), glob)
        # BiRefNet fills small enclosed gaps (between hair strands, under the arm) as foreground. On a
        # flat neutral backdrop those gaps are exactly backdrop-coloured: key them out, tightly, so the
        # warm cream/white shading of her dress is never touched.
        if abs(bg[0] - bg[1]) < 10 and abs(bg[1] - bg[2]) < 10:
            d = np.sqrt(((c - glob) ** 2).sum(-1))
            mx, mn = c.max(-1), c.min(-1)
            sat = (mx - mn) / np.maximum(mx, 1)
            # her palette has no neutral mid-grey: low saturation + lightness near the backdrop = hole
            # (VAE noise moves the backdrop by up to ~25 levels, so a pure distance test missed some gaps)
            grey = (sat < 0.07) & (np.abs(c.mean(-1) - glob.mean()) < 28)
            hole = np.clip((d - 9) / 14, 0, 1)                 # 0 = backdrop colour, 1 = clearly not
            hole = np.where(grey, np.minimum(hole, np.clip((sat - 0.03) / 0.04, 0, 1)), hole)
            hole = ndimage.minimum_filter(hole, 3) * 0.5 + hole * 0.5
            a = a * hole
        aa = np.maximum(a, 1e-3)[..., None]
        f = (c - (1 - a[..., None]) * B) / aa
        # unmixing amplifies noise at very low alpha: fade to the interior colour there
        solid = (a > 0.95).astype(np.float32)
        inum = np.stack([ndimage.uniform_filter(c[..., k] * solid, 9) for k in range(3)], -1)
        iden = ndimage.uniform_filter(solid, 9)[..., None]
        inner = np.where(iden > 1e-3, inum / np.maximum(iden, 1e-3), f)
        w = np.clip((a[..., None] - 0.15) / 0.5, 0, 1)
        f = np.where(a[..., None] < 0.95, w * f + (1 - w) * inner, c)
        f = np.clip(f, 0, 255)
        if bg[1] > bg[0] + 60:                       # green backdrop: kill the residual green cast
            f[..., 1] = np.minimum(f[..., 1], np.maximum(f[..., 0], f[..., 2]) + 8)
        res.append(np.dstack([f.clip(0, 255), (a * 255).round()]).astype(np.uint8))
    return res


def bleed(f: np.ndarray) -> np.ndarray:
    """Fill the RGB under transparent pixels with the nearest figure colour. VP9 yuva420p subsamples
    chroma 2x2, so whatever colour hides there bleeds into the outline (the old dark/green halo)."""
    inside = f[..., 3] > 127
    if not inside.any() or inside.all():
        return f
    idx = ndimage.distance_transform_edt(~inside, return_distances=False, return_indices=True)
    out = f.copy()
    out[..., :3] = np.where(inside[..., None], f[..., :3], f[idx[0], idx[1], :3])
    return out


def color_lock(frames: list) -> list:
    """Wan drifts the whole palette over long runs (12-02: the idle loop went grey, free-run walks went
    dark brown). Frame 0 is the reviewed keyframe: give every frame the same per-channel mean and spread
    inside the figure. Pure global gain/offset per frame, so shading and expressions are untouched."""
    def stats(f):
        m = f[..., 3] > 230
        px = f[..., :3][m].astype(np.float32)
        return px.mean(0), px.std(0) + 1e-3
    m0, s0 = stats(frames[0])
    out = []
    for f in frames:
        m, s = stats(f)
        g = np.clip(s0 / s, 0.8, 1.25)
        rgb = (f[..., :3].astype(np.float32) - m) * g + m0
        o = f.copy()
        o[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
        out.append(o)
    return out
