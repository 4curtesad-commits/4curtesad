#!/usr/bin/env python3
"""Demo: shots K01 + K04 of "Матвей строит", drawn procedurally with Pillow.

Usage: python3 render.py <out_dir> [--preview]
Writes frames_k01/, frames_k04/, frames_end/ as PNG sequences.
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1920, 1080
FPS = 24
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"

# palette
BRICK = (150, 62, 48)
BRICK_D = (112, 44, 36)
MORTAR = (96, 52, 46)
TEAL = (31, 92, 98)
TEAL_D = (20, 64, 70)
TEAL_L = (52, 124, 128)
ORANGE = (244, 136, 36)
ORANGE_D = (196, 100, 22)
REFL = (225, 230, 228)
SKIN = (236, 186, 150)
SKIN_D = (205, 148, 116)
SKIN_L = (250, 212, 180)
HAIR = (150, 112, 62)
HAIR_D = (112, 82, 44)
TROUSER = (64, 66, 72)
TROUSER_D = (46, 48, 54)
BOOT = (112, 70, 38)
BOOT_D = (80, 48, 24)
EYE = (112, 146, 168)

rng = random.Random(7)


# ---------------------------------------------------------------- helpers
def lerp(a, b, t):
    return a + (b - a) * t


def lerp_c(c1, c2, t):
    return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def vgradient(w, h, stops):
    """stops: list of (pos 0..1, rgb)."""
    ys = np.linspace(0, 1, h)
    out = np.zeros((h, 3))
    for i in range(3):
        out[:, i] = np.interp(ys, [s[0] for s in stops], [s[1][i] for s in stops])
    arr = np.repeat(out[:, None, :], w, axis=1).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def radial_glow(w, h, cx, cy, r, color, strength=1.0):
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
    a = np.clip(1 - d, 0, 1) ** 2 * 255 * strength
    img = Image.new("RGBA", (w, h), color + (0,))
    img.putalpha(Image.fromarray(a.astype(np.uint8)))
    return img


def noise_texture(w, h, scale, seed, octaves=4):
    r = np.random.default_rng(seed)
    acc = np.zeros((h, w))
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        sw, sh = max(2, int(w / scale * 2 ** o)), max(2, int(h / scale * 2 ** o))
        n = r.random((sh, sw))
        layer = np.array(Image.fromarray((n * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)) / 255.0
        acc += layer * amp
        tot += amp
        amp *= 0.5
    return acc / tot


def limb(d, pts, width, color, outline=None):
    if outline:
        d.line(pts, fill=outline, width=width + 6, joint="curve")
        for p in (pts[0], pts[-1]):
            d.ellipse([p[0] - (width + 6) / 2, p[1] - (width + 6) / 2, p[0] + (width + 6) / 2, p[1] + (width + 6) / 2], fill=outline)
    d.line(pts, fill=color, width=width, joint="curve")
    for p in pts:
        d.ellipse([p[0] - width / 2, p[1] - width / 2, p[0] + width / 2, p[1] + width / 2], fill=color)


def rot(p, ang, origin=(0, 0)):
    a = math.radians(ang)
    x, y = p[0] - origin[0], p[1] - origin[1]
    return (origin[0] + x * math.cos(a) - y * math.sin(a), origin[1] + x * math.sin(a) + y * math.cos(a))


def star(d, cx, cy, r, color):
    pts = []
    for i in range(8):
        rr = r if i % 2 == 0 else r * 0.28
        a = math.pi / 4 * i - math.pi / 2
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=color)


# ---------------------------------------------------------------- brick facade
def brick_facade(w, h, seed=1, windows=True, broken=(), dusk=0.0, crenel=True, light=(255, 200, 160)):
    """A 19th-century red brick factory facade, flat (front view)."""
    r = random.Random(seed)
    img = Image.new("RGB", (w, h), MORTAR)
    d = ImageDraw.Draw(img)
    bh, bw = 14, 40
    for row in range(h // bh + 1):
        off = (bw // 2) * (row % 2)
        for col in range(-1, w // bw + 2):
            x0 = col * bw - off
            y0 = row * bh
            t = r.uniform(-0.12, 0.12)
            c = tuple(int(max(0, min(255, ch * (1 + t)))) for ch in BRICK)
            d.rectangle([x0 + 1, y0 + 1, x0 + bw - 2, y0 + bh - 2], fill=c)
    # pilasters and cornice bands
    band = lerp_c(BRICK_D, (90, 34, 28), 0.3)
    for y in (int(h * 0.47), int(h * 0.5)):
        d.rectangle([0, y, w, y + 10], fill=band)
    if windows:
        cols = w // 110
        for row, (top, wh) in enumerate([(0.12, 0.28), (0.57, 0.3)]):
            for i in range(cols):
                cx = 55 + i * 110
                ww = 50
                y0 = int(h * top)
                y1 = y0 + int(h * wh)
                # arch brick surround
                d.ellipse([cx - ww / 2 - 8, y0 - 8, cx + ww / 2 + 8, y0 + ww + 8], fill=BRICK_D)
                d.rectangle([cx - ww / 2 - 8, y0 + ww / 2, cx + ww / 2 + 8, y1 + 6], fill=BRICK_D)
                is_broken = (row, i) in broken
                glass = (34, 38, 50) if is_broken else lerp_c((58, 70, 92), light, 0.18 + 0.4 * dusk)
                d.ellipse([cx - ww / 2, y0, cx + ww / 2, y0 + ww], fill=glass)
                d.rectangle([cx - ww / 2, y0 + ww / 2, cx + ww / 2, y1], fill=glass)
                # mullions
                frame = (58, 40, 34)
                d.line([cx, y0 + ww / 2, cx, y1], fill=frame, width=3)
                for k in range(1, 4):
                    yy = y0 + ww / 2 + (y1 - y0 - ww / 2) * k / 4
                    d.line([cx - ww / 2, yy, cx + ww / 2, yy], fill=frame, width=3)
                if is_broken:
                    d.polygon([(cx - 20, y0 + 50), (cx + 6, y0 + 70), (cx - 8, y0 + 96)], fill=(70, 80, 96))
                else:
                    # sky reflection streak
                    d.chord([cx - ww / 2 + 3, y0 + 3, cx + ww / 2 - 3, y0 + ww - 3], 180, 360, fill=lerp_c(glass, (255, 196, 180), 0.45))
                d.rectangle([cx - ww / 2 - 8, y1, cx + ww / 2 + 8, y1 + 8], fill=(120, 110, 104))
    if crenel:
        d.rectangle([0, 0, w, 26], fill=BRICK_D)
    return img


def crenellation(w, color, merlon=34, gap=26, hgt=30):
    img = Image.new("RGBA", (w, hgt), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = 0
    while x < w:
        d.rectangle([x, 0, x + merlon, hgt], fill=color)
        x += merlon + gap
    return img


# ---------------------------------------------------------------- K01 layers
def build_k01_layers(scroll_w):
    layers = {}
    # sky
    sky = vgradient(W, H, [(0, (120, 132, 176)), (0.28, (214, 160, 176)), (0.5, (250, 190, 160)), (0.62, (255, 214, 176)), (1, (255, 226, 196))])
    sky = sky.convert("RGBA")
    sky.alpha_composite(radial_glow(W, H, int(W * 0.72), int(H * 0.5), 520, (255, 236, 200), 0.9))
    sd = ImageDraw.Draw(sky)
    sd.ellipse([W * 0.72 - 46, H * 0.5 - 46, W * 0.72 + 46, H * 0.5 + 46], fill=(255, 244, 220))
    # wispy clouds
    cl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd = ImageDraw.Draw(cl)
    for _ in range(14):
        x, y = rng.uniform(0, W), rng.uniform(H * 0.08, H * 0.36)
        ww, hh = rng.uniform(200, 520), rng.uniform(14, 34)
        cd.ellipse([x, y, x + ww, y + hh], fill=(255, 210, 206, 90))
    sky.alpha_composite(cl.filter(ImageFilter.GaussianBlur(10)))
    layers["sky"] = sky

    # far factory across the canal (parallax 0.25)
    fw = int(W + scroll_w * 0.3) + 200
    fh = 330
    fac = brick_facade(fw, fh, seed=3, broken={(0, 3), (1, 7), (0, 11), (1, 14)}, light=(255, 210, 170))
    far = Image.new("RGBA", (fw, H), (0, 0, 0, 0))
    base_y = int(H * 0.585)
    far.paste(fac, (0, base_y - fh))
    far.alpha_composite(crenellation(fw, BRICK_D), (0, base_y - fh - 28))
    fd = ImageDraw.Draw(far)
    # chimney
    fd.rectangle([fw * 0.62, base_y - fh - 220, fw * 0.62 + 46, base_y - fh], fill=BRICK_D)
    fd.rectangle([fw * 0.62 - 6, base_y - fh - 226, fw * 0.62 + 52, base_y - fh - 208], fill=(96, 38, 30))
    # tower crane (yellow) in the yard, in front of the factory
    cx = int(fw * 0.4)
    cy0 = base_y - fh - 190
    yel, yel_d = (240, 196, 40), (196, 150, 20)
    fd.rectangle([cx - 14, cy0, cx + 14, base_y], fill=yel_d)
    for y in range(cy0, base_y, 26):
        fd.line([cx - 14, y, cx + 14, y + 26], fill=yel, width=3)
        fd.line([cx + 14, y, cx - 14, y + 26], fill=yel, width=3)
    fd.rectangle([cx - 160, cy0 - 18, cx + 420, cy0], fill=yel_d)
    for x in range(cx - 160, cx + 420, 24):
        fd.line([x, cy0 - 18, x + 24, cy0], fill=yel, width=3)
    fd.rectangle([cx - 150, cy0 + 2, cx - 90, cy0 + 40], fill=(120, 120, 120))  # counterweight
    fd.rectangle([cx - 20, cy0 - 40, cx + 24, cy0 - 18], fill=yel)  # cab
    fd.line([cx + 300, cy0, cx + 300, cy0 + 150], fill=(60, 60, 60), width=2)
    fd.rectangle([cx + 284, cy0 + 150, cx + 316, cy0 + 166], fill=(70, 70, 70))
    # green corrugated construction fence along the far bank
    for x in range(0, fw, 6):
        g = (46, 110, 64) if (x // 6) % 2 else (58, 128, 76)
        fd.rectangle([x, base_y - 54, x + 6, base_y], fill=g)
    layers["far"] = far
    layers["far_base"] = base_y

    # water + reflection (parallax 0.3, same as far)
    water = Image.new("RGBA", (fw, H), (0, 0, 0, 0))
    wtop = base_y
    wbot = int(H * 0.73)
    grad = vgradient(fw, wbot - wtop, [(0, (190, 150, 150)), (1, (120, 112, 130))])
    water.paste(grad, (0, wtop))
    refl = far.crop((0, base_y - 420, fw, base_y)).transpose(Image.FLIP_TOP_BOTTOM)
    refl = refl.resize((fw, int(420 * 0.55)))
    rarr = np.array(refl).astype(np.float32)
    rarr[..., 3] *= 0.45
    refl = Image.fromarray(rarr.astype(np.uint8), "RGBA")
    water.alpha_composite(refl, (0, wtop))
    layers["water"] = water
    layers["water_rect"] = (wtop, wbot)

    # near embankment: granite parapet + lamp posts (parallax 1.0)
    nw = int(W + scroll_w) + 400
    near = Image.new("RGBA", (nw, H), (0, 0, 0, 0))
    nd = ImageDraw.Draw(near)
    pt = int(H * 0.70)
    # walkway
    walk = vgradient(nw, H - int(H * 0.79), [(0, (170, 150, 150)), (1, (110, 96, 100))])
    near.paste(walk, (0, int(H * 0.79)))
    for x in range(0, nw, 160):
        nd.line([x, int(H * 0.79), x - 120, H], fill=(140, 122, 124), width=2)
    # granite parapet blocks
    for x in range(0, nw, 230):
        g = rng.randint(-10, 10)
        c = (150 + g, 128 + g, 130 + g)
        nd.rectangle([x, pt, x + 228, int(H * 0.79)], fill=c)
        nd.rectangle([x, pt, x + 228, pt + 12], fill=(178 + g, 156 + g, 156 + g))
        for _ in range(30):
            px, py = rng.uniform(x, x + 228), rng.uniform(pt + 14, H * 0.79)
            nd.point((px, py), fill=(120, 100, 104))
    # lamp posts
    for x in range(260, nw, 900):
        nd.rectangle([x - 7, pt - 360, x + 7, pt], fill=(34, 34, 40))
        nd.rectangle([x - 16, pt - 20, x + 16, pt], fill=(34, 34, 40))
        nd.line([x, pt - 360, x + 46, pt - 380], fill=(34, 34, 40), width=8)
        nd.polygon([(x + 30, pt - 384), (x + 66, pt - 384), (x + 60, pt - 350), (x + 36, pt - 350)], fill=(46, 46, 52))
        nd.ellipse([x + 38, pt - 362, x + 58, pt - 346], fill=(255, 230, 170))
    layers["near"] = near
    layers["ground_y"] = int(H * 0.93)

    # mist texture
    n = noise_texture(W * 2, 360, 300, 11)
    a = np.clip((n - 0.38) * 2.4, 0, 1) * 150
    mist = np.zeros((360, W * 2, 4), np.uint8)
    mist[..., :3] = (255, 236, 226)
    mist[..., 3] = (a * np.sin(np.linspace(0, math.pi, 360))[:, None]).astype(np.uint8)
    layers["mist"] = Image.fromarray(mist, "RGBA")
    return layers


def draw_matvey_side(t, scale=1.0, walking=True):
    """Matvey in side view facing right, walking. Returns RGBA image + foot anchor (x, y)."""
    S = 2  # supersample
    U = 2.2 * scale * S  # units -> px
    cw, ch = int(260 * U / S * S), int(300 * U / S * S)
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    p = t * 2 * math.pi * 1.05 if walking else 0
    bob = -abs(math.cos(p)) * 3 * U if walking else 0
    hip = (cw * 0.5, ch - 112 * U + bob)
    OUT = (28, 30, 34)

    def leg(phase, near):
        a = 26 * math.sin(phase)
        knee_bend = 34 * max(0.0, math.sin(phase + 1.3))
        thigh = 45 * U
        shin = 46 * U
        knee = (hip[0] + thigh * math.sin(math.radians(a)), hip[1] + thigh * math.cos(math.radians(a)))
        sa = a - knee_bend
        foot = (knee[0] + shin * math.sin(math.radians(sa)), knee[1] + shin * math.cos(math.radians(sa)))
        col = TROUSER if near else TROUSER_D
        limb(d, [hip, knee, foot], int(22 * U), col, OUT)
        # boot
        bc = BOOT if near else BOOT_D
        toe = (foot[0] + 22 * U, foot[1] + 4 * U)
        d.polygon([(foot[0] - 11 * U, foot[1] - 8 * U), (foot[0] + 8 * U, foot[1] - 8 * U), (toe[0], toe[1] - 4 * U),
                   (toe[0], toe[1] + 6 * U), (foot[0] - 12 * U, foot[1] + 6 * U)], fill=bc, outline=OUT, width=int(2 * U))
        d.rectangle([foot[0] - 12 * U, foot[1] + 4 * U, toe[0], foot[1] + 8 * U], fill=(40, 30, 22))

    shoulder = (hip[0] + 4 * U, hip[1] - 80 * U)

    def arm(phase, near):
        a = -28 * math.sin(phase)
        up = 36 * U
        lo = 34 * U
        elbow = (shoulder[0] + up * math.sin(math.radians(a)), shoulder[1] + up * math.cos(math.radians(a)))
        la = a + 18 + 16 * max(0, -math.sin(phase))
        hand = (elbow[0] + lo * math.sin(math.radians(la)), elbow[1] + lo * math.cos(math.radians(la)))
        col = TEAL if near else TEAL_D
        limb(d, [shoulder, elbow, hand], int(19 * U), col, OUT)
        if near:
            # reflective stripe on sleeve
            mx = ((elbow[0] + hand[0]) / 2, (elbow[1] + hand[1]) / 2)
            d.line([(mx[0] - 9 * U, mx[1] - 2 * U), (mx[0] + 9 * U, mx[1] + 2 * U)], fill=ORANGE, width=int(5 * U))
        d.ellipse([hand[0] - 8 * U, hand[1] - 8 * U, hand[0] + 8 * U, hand[1] + 8 * U], fill=SKIN if near else SKIN_D, outline=OUT, width=int(2 * U))

    leg(p + math.pi, False)
    arm(p, False)
    # backpack
    bp = [(shoulder[0] - 46 * U, shoulder[1] + 2 * U), (shoulder[0] - 16 * U, shoulder[1] - 4 * U),
          (shoulder[0] - 14 * U, shoulder[1] + 62 * U), (shoulder[0] - 50 * U, shoulder[1] + 58 * U)]
    d.polygon(bp, fill=(52, 58, 66), outline=OUT, width=int(3 * U))
    d.rectangle([shoulder[0] - 46 * U, shoulder[1] + 30 * U, shoulder[0] - 18 * U, shoulder[1] + 44 * U], fill=(64, 72, 82))
    # torso (jacket)
    torso = [(shoulder[0] - 22 * U, shoulder[1] - 6 * U), (shoulder[0] + 20 * U, shoulder[1] - 4 * U),
             (hip[0] + 24 * U, hip[1] + 8 * U), (hip[0] - 22 * U, hip[1] + 8 * U)]
    d.polygon(torso, fill=TEAL, outline=OUT, width=int(3 * U))
    d.polygon([(shoulder[0] + 6 * U, shoulder[1] - 4 * U), (shoulder[0] + 20 * U, shoulder[1] - 4 * U),
               (hip[0] + 24 * U, hip[1] + 8 * U), (hip[0] + 10 * U, hip[1] + 8 * U)], fill=TEAL_L)
    for yy in (0.55, 0.78):
        y = lerp(shoulder[1], hip[1], yy)
        d.rectangle([shoulder[0] - 21 * U, y, hip[0] + 23 * U, y + 7 * U], fill=ORANGE)
        d.rectangle([shoulder[0] - 21 * U, y + 2.5 * U, hip[0] + 23 * U, y + 4.5 * U], fill=REFL)
    d.line([(shoulder[0] + 14 * U, shoulder[1] - 2 * U), (hip[0] + 18 * U, hip[1] + 6 * U)], fill=TEAL_D, width=int(2 * U))  # zip
    # backpack strap
    d.line([(shoulder[0] - 4 * U, shoulder[1] - 2 * U), (shoulder[0] - 10 * U, shoulder[1] + 58 * U)], fill=(40, 44, 50), width=int(6 * U))
    leg(p, True)
    arm(p + math.pi, True)
    # neck + head
    neck = (shoulder[0] + 4 * U, shoulder[1] - 8 * U)
    d.rectangle([neck[0] - 8 * U, neck[1] - 12 * U, neck[0] + 9 * U, neck[1] + 4 * U], fill=SKIN_D)
    hc = (neck[0] + 4 * U, neck[1] - 34 * U)
    # collar
    d.polygon([(shoulder[0] - 18 * U, shoulder[1] - 4 * U), (neck[0] + 12 * U, neck[1] - 2 * U), (neck[0] + 16 * U, neck[1] + 10 * U),
               (shoulder[0] - 20 * U, shoulder[1] + 8 * U)], fill=TEAL_D, outline=OUT, width=int(2 * U))
    # head shape (side): skull + jaw
    head = [(hc[0] - 22 * U, hc[1] - 10 * U), (hc[0] - 6 * U, hc[1] - 28 * U), (hc[0] + 16 * U, hc[1] - 24 * U),
            (hc[0] + 24 * U, hc[1] - 6 * U), (hc[0] + 26 * U, hc[1] + 2 * U), (hc[0] + 29 * U, hc[1] + 8 * U),
            (hc[0] + 25 * U, hc[1] + 11 * U), (hc[0] + 24 * U, hc[1] + 20 * U), (hc[0] + 14 * U, hc[1] + 28 * U),
            (hc[0] - 2 * U, hc[1] + 27 * U), (hc[0] - 16 * U, hc[1] + 16 * U), (hc[0] - 22 * U, hc[1] + 2 * U)]
    d.polygon(head, fill=SKIN, outline=OUT, width=int(3 * U))
    # stubble on jaw
    stub = [(hc[0] - 2 * U, hc[1] + 10 * U), (hc[0] + 22 * U, hc[1] + 14 * U), (hc[0] + 23 * U, hc[1] + 20 * U),
            (hc[0] + 14 * U, hc[1] + 27 * U), (hc[0] - 2 * U, hc[1] + 26 * U), (hc[0] - 10 * U, hc[1] + 16 * U)]
    sl = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sl).polygon(stub, fill=(120, 96, 70, 90))
    img.alpha_composite(sl)
    d = ImageDraw.Draw(img)
    # ear with pencil
    ex, ey = hc[0] - 4 * U, hc[1] + 2 * U
    d.ellipse([ex - 6 * U, ey - 8 * U, ex + 6 * U, ey + 8 * U], fill=SKIN_D, outline=OUT, width=int(2 * U))
    d.line([(ex - 14 * U, ey - 12 * U), (ex + 12 * U, ey - 6 * U)], fill=(214, 170, 40), width=int(5 * U))
    d.line([(ex + 12 * U, ey - 6 * U), (ex + 16 * U, ey - 5 * U)], fill=(60, 50, 40), width=int(4 * U))
    # eye, brow, nose, mouth
    blink = (t % 3.7) < 0.12
    exx, eyy = hc[0] + 16 * U, hc[1] - 4 * U
    if blink:
        d.line([(exx - 4 * U, eyy), (exx + 4 * U, eyy)], fill=OUT, width=int(2 * U))
    else:
        d.ellipse([exx - 4 * U, eyy - 3 * U, exx + 4 * U, eyy + 3 * U], fill=(250, 250, 246))
        d.ellipse([exx, eyy - 3 * U, exx + 4.5 * U, eyy + 3 * U], fill=EYE)
        d.ellipse([exx + 1.5 * U, eyy - 1.5 * U, exx + 3.5 * U, eyy + 1.5 * U], fill=(30, 30, 34))
    d.line([(exx - 6 * U, eyy - 8 * U), (exx + 6 * U, eyy - 7 * U)], fill=HAIR_D, width=int(3 * U))
    d.line([(hc[0] + 18 * U, hc[1] + 17 * U), (hc[0] + 24 * U, hc[1] + 16 * U)], fill=(150, 90, 80), width=int(2 * U))
    # hair at the back/side under hat
    d.polygon([(hc[0] - 22 * U, hc[1] - 10 * U), (hc[0] - 10 * U, hc[1] - 14 * U), (hc[0] - 6 * U, hc[1] - 2 * U),
               (hc[0] - 20 * U, hc[1] + 6 * U)], fill=HAIR, outline=OUT, width=int(2 * U))
    # hard hat
    hat_c = (hc[0] + 2 * U, hc[1] - 14 * U)
    d.chord([hat_c[0] - 27 * U, hat_c[1] - 22 * U, hat_c[0] + 27 * U, hat_c[1] + 22 * U], 180, 360, fill=ORANGE, outline=OUT, width=int(3 * U))
    d.rounded_rectangle([hat_c[0] - 30 * U, hat_c[1] - 3 * U, hat_c[0] + 38 * U, hat_c[1] + 4 * U], radius=3 * U, fill=ORANGE_D, outline=OUT, width=int(2 * U))
    d.line([(hat_c[0] - 4 * U, hat_c[1] - 21 * U), (hat_c[0] - 2 * U, hat_c[1] - 3 * U)], fill=(255, 168, 70), width=int(4 * U))
    star(d, hat_c[0] + 12 * U, hat_c[1] - 10 * U, 5 * U, (255, 255, 255))

    foot_anchor = (cw * 0.5 / S, (ch - 8 * U) / S)
    img = img.resize((cw // S, ch // S), Image.LANCZOS)
    return img, foot_anchor


# ---------------------------------------------------------------- film finishing
_grains = [Image.fromarray((np.random.default_rng(i).normal(0, 7, (H // 2, W // 2)) + 128).clip(0, 255).astype(np.uint8)).resize((W, H)) for i in range(6)]
_yy, _xx = np.mgrid[0:H, 0:W]
_vig = np.clip(1 - (((_xx - W / 2) / (W * 0.75)) ** 2 + ((_yy - H / 2) / (H * 0.8)) ** 2), 0, 1) ** 0.6
VIG = _vig[..., None]


def finish(img, fi, warm=(1.0, 1.0, 1.0)):
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    g = np.asarray(_grains[fi % len(_grains)]).astype(np.float32)[..., None] - 128
    a = a * (0.55 + 0.45 * VIG) + g
    a *= np.array(warm, np.float32)
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


# ---------------------------------------------------------------- shot K01
def render_k01(out, dur, preview=False):
    os.makedirs(out, exist_ok=True)
    speed = 150  # px/s of near layer
    total_scroll = speed * dur
    L = build_k01_layers(total_scroll)
    gulls = [(rng.uniform(0, W), rng.uniform(120, 380), rng.uniform(30, 70), rng.uniform(0, 6)) for _ in range(5)]
    n = int(dur * FPS)
    frames = [n // 2] if preview else range(n)
    for fi in frames:
        t = fi / FPS
        s = t * speed
        frame = L["sky"].copy()
        # gulls
        gd = ImageDraw.Draw(frame)
        for gx, gy, gv, ph in gulls:
            x = (gx + t * gv) % (W + 100) - 50
            y = gy + 8 * math.sin(t * 2 + ph)
            f = 10 * math.sin(t * 9 + ph)
            gd.line([(x - 14, y - f), (x, y), (x + 14, y - f)], fill=(70, 60, 70), width=3)
        frame.alpha_composite(L["far"].crop((int(s * 0.3), 0, int(s * 0.3) + W, H)))
        wtop, wbot = L["water_rect"]
        wl = L["water"].crop((int(s * 0.3), wtop, int(s * 0.3) + W, wbot))
        # ripple the water by shifting rows
        wa = np.array(wl)
        for y in range(0, wa.shape[0], 2):
            sh = int(5 * math.sin(y * 0.18 + t * 3.0) * (y / wa.shape[0] + 0.3))
            wa[y:y + 2] = np.roll(wa[y:y + 2], sh, axis=1)
        frame.alpha_composite(Image.fromarray(wa, "RGBA"), (0, wtop))
        # mist over water
        mo = int(t * 30) % W
        frame.alpha_composite(L["mist"].crop((mo, 0, mo + W, 360)), (0, wtop - 200))
        frame.alpha_composite(L["near"].crop((int(s), 0, int(s) + W, H)))
        # Matvey walks; camera tracks, he drifts slightly forward in frame
        m, (ax, ay) = draw_matvey_side(t, scale=1.0)
        mx = int(W * 0.42 + t * 8 - ax)
        my = int(L["ground_y"] - ay)
        # shadow
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse([mx + ax - 90, L["ground_y"] - 14, mx + ax + 90, L["ground_y"] + 12], fill=(40, 20, 30, 80))
        frame.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
        frame.alpha_composite(m, (mx, my))
        # foreground mist drift
        mo2 = int(W - (t * 60) % W)
        fm = L["mist"].crop((mo2, 0, mo2 + W, 360))
        fa = np.array(fm)
        fa[..., 3] = (fa[..., 3] * 0.55).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(fa, "RGBA"), (0, H - 300))
        img = finish(frame, fi, warm=(1.03, 0.99, 0.96))
        # fade in from black
        if t < 0.6:
            img = Image.blend(Image.new("RGB", (W, H)), img, ease(t / 0.6))
        img.save(f"{out}/f_{fi:05d}.png")


# ---------------------------------------------------------------- shot K04
def build_k04_bg():
    """Low-angle view of the factory facade with the school banner."""
    small = brick_facade(880, 400, seed=5, broken={(0, 2), (1, 6)}, light=(255, 214, 180))
    fw, fh = 2640, 1200
    fac = small.resize((fw, fh), Image.LANCZOS).convert("RGBA")
    fac.alpha_composite(crenellation(fw, BRICK_D, merlon=96, gap=70, hgt=80), (0, 0))
    d = ImageDraw.Draw(fac)
    # banner across the facade between the window rows
    by0, by1 = int(fh * 0.37), int(fh * 0.585)
    bx0, bx1 = int(fw * 0.08), int(fw * 0.42)
    d.rectangle([bx0, by0, bx1, by1], fill=(250, 248, 240), outline=(46, 140, 80), width=14)
    d.rectangle([bx0 + 22, by0 + 22, bx1 - 22, by1 - 22], outline=(46, 140, 80), width=4)
    for txt, size, dy in (("ШКОЛА", 120, -100), ("ОТКРЫТИЕ 1 СЕНТЯБРЯ", 58, 36)):
        font = ImageFont.truetype(FONT_B, size)
        tw = d.textlength(txt, font=font)
        d.text(((bx0 + bx1) / 2 - tw / 2, (by0 + by1) / 2 + dy - size * 0.1), txt, fill=(40, 120, 70), font=font)
    for x in (bx0 + 10, bx1 - 10):
        d.line([x, by0, x - 30, by0 - 60], fill=(60, 60, 60), width=5)
    # perspective: low angle, the top of the facade recedes
    sky = vgradient(W + 400, H + 200, [(0, (150, 176, 214)), (0.6, (250, 206, 176)), (1, (255, 224, 196))]).convert("RGBA")
    src = fac
    top_inset = 0.18
    coeffs = find_coeffs(
        [(0, 0), (fw, 0), (fw, fh), (0, fh)],
        [(fw * top_inset, 0), (fw * (1 - top_inset), 0), (fw, fh), (0, fh)])
    persp = src.transform((fw, fh), Image.PERSPECTIVE, coeffs, Image.BICUBIC)
    persp = persp.resize((int((W + 400) * 1.0), int((W + 400) / fw * fh)))
    sky.alpha_composite(persp, (0, H + 200 - persp.height))
    # morning sun glow from the right
    sky.alpha_composite(radial_glow(W + 400, H + 200, W + 300, 200, 1100, (255, 220, 170), 0.55))
    return sky


def find_coeffs(pa, pb):
    matrix = []
    for p1, p2 in zip(pa, pb):
        matrix.append([p2[0], p2[1], 1, 0, 0, 0, -p1[0] * p2[0], -p1[0] * p2[1]])
        matrix.append([0, 0, 0, p2[0], p2[1], 1, -p1[1] * p2[0], -p1[1] * p2[1]])
    A = np.array(matrix, dtype=np.float64)
    B = np.array([c for p in pa for c in p], dtype=np.float64)
    return np.linalg.solve(A, B).tolist()


def mouth_open(t, words, offset):
    """0..1 mouth openness from word timings (syllable-ish flapping)."""
    tt = t - offset
    for w in words:
        if w["start"] <= tt <= w["end"]:
            k = (tt - w["start"]) / max(0.05, w["end"] - w["start"])
            syl = max(1, sum(ch in "аеёиоуыэюяАЕЁИОУЫЭЮЯ" for ch in w["text"]))
            return 0.25 + 0.75 * abs(math.sin(k * math.pi * syl))
    return 0.0


def draw_matvey_face(t, mouth, look_up=1.0):
    """Medium close-up, 3/4 view, low angle, looking up-left at the facade."""
    S = 2
    cw, ch = 1100 * S, 1100 * S
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    U = 4.0 * S
    OUT = (36, 30, 30)
    breathe = math.sin(t * 1.6) * 1.2 * U
    cx, cy = cw * 0.5, ch * 0.42 + breathe
    # shoulders / jacket
    sh_y = cy + 70 * U
    jacket = [(cx - 130 * U, ch), (cx - 118 * U, sh_y + 30 * U), (cx - 70 * U, sh_y), (cx + 70 * U, sh_y + 4 * U),
              (cx + 124 * U, sh_y + 34 * U), (cx + 136 * U, ch)]
    d.polygon(jacket, fill=TEAL, outline=OUT, width=int(3 * U))
    d.polygon([(cx + 20 * U, sh_y + 2 * U), (cx + 70 * U, sh_y + 4 * U), (cx + 124 * U, sh_y + 34 * U), (cx + 136 * U, ch), (cx + 40 * U, ch)], fill=TEAL_D)
    # reflective stripes on chest
    for k, y in enumerate((sh_y + 64 * U, sh_y + 92 * U)):
        d.polygon([(cx - 124 * U, y), (cx + 128 * U, y + 6 * U), (cx + 129 * U, y + 18 * U), (cx - 125 * U, y + 12 * U)], fill=ORANGE)
        d.polygon([(cx - 124 * U, y + 5 * U), (cx + 128 * U, y + 11 * U), (cx + 128 * U, y + 13 * U), (cx - 124 * U, y + 7 * U)], fill=REFL)
    # collar
    d.polygon([(cx - 46 * U, sh_y - 6 * U), (cx - 8 * U, sh_y + 34 * U), (cx - 60 * U, sh_y + 30 * U)], fill=TEAL_L, outline=OUT, width=int(2 * U))
    d.polygon([(cx + 46 * U, sh_y - 4 * U), (cx + 8 * U, sh_y + 34 * U), (cx + 60 * U, sh_y + 32 * U)], fill=TEAL_D, outline=OUT, width=int(2 * U))
    d.line([(cx, sh_y + 34 * U), (cx + 4 * U, ch)], fill=(20, 50, 54), width=int(3 * U))
    # neck
    d.polygon([(cx - 22 * U, cy + 34 * U), (cx + 22 * U, cy + 34 * U), (cx + 26 * U, sh_y + 10 * U), (cx - 26 * U, sh_y + 10 * U)], fill=SKIN_D, outline=OUT, width=int(2 * U))
    # head: tilt up slightly (low angle -> we see the jaw)
    tilt = -6 * look_up

    def P(x, y):
        return rot((cx + x * U, cy + y * U), tilt, (cx, cy))

    # ears
    for sgn in (-1, 1):
        ex, ey = P(sgn * 49, 4)
        d.ellipse([ex - 8 * U, ey - 12 * U, ex + 8 * U, ey + 12 * U], fill=SKIN_D if sgn > 0 else SKIN, outline=OUT, width=int(2 * U))
    # pencil behind right ear (his right = screen left)
    px0, py0 = P(-66, -2)
    px1, py1 = P(-46, -24)
    d.line([(px0, py0), (px1, py1)], fill=(220, 176, 46), width=int(6 * U))
    d.line([(px0, py0), (px0 - 5 * U, py0 + 3 * U)], fill=(60, 50, 40), width=int(4 * U))
    head = []
    for i in range(40):
        a = 2 * math.pi * i / 40
        rx = 52 * U
        ry = 66 * U
        x = math.cos(a) * rx
        y = math.sin(a) * ry
        if y > 10 * U:  # squarer, strong jaw
            x *= 1.0 - 0.28 * ((y - 10 * U) / (56 * U)) ** 1.6
        head.append(rot((cx + x, cy + y), tilt, (cx, cy)))
    d.polygon(head, fill=SKIN, outline=OUT, width=int(3 * U))
    # shading on the right (away from light)
    shade = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    sd.polygon([rot((cx + 18 * U, cy - 60 * U), tilt, (cx, cy)), rot((cx + 60 * U, cy - 10 * U), tilt, (cx, cy)),
                rot((cx + 40 * U, cy + 56 * U), tilt, (cx, cy)), rot((cx + 14 * U, cy + 66 * U), tilt, (cx, cy)),
                rot((cx + 30 * U, cy + 10 * U), tilt, (cx, cy))], fill=SKIN_D + (150,))
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).polygon(head, fill=255)
    shade.putalpha(Image.fromarray(np.minimum(np.array(shade.split()[3]), np.array(mask))))
    img.alpha_composite(shade.filter(ImageFilter.GaussianBlur(6 * S)))
    # stubble: speckles on jaw/chin/upper lip, clipped to the head
    st = Image.new("RGBA", img.size, (0, 0, 0, 0))
    std = ImageDraw.Draw(st)
    r2 = random.Random(3)
    for _ in range(1100):
        x = r2.uniform(-46, 46)
        y = r2.uniform(14, 66)
        if (x / 46) ** 2 + ((y - 30) / 40) ** 2 > 1.15:
            continue
        if abs(x) < 16 and 16 < y < 26:  # leave space for nose base
            continue
        px, py = rot((cx + x * U, cy + y * U), tilt, (cx, cy))
        std.ellipse([px - 0.8 * U, py - 0.8 * U, px + 0.8 * U, py + 0.8 * U], fill=(120, 92, 66, 55))
    st.putalpha(Image.fromarray(np.minimum(np.array(st.split()[3]), np.array(mask))))
    img.alpha_composite(st)
    d = ImageDraw.Draw(img)

    # eyes looking up-left at the facade
    blink_t = t % 3.3
    blink = 1.0 - (max(0, 1 - abs(blink_t - 1.9) / 0.07) if abs(blink_t - 1.9) < 0.07 else 0)
    gx, gy = -3 * look_up, -4 * look_up
    for sgn in (-1, 1):
        ex, ey = P(sgn * 20, -6)
        ew, eh = 11 * U, 6.5 * U * blink
        if blink > 0.2:
            d.ellipse([ex - ew, ey - eh, ex + ew, ey + eh], fill=(250, 248, 244), outline=OUT, width=int(2 * U))
            d.ellipse([ex - 6 * U + gx * U, ey - 6 * U + gy * U, ex + 6 * U + gx * U, ey + 6 * U + gy * U], fill=EYE)
            d.ellipse([ex - 3 * U + gx * U, ey - 3 * U + gy * U, ex + 3 * U + gx * U, ey + 3 * U + gy * U], fill=(24, 26, 30))
            d.ellipse([ex - 2 * U + gx * U, ey - 4 * U + gy * U, ex + 0.5 * U + gx * U, ey - 1.5 * U + gy * U], fill=(255, 255, 255))
            # upper lid line (calm, slightly lowered lids)
            d.arc([ex - ew, ey - eh - 1 * U, ex + ew, ey + eh], 190, 350, fill=OUT, width=int(3 * U))
        else:
            d.line([(ex - ew, ey), (ex + ew, ey)], fill=OUT, width=int(3 * U))
        # brows: calm, one slightly raised
        raise_ = 2 if sgn < 0 else 0
        bx0, by0 = P(sgn * 8, -20 - raise_)
        bx1, by1 = P(sgn * 32, -19 - raise_ + 2)
        d.line([(bx0, by0), (bx1, by1)], fill=HAIR_D, width=int(5 * U))
    # nose
    n0 = P(-2, -4)
    n1 = P(-6, 16)
    n2 = P(4, 18)
    d.line([n0, n1, n2], fill=SKIN_D, width=int(3 * U))
    d.ellipse([P(-8, 15)[0] - 2 * U, P(-8, 15)[1] - 1.5 * U, P(-8, 15)[0] + 2 * U, P(-8, 15)[1] + 1.5 * U], fill=(170, 110, 96))
    # mouth: half-smile (left corner up) + openness
    mo = mouth
    ml = P(-17, 33)
    mr = P(15, 34)
    mt = P(-1, 31)
    if mo < 0.08:
        d.line([P(-18, 31), P(-8, 34), P(4, 34), P(15, 33)], fill=(120, 62, 58), width=int(3 * U))
        d.line([P(-18, 31), P(-21, 28)], fill=(120, 62, 58), width=int(3 * U))  # smile corner
    else:
        h = 3 + 10 * mo
        poly = [P(-17, 32), P(-6, 30), P(6, 30.5), P(15, 33), P(8, 33 + h * 0.8), P(-1, 33 + h), P(-10, 33 + h * 0.8)]
        d.polygon(poly, fill=(90, 34, 36), outline=(120, 62, 58), width=int(2 * U))
        if mo > 0.35:
            d.polygon([P(-11, 31.5), P(9, 32), P(7, 34), P(-9, 34)], fill=(240, 236, 226))
        d.line([P(-17, 32), P(-20, 29)], fill=(120, 62, 58), width=int(3 * U))
    _ = (ml, mr, mt)
    # hair: short dark-blond, visible at sides under the hat
    for sgn in (-1, 1):
        d.polygon([P(sgn * 50, -18), P(sgn * 40, -34), P(sgn * 52, -40), P(sgn * 56, -10)], fill=HAIR, outline=OUT, width=int(2 * U))
    # hard hat (seen slightly from below)
    hc = P(0, -44)
    d.chord([hc[0] - 64 * U, hc[1] - 50 * U, hc[0] + 64 * U, hc[1] + 40 * U], 180, 360, fill=ORANGE, outline=OUT, width=int(3 * U))
    d.ellipse([hc[0] - 70 * U, hc[1] - 10 * U, hc[0] + 70 * U, hc[1] + 12 * U], fill=ORANGE_D, outline=OUT, width=int(3 * U))
    d.ellipse([hc[0] - 56 * U, hc[1] - 4 * U, hc[0] + 56 * U, hc[1] + 10 * U], fill=(150, 76, 20))  # underside of brim
    d.line([(hc[0], hc[1] - 50 * U), (hc[0], hc[1] - 6 * U)], fill=(255, 170, 80), width=int(6 * U))  # ridge
    star(d, hc[0] + 30 * U, hc[1] - 22 * U, 8 * U, (255, 255, 255))
    # warm rim light on the left edge of the face (sun)
    return img.resize((cw // S, ch // S), Image.LANCZOS)


def render_k04(out, dur, words, offset, preview=False):
    os.makedirs(out, exist_ok=True)
    bg = build_k04_bg()
    n = int(dur * FPS)
    frames = [int(n * 0.45)] if preview else range(n)
    dust = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(1, 3), rng.uniform(0, 6)) for _ in range(60)]
    for fi in frames:
        t = fi / FPS
        k = ease(t / dur)
        # slow push-in on the background
        z = 1.0 + 0.04 * k
        bw, bh = int(W / z), int(H / z)
        ox = int(140 + 60 * k)
        crop = bg.crop((ox, 60, ox + bw, 60 + bh)).resize((W, H))
        frame = crop.filter(ImageFilter.GaussianBlur(2.2))  # shallow depth of field
        frame = frame.convert("RGBA")
        dd = ImageDraw.Draw(frame)
        for x, y, r, ph in dust:
            xx = (x + t * 12) % W
            yy = (y - t * 6 + 8 * math.sin(t + ph)) % H
            dd.ellipse([xx - r, yy - r, xx + r, yy + r], fill=(255, 236, 200, 110))
        face = draw_matvey_face(t, mouth_open(t, words, offset), look_up=1.0)
        fz = 1.0 + 0.03 * k
        fw = int(face.width * fz)
        face = face.resize((fw, fw))
        frame.alpha_composite(face, (int(W * 0.66 - fw / 2), int(H - fw * 0.98)))
        img = finish(frame, fi, warm=(1.05, 1.0, 0.94))
        img.save(f"{out}/f_{fi:05d}.png")


# ---------------------------------------------------------------- end card
def render_end(out, dur, preview=False):
    os.makedirs(out, exist_ok=True)
    n = int(dur * FPS)
    f1 = ImageFont.truetype(FONT_B, 150)
    f2 = ImageFont.truetype(FONT_SERIF, 52)
    frames = [n - 1] if preview else range(n)
    for fi in frames:
        t = fi / FPS
        img = vgradient(W, H, [(0, (24, 30, 40)), (1, (52, 36, 40))]).convert("RGBA")
        d = ImageDraw.Draw(img)
        a = ease(t / 0.6)
        t1, t2 = "МАТВЕЙ СТРОИТ", "Серия 1 · Почти такой же бетон"
        w1 = d.textlength(t1, font=f1)
        w2 = d.textlength(t2, font=f2)
        y = H / 2 - 120 + 20 * (1 - a)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.text((W / 2 - w1 / 2, y), t1, font=f1, fill=ORANGE + (int(255 * a),))
        star(ld, W / 2 + w1 / 2 + 60, y + 80, 34, (255, 255, 255, int(255 * a)))
        ld.text((W / 2 - w2 / 2, y + 200), t2, font=f2, fill=(236, 226, 214, int(255 * ease((t - 0.4) / 0.6))))
        img.alpha_composite(layer)
        finish(img, fi).save(f"{out}/f_{fi:05d}.png")


if __name__ == "__main__":
    import json
    out = sys.argv[1]
    preview = "--preview" in sys.argv
    timing = json.load(open(os.path.join(os.path.dirname(__file__), "timing.json")))
    only = [a for a in sys.argv[2:] if not a.startswith("--")]
    if not only or "k01" in only:
        render_k01(f"{out}/frames_k01", timing["k01_dur"], preview)
    if not only or "k04" in only:
        render_k04(f"{out}/frames_k04", timing["k04_dur"], timing["m1_words"], timing["m1_offset"], preview)
    if not only or "end" in only:
        render_end(f"{out}/frames_end", timing["end_dur"], preview)
