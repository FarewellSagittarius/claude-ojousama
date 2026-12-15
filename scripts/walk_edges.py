"""Hair-edge repair for the walking clips (called by tone.py for clips with "world": true).

Why (12-13, user: walk hair edges look bad): the walks are generated at 1248x720 on grey and cut out with
BiRefNet. Around the loose back hair the matte keeps backdrop: grey pockets enclosed by hair loops and grey
'strands' beside the face, half transparent, which the colour unmixing turns into grey/white/dark blobs
(visible on any desktop colour). No other material of the design is mid-grey with low chroma next to both
the orange hair and the outside, so those pixels are backdrop: they become transparent.

Per frame:
  1. bad = low chroma (max-min < 45), mid luminance (60..215), within 7 px of orange hair and within 7 px of
     the outside (alpha < 30) or itself semi-transparent (alpha < 250)  -> alpha 0
  2. semi-transparent rim pixels that stay: colour taken from the nearest solid pixel (no grey/dark fringe)
  3. drop specks not connected to the figure
  4. bleed colours under transparent pixels (yuva420p subsamples chroma 2x2)

restore(key, frames, meta) -> frames (N, H, W, 4) uint8
"""
import cv2
import numpy as np
from scipy import ndimage

W = np.array([.2126, .7152, .0722], np.float32)


