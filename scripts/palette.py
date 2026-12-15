"""Material-aware grading for transparent pet clips. All measurements are sRGB code values.
Run via tone.py. Always read the original sources, never re-grade a prior export.
"""
from pathlib import Path
import subprocess
import cv2
import numpy as np

W = np.array([.2126, .7152, .0722], np.float32)
SKIN = np.array([251., 232., 222.], np.float32)
cv2.setNumThreads(1)


def decode(src, meta):
    size = meta['size']
    w, h = size if isinstance(size, list) else (size, size)
    cmd = ['ffmpeg', '-nostdin', '-loglevel', 'error', '-threads', '2', '-c:v', 'libvpx-vp9',
           '-i', str(src), '-pix_fmt', 'rgba', '-threads', '1', '-f', 'rawvideo', '-']
    raw = subprocess.check_output(cmd)
    return np.frombuffer(raw, np.uint8).reshape(meta['frames'], h, w, 4)


def encode(dst, frames, fps):
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    frames = iter(frames)
    first = next(frames)
    h, w = first.shape[:2]
    cmd = ['ffmpeg', '-y', '-nostdin', '-loglevel', 'error', '-f', 'rawvideo',
           '-pix_fmt', 'rgba', '-s', f'{w}x{h}', '-r', str(fps), '-i', '-',
           '-c:v', 'libvpx-vp9', '-pix_fmt', 'yuva420p', '-b:v', '0', '-crf', '16',
           '-deadline', 'good', '-cpu-used', '3', '-row-mt', '1', '-threads', '4',
           '-auto-alt-ref', '0', str(dst)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as p:
        p.stdin.write(first.tobytes())
        for f in frames:
            p.stdin.write(f.tobytes())
    if p.returncode:
        raise subprocess.CalledProcessError(p.returncode, cmd)


def measure(f, height):
    # Locate from crown, not the book or moving limbs. Erode out eyelashes and line art.
    a = f[..., 3] > 200
    top = np.nonzero(a.any(1))[0][0]
    cx = int(np.median(np.nonzero(a[top+int(.05*height):top+int(.18*height)])[1]))
    x = max(0, cx-int(.18*height))
    y = top+int(.15*height)
    roi = f[y:top+int(.355*height), x:cx+int(.18*height)]
    r, g, b, alpha = roi.astype(np.int16).transpose(2, 0, 1)
    ok = ((alpha > 235) & (r > 193) & (g > 137) & (b > 122) & (r >= g-2) &
          (g >= b-10) & (g-b < 34) & (r-g < 112) & (r-b < 120))
    ok = cv2.morphologyEx(ok.astype('uint8'), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, st, ct = cv2.connectedComponentsWithStats(ok)
    skin = np.full(3, np.nan)
    if n > 1:
        score = st[1:, 4]*np.exp(-3*(ct[1:, 0]/ok.shape[1]-.5)**2-4*(ct[1:, 1]/ok.shape[0]-.61)**2)
        core = cv2.erode((lab == 1+np.argmax(score)).astype('uint8'), np.ones((5, 5), np.uint8))
        px = roi[core > 0, :3]
        if len(px) > height**2*.003:
            l = px @ W
            lo, hi = np.percentile(l, [50, 90])
            skin = np.median(px[(l >= lo) & (l <= hi)], 0)
    sample = f[::2, ::2]
    rgb = sample[sample[..., 3] > 230, :3].astype(np.float32)
    r, g, b = rgb.T
    hair = rgb[(r > 150) & (r > g) & (g-b > 25) & (b < .45*r)]
    dark = rgb[(r < 87) & (g < 65) & (b < 65)]
    white = rgb[(r > 200) & (g > 188) & (r-b < 21) & (r-b > -8)]
    def mid(px):        # nan = too few pixels of that material in this frame (grade() decides what to use)
        return np.median(px, 0) @ W if len(px) > 100 else np.nan
    return (cx, top), np.r_[skin, mid(hair), mid(dark), mid(white)]


TARGETS = (134, 38, 237)     # hair, dark, white


def fill_materials(v):
    """12-15 (user: reading flickers): a material with too few pixels used to fall back to its target, i.e. no
    correction, frame by frame. think's sleeves sit right at the 100-px limit, so 5 frames out of 80 got a real
    reading (white 246 -> -9 on every light pixel) between frames with none: one-frame dips. Now a material
    found in at most half the frames is left uncorrected throughout; otherwise the gaps are interpolated."""
    rel = np.arange(len(v), dtype=np.float32)
    for i, target in zip((3, 4, 5), TARGETS):
        ok = np.isfinite(v[:, i])
        v[:, i] = np.interp(rel, rel[ok], v[ok, i]) if ok.mean() > .5 else target
    return v


def runmed(x, n, wrap):
    h = n // 2
    e = np.pad(x, h, mode='wrap' if wrap else 'edge')
    return np.array([np.median(e[i:i + n]) for i in range(len(x))], np.float32)


def grade(frames, meta, name):
    height = round(460*meta['scale_vs_sprite'])
    centers, samples = zip(*(measure(f, height) for f in frames))
    v = np.array(samples, np.float32)
    white_found = np.isfinite(v[:, 5]).mean() > .5
    v = fill_materials(v)
    # Do not chase a blush or a book obscuring the lower face.
    rel = np.linspace(0, 1, len(v))
    for i in range(3):
        valid = np.isfinite(v[:, i])
        v[:, i] = np.interp(rel, rel[valid], v[valid, i]) if valid.any() else SKIN[i]
    loop = '__' not in name and not name.startswith('act_')
    ext = np.pad(v, ((1, 1), (0, 0)), mode='wrap' if loop else 'edge')
    smooth = .16*ext[:-2] + .68*v + .16*ext[2:]
    # Suppress measurement noise without lag when the keyframe flashes.
    v = np.where(np.abs(smooth-v) > 1.2, v, smooth)
    # 12-15 (user: reading flickers). The white reading is the median of a few hundred sleeve pixels and jumps by
    # up to 9 between frames when the source does not change at all (idle f7->f8: 240.5 -> 231.9), and the
    # grade turned each jump into a flash of every light pixel. The mean of all light pixels (lw) follows the
    # source smoothly, so: slow level = running median of the reading, fast changes = lw's own.
    lw = []
    for f in frames:
        px = f[::2, ::2][f[::2, ::2, 3] > 230, :3].astype(np.float32) @ W
        lw.append(px[px > 200].mean() if (px > 200).sum() > 50 else np.nan)
    lw = np.array(lw, np.float32)
    if np.isfinite(lw).all():
        if white_found:
            v[:, 5] = runmed(v[:, 5], 9, loop) + np.clip(lw - runmed(lw, 9, loop), -8, 8)
        elif loop:
            # no reading at all (think): hold the light areas at the loop's median level instead of keeping the
            # source's drift (think: +4 over the loop, back in two frames at the wrap = a pulse every cycle)
            v[:, 5] = v[:, 5] + np.clip(lw - np.median(lw), -8, 8)
    corrections = np.clip(SKIN-v[:, :3], -22, 26)
    if 'shy' in name:
        # Keep the actual blush intact. Fade only the correction near the neutral endpoint.
        t = 1-rel if name.startswith('shy__') else rel
        neutral = corrections[-1] if name.startswith('shy__') else corrections[0]
        corrections = neutral[None, :]*np.clip(1-t[:, None]*3, 0, 1) if not loop else np.zeros_like(corrections)
    if name == 'act_oops':
        corrections = corrections[0]+rel[:, None]*(corrections[-1]-corrections[0])
    for f, (cx, top), (hair, dark, white), delta in zip(frames, centers, v[:, 3:], corrections):
        out = f.copy()
        x, y, w, h = cv2.boundingRect(f[..., 3])
        crop = out[y:y+h, x:x+w, :3]
        rgb = crop.astype(np.float32)
        r, g, b = rgb.transpose(2, 0, 1)
        l = rgb @ W
        # Separate orange midtones, dark ribbons, white sleeves and face highlights.
        orange = np.clip((r-b-42)/55, 0, 1)*np.clip((l-42)/55, 0, 1)
        shadow = np.clip((90-l)/42, 0, 1)*np.clip(l/28, 0, 1)
        light = np.clip((l-165)/47, 0, 1)*(1-orange)
        adj = (orange*np.clip(134-hair, -20, 20) + shadow*np.clip(38-dark, -20, 12)
               + light*np.clip(237-white, -14, 14))
        yy, xx = np.ogrid[y:y+h, x:x+w]
        face = np.clip((.225-np.abs((xx-cx)/height))/.05, 0, 1)*np.clip(
            (.15-np.abs((yy-top)/height-.253))/.048, 0, 1)
        blend = (face*light).astype(np.float32)[..., None]
        rgb += adj[..., None]*(1-blend) + blend*delta
        crop[:] = np.rint(np.clip(rgb, 0, 255)).astype(np.uint8)
        yield out



def _hair_mean(f):
    s = f[::2, ::2]
    px = s[s[..., 3] > 230, :3].astype(np.float32)
    r, g, b = px.T
    m = (r > g) & (g > b) & (r > 150) & (g - b > 25) & ((r - b) / np.maximum(r, 1) > .55)
    return (px[m] @ W).mean() if m.sum() > 200 else np.nan


def hair_lock(frames, max_shift=5):
    """12-15 (user: ponder's brightness is off). grade() matches each frame's hair *median*; the mean over all
    hair pixels (what the eye takes in, and what the probe's HY measures) can still drift as the shading area
    grows: ponder sank from 130.7 to 127.8 within two seconds on screen and jumped back on leaving. For a loop,
    shift the orange pixels so every frame's hair mean equals frame 0's (the keyframe the transitions share)."""
    frames = list(frames)
    hm = np.array([_hair_mean(f) for f in frames], np.float32)
    if not np.isfinite(hm).all():
        yield from frames
        return
    d = np.clip(hm[0] - hm, -max_shift, max_shift)
    e = np.pad(d, 1, mode='wrap')
    d = .25 * e[:-2] + .5 * d + .25 * e[2:]
    for f, dd in zip(frames, d):
        if abs(dd) < .05:
            yield f
            continue
        out = f.copy()
        rgb = out[..., :3].astype(np.float32)
        r, g, b = rgb.transpose(2, 0, 1)
        l = rgb @ W
        orange = np.clip((r - b - 42) / 55, 0, 1) * np.clip((l - 42) / 55, 0, 1) * (out[..., 3] > 0)
        out[..., :3] = np.rint(np.clip(rgb + (orange * dd)[..., None], 0, 255)).astype(np.uint8)
        yield out