"""idle->X transitions as the app now draws them (size ramp, feet fixed), on a dark backdrop, 6 frames each."""
import json, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw
R = Path(__file__).resolve().parents[2]
TM = json.loads((R / "assets/clips/trans/trans.json").read_text(encoding="utf-8"))
DISP = {"talk": 0.93, "happy": 0.923, "shy": 0.96, "pout": 0.967, "sad": 0.874, "sleep": 0.886}
keys = ["idle__talk", "idle__happy", "idle__sad", "idle__sleep", "talk__idle", "sad__idle"]
W, H, picks = 210, 300, [0, 6, 12, 18, 24, 32]
s = Image.new("RGB", (W * len(picks), H * len(keys)), (30, 32, 40)); dr = ImageDraw.Draw(s)
for r, key in enumerate(keys):
    m = TM[key]; d0, d1 = DISP.get(m["from"], 1), DISP.get(m["to"], 1)
    d = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-c:v", "libvpx-vp9", "-i", str(R / "assets/clips/trans" / f"{key}.webm"), str(d / "%03d.png")], check=True)
    fr = sorted(d.glob("*.png"))
    for c, i in enumerate(picks):
        t = i / (len(fr) - 1); e = t * t * (3 - 2 * t)
        k = 0.42 * 1.21607 / m["scale_vs_sprite"] * (m["disp"][i] if "disp" in m else d0 + (d1 - d0) * e)
        im = Image.open(fr[i]).convert("RGBA").resize((round(640 * k), round(640 * k)))
        s.paste(im, (round(c * W + W / 2 - 320 * k), round((r + 1) * H - 8 - 610 * k)), im)
        dr.line([(c * W, r * H + 40), (c * W + W, r * H + 40)], fill=(80, 80, 90))
    dr.text((4, r * H + 4), key, fill=(255, 255, 255))
s.save(R / "outputs/debug/disp_check.png"); print("ok")