def _fix(f):
    rgb = f[..., :3].astype(np.float32); a = f[..., 3].copy()
    l = rgb @ W; chroma = rgb.max(2) - rgb.min(2)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    orange = (a > 200) & (r > 150) & (r - b > 60) & (g - b > 20)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    near_orange = cv2.dilate(orange.astype(np.uint8), k) > 0
    near_out = cv2.dilate((a < 30).astype(np.uint8), k) > 0
    # the figure's inside (small matte flaws in the frills filled first) is never touched
    solid0 = cv2.morphologyEx((a >= 250).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    inside = cv2.erode(solid0, np.ones((5, 5), np.uint8)) > 0
    neutral = (chroma < 60) & (r - b < 22)          # grey / greenish backdrop; skin and hair are warm
    bad = (a > 0) & neutral & (l > 50) & (l < 215) & near_orange & (near_out | (a < 200)) & ~inside
    a[bad] = 0
    # pale blotches the colour unmixing made of backdrop (whitish / beige-grey, small): unlike the dress, sleeves
    # and ribbons they are not part of a big light area
    pale = (a > 0) & (l >= 200) & (chroma < 60) & near_orange & near_out & ~inside
    lab, n = ndimage.label(pale)
    if n:
        sizes = ndimage.sum(np.ones_like(a), lab, range(1, n + 1))
        small = np.isin(lab, 1 + np.nonzero(sizes < 150)[0])
        a[small] = 0; bad |= small
    # whitelist along the outer hair edge: what is there must look like one of the design's materials
    # (orange hair, black line/ribbon, skin, a big light area of cloth); the rest is backdrop mixed in
    lightbig = (l >= 200) & (chroma < 60) & (a > 0) & ~bad
    lab, n = ndimage.label(lightbig)
    if n:
        sizes = ndimage.sum(np.ones_like(a), lab, range(1, n + 1))
        lightbig = np.isin(lab, 1 + np.nonzero(sizes >= 150)[0])
    hairlike = (r - b > 55) & (r > 120)
    line = (l < 70)
    skin = (r > 215) & (r - b > 12) & (r - b < 70)
    edge = near_orange & cv2.dilate((a < 30).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool) & ~inside
    junk = edge & (a > 0) & ~(hairlike | line | skin | lightbig)
    a[junk] = 0; bad |= junk
    # hair painted half grey along the edge (backdrop mixed into the strands): give it the nearest hair colour.
    # Skin stays (r > 210), black lines stay (l <= 50), white cloth stays (l >= 215), real hair is r-b > 70.
    muddy = (a > 0) & (l > 50) & (l < 215) & (r < 210) & (r - b < 70) & (chroma < 100) & near_orange & near_out & ~inside & ~bad
    if muddy.any() and orange.any():
        _, (oy, ox) = ndimage.distance_transform_edt(~orange, return_indices=True)
        f = f.copy(); f[muddy, :3] = f[oy[muddy], ox[muddy], :3]
    # loose broken strands along the outer hair edge (dashed 1-3 px bits): open them away, soften the rest
    band = near_out & near_orange & ~inside
    opened = cv2.morphologyEx(a, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    a[band] = np.minimum(a, opened)[band]
    soft = cv2.GaussianBlur(a, (0, 0), 0.7)
    a[band] = np.minimum(a, soft)[band]
    # faint smears hanging off the hair edge: whatever in the band is not attached to the body at half alpha
    lab, n = ndimage.label(a > 128)
    if n > 1:
        sizes = ndimage.sum(np.ones_like(a), lab, range(1, n + 1))
        main = lab == 1 + int(np.argmax(sizes))
        attached = cv2.dilate(main.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        a[band & ~attached] = 0
    # specks: keep the figure's main component (plus anything big touching it)
    lab, n = ndimage.label(a > 30)
    if n > 1:
        sizes = ndimage.sum(np.ones_like(a), lab, range(1, n + 1))
        keep = np.isin(lab, 1 + np.nonzero(sizes >= max(60, sizes.max() * .002))[0])
        a[(a > 0) & ~keep] = 0
    # rim colour from the nearest solid pixel
    solid = a >= 250
    _, (iy, ix) = ndimage.distance_transform_edt(~solid, return_indices=True)
    out = f.copy()
    rim = (a > 0) & ~solid
    out[rim, :3] = f[iy[rim], ix[rim], :3]
    out[..., 3] = a
    # bleed under the transparent area
    hole = a == 0
    out[hole, :3] = out[iy[hole], ix[hole], :3] if solid.any() else 0
    return out


def restore(key, frames, meta):
    return np.stack([_fix(f) for f in frames])


def _cool(f):
    """12-15: crop-matted walks keep clean edges, but Wan paints some back-hair undersides teal / blue-grey
    (no such colour in the design). Pixels that are cool (g or b above r), neither black line (l < 40) nor
    light cloth (l > 190), and within 7 px of orange hair get the nearest orange hair colour at their own
    luminance, so the shading stays. Alpha is untouched; neutral greys (lace, cuffs: r~g~b) are left alone."""
    rgb = f[..., :3].astype(np.float32); a = f[..., 3]
    l = rgb @ W; r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    orange = (a > 200) & (r > 150) & (r - b > 60) & (g - b > 20)
    if not orange.any():
        return f
    near = cv2.dilate(orange.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))) > 0
    cool = (a > 0) & near & ((g > r + 6) | (b > r + 6)) & (l > 40) & (l < 190)
    # the same strands also come out dark neutral grey: only along the outside of the hair, and only above the
    # waist (below it the black skirt panels meet the hair and the outside)
    ys = np.nonzero((a > 128).any(1))[0]
    upper = np.zeros_like(near); upper[:ys.min() + int((ys.max() - ys.min()) * .55)] = True
    near_out = cv2.dilate((a < 30).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))) > 0
    grey = (a > 0) & near & near_out & upper & (rgb.max(2) - rgb.min(2) < 40) & (l > 40) & (l < 150)
    # and near-black mottling in those strands: small neutral dark patches only (the black bow and corset are
    # big connected areas; warm brown line art has r - b > 15)
    dark = (a > 0) & near & near_out & upper & (rgb.max(2) - rgb.min(2) < 40) & (r - b < 15) & (l > 12) & (l <= 40)
    lab, n = ndimage.label(dark | grey)
    if n:
        sizes = ndimage.sum(np.ones(a.shape), lab, range(1, n + 1))
        dark &= np.isin(lab, 1 + np.nonzero(sizes < 150)[0])
    cool |= grey | dark
    if not cool.any():
        return f
    _, (oy, ox) = ndimage.distance_transform_edt(~orange, return_indices=True)
    src = rgb[oy[cool], ox[cool]]
    k = (l[cool] / np.maximum(src @ W, 1))[:, None]
    out = f.copy(); out[cool, :3] = np.clip(src * k, 0, 255).astype(np.uint8)
    return out


def cool_hair(frames):
    return np.stack([_cool(f) for f in frames])
