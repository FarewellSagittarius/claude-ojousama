"""Identity pre-screen (VBench 'I2V subject consistency'): DINOv2 features of every frame vs frame 0 (the keyframe
the clip was generated from) and vs the previous frame, on the figure composited onto neutral grey.
Runs on CPU with the ComfyUI venv (torch + transformers already there; nothing is installed):

  D:\\AI\\ComfyUI\\.venv\\Scripts\\python.exe scripts\\qa\\dino_screen.py <file.webm | assets-rel> ...

Prints per clip: min similarity to frame 0 (transitions: to the nearer end), min consecutive similarity and
where. A sudden dip in consecutive similarity = a frame that doesn't belong (smear, ghost, glitch).
Model: facebook/dinov2-small (Apache-2.0).
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")      # never take the GPU from a running generation
import numpy as np  # noqa: E402
import torch  # noqa: E402
from PIL import Image  # noqa: E402
from transformers import AutoImageProcessor, AutoModel  # noqa: E402

R = Path(__file__).resolve().parents[2]
A = R / "assets" / "clips"
proc = AutoImageProcessor.from_pretrained("facebook/dinov2-small")
model = AutoModel.from_pretrained("facebook/dinov2-small").eval()
torch.set_num_threads(max(2, (os.cpu_count() or 4) // 2))


def feats(src):
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(src), str(d / "%03d.png")], check=True)
    ims = []
    for p in sorted(d.glob("*.png")):
        im = Image.open(p).convert("RGBA")
        bg = Image.new("RGBA", im.size, (128, 128, 128, 255)); bg.alpha_composite(im)
        ims.append(bg.convert("RGB").crop(im.getchannel("A").point(lambda v: 255 if v > 100 else 0).getbbox()))
    out = []
    with torch.no_grad():
        for i in range(0, len(ims), 8):
            x = proc(images=ims[i:i + 8], return_tensors="pt")
            out.append(model(**x).last_hidden_state[:, 0])
    f = torch.cat(out)
    return torch.nn.functional.normalize(f, dim=-1).numpy()


print(f"{'clip':32s} {'to_key':>6s} {'consec':>6s} at   flag")
for a in sys.argv[1:]:
    src = Path(a) if a.endswith(".webm") else A / f"{a}.webm"
    f = feats(src)
    trans = "__" in src.stem
    to0, toN = f @ f[0], f @ f[-1]
    key = np.maximum(to0, toN) if trans else to0
    cons = np.sum(f[1:] * f[:-1], 1)
    dip = np.median(cons) - cons                         # how far below this clip's own typical step
    k = int(np.argmax(dip)) + 1
    flag = "glitch?" if dip.max() > 0.08 else ""
    print(f"{src.stem:32s} {key.min():6.3f} {cons.min():6.3f} f{k:<3d} {flag}", flush=True)
