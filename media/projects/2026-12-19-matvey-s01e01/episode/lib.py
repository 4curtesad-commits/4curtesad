"""Compositing helpers for the hybrid episode renderer (AI stills + 2.5D animation)."""
import math
import os
import wave
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "assets", "raw")
WEB = os.path.join(ROOT, "assets", "web")
WORK = os.path.join(ROOT, "work")
W, H = (1080, 1920) if os.environ.get("VERTICAL") else (1920, 1080)
FPS = 24
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


# ------------------------------------------------------------------ math
def clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def ease(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def lerpv(a, b, t):
    return tuple(lerp(x, y, t) for x, y in zip(a, b))


def font(path, size):
    return _font(path, int(size))


@lru_cache(maxsize=64)
def _font(path, size):
    return ImageFont.truetype(path, size)


# ------------------------------------------------------------------ images
@lru_cache(maxsize=64)
def load(name, max_side=None):
    path = os.path.join(RAW, name)
    if not os.path.exists(path):  # git keeps only the WebP copies in assets/web
        path = os.path.join(WEB, os.path.splitext(name)[0] + ".webp")
    im = Image.open(path)
    im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
    if max_side and max(im.size) > max_side:
        s = max_side / max(im.size)
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    return im


@lru_cache(maxsize=32)
def blurred(name, radius=10):
    return load(name).filter(ImageFilter.GaussianBlur(radius))


@lru_cache(maxsize=16)
def graded_bg(name, grade):
    """Background with a static colour grade baked in (cached)."""
    im = load(name).convert("RGB")
    return apply_grade(im, grade)


def apply_grade(im, grade, amount=1.0):
    if not grade or amount <= 0:
        return im
    a = np.asarray(im).astype(np.float32) / 255.0
    g = grade_array(a, grade)
    if amount < 1:
        g = a + (g - a) * amount
    return Image.fromarray((np.clip(g, 0, 1) * 255).astype(np.uint8))


def grade_array(a, grade):
    if grade == "sunset":
        lum = a.mean(axis=2, keepdims=True)
        tint = np.array([1.18, 0.86, 0.62], np.float32)
        g = (a * 0.55 + lum * 0.45) * tint * 1.05
        return g
    if grade == "dusk":
        tint = np.array([0.78, 0.82, 1.05], np.float32)
        return a * tint * 0.92
    if grade == "night_blue":
        lum = a.mean(axis=2, keepdims=True)
        tint = np.array([0.55, 0.72, 1.0], np.float32)
        return (a * 0.4 + lum * 0.6) * tint * 1.08 + 0.02
    if grade == "memory":
        lum = a.mean(axis=2, keepdims=True)
        tint = np.array([1.12, 0.98, 0.78], np.float32)
        g = (a * 0.6 + lum * 0.4) * tint
        return g * 0.92 + 0.07
    if grade == "cold":
        lum = a.mean(axis=2, keepdims=True)
        tint = np.array([0.85, 0.95, 1.08], np.float32)
        return (a * 0.5 + lum * 0.5) * tint
    return a


@lru_cache(maxsize=4)
def vignette_mask(strength=0.35):
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2) / math.sqrt(2)
    return (1 - strength * np.clip(d, 0, 1) ** 2.2)[..., None].astype(np.float32)


def vignette(im, strength=0.35):
    a = np.asarray(im).astype(np.float32)
    a *= vignette_mask(strength)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def fade(im, k, color=(0, 0, 0)):
    """k=1 fully visible, 0 = solid color."""
    if k >= 1:
        return im
    return Image.blend(Image.new("RGB", im.size, color), im, clamp(k))


# ------------------------------------------------------------------ camera
class Cam:
    """Camera over a background in its own pixel space."""

    def __init__(self, bg_size, cx, cy, zoom):
        bw, bh = bg_size
        cw = bw / zoom
        ch = cw * H / W
        if ch > bh:
            ch = bh
            cw = ch * W / H
        cx = clamp(cx, cw / 2, bw - cw / 2)
        cy = clamp(cy, ch / 2, bh - ch / 2)
        self.x0, self.y0 = cx - cw / 2, cy - ch / 2
        self.cw, self.ch = cw, ch
        self.s = W / cw

    def box(self):
        return (self.x0, self.y0, self.x0 + self.cw, self.y0 + self.ch)

    def to_screen(self, x, y):
        return (x - self.x0) * self.s, (y - self.y0) * self.s


def cam_at(bg_size, k0, k1, t, e=True):
    """k = (cx, cy, zoom) keyframes; t in 0..1."""
    tt = ease(t) if e else clamp(t)
    return Cam(bg_size, *lerpv(k0, k1, tt))


def render_bg(img, cam):
    return img.transform((W, H), Image.EXTENT, cam.box(), Image.BILINEAR).convert("RGB")


# ------------------------------------------------------------------ sprites
def paste_sprite(frame, spr, x, y, height, anchor="foot", flip=False, alpha=1.0):
    """Paste RGBA sprite scaled to `height` screen px; (x, y) = foot centre or centre."""
    if height < 4:
        return
    s = height / spr.height
    w = max(1, round(spr.width * s))
    h = max(1, round(height))
    im = spr.resize((w, h), Image.BILINEAR)
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    if alpha < 1:
        a = im.getchannel("A").point(lambda v: int(v * alpha))
        im.putalpha(a)
    if anchor == "foot":
        px, py = round(x - w / 2), round(y - h)
    elif anchor == "bottom":
        px, py = round(x - w / 2), round(y - h)
    else:
        px, py = round(x - w / 2), round(y - h / 2)
    frame.paste(im, (px, py), im)


def shadow_ellipse(frame, x, y, w, alpha=90):
    ov = Image.new("L", (int(w * 1.4), int(w * 0.35)), 0)
    d = ImageDraw.Draw(ov)
    d.ellipse([w * 0.2, w * 0.05, w * 1.2, w * 0.3], fill=alpha)
    ov = ov.filter(ImageFilter.GaussianBlur(w * 0.05 + 1))
    black = Image.new("RGB", ov.size, (20, 16, 12))
    frame.paste(black, (int(x - ov.width / 2), int(y - ov.height / 2)), ov)


# ------------------------------------------------------------------ talking heads
MCU_SIDE = 1200


def _phase_shift(a, b):
    """Integer (dy, dx) to move b onto a."""
    fa = np.fft.fft2(a)
    fb = np.fft.fft2(b)
    r = fa * np.conj(fb)
    r /= np.abs(r) + 1e-9
    c = np.fft.ifft2(r).real
    dy, dx = np.unravel_index(np.argmax(c), c.shape)
    if dy > a.shape[0] // 2:
        dy -= a.shape[0]
    if dx > a.shape[1] // 2:
        dx -= a.shape[1]
    return int(dy), int(dx)


@lru_cache(maxsize=8)
def mcu_states(name):
    """Return [closed, half, open] RGBA images for a talking head."""
    closed = load(f"mcu_{name}.png", MCU_SIDE)
    if not any(os.path.exists(os.path.join(d, f"mcu_{name}_open.{e}")) for d, e in ((RAW, "png"), (WEB, "webp"))):
        return [closed, closed, closed]
    op = load(f"mcu_{name}_open.png", MCU_SIDE).resize(closed.size, Image.LANCZOS)
    ca = np.asarray(closed).astype(np.float32)
    oa = np.asarray(op).astype(np.float32)
    g1 = ca[..., :3].mean(2) * (ca[..., 3] / 255)
    g2 = oa[..., :3].mean(2) * (oa[..., 3] / 255)
    dy, dx = _phase_shift(g1, g2)
    oa = np.roll(oa, (dy, dx), axis=(0, 1))
    diff = np.abs(ca[..., :3] - oa[..., :3]).mean(2) * (ca[..., 3] / 255) * (oa[..., 3] / 255)
    dimg = Image.fromarray(np.clip(diff * 3, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))
    d = np.asarray(dimg).astype(np.float32)
    m = (d > 40).astype(np.uint8)
    # keep the biggest blob in the face area (the mouth)
    m = _largest_blob(m)
    mimg = Image.fromarray(m * 255).filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(9))
    mask = np.asarray(mimg).astype(np.float32)[..., None] / 255.0
    out = []
    for k in (0.0, 0.55, 1.0):
        mix = ca * (1 - mask * k) + oa * (mask * k)
        mix[..., 3] = ca[..., 3]
        out.append(Image.fromarray(np.clip(mix, 0, 255).astype(np.uint8), "RGBA"))
    if name == "boruzdin":  # his whole beard moves: a half blend shows a double mouth
        out[1] = out[2]
    return out


def _largest_blob(m):
    h, w = m.shape
    lab = np.zeros((h, w), np.int32)
    best, best_n, cur = 0, 0, 0
    ys, xs = np.nonzero(m)
    # downsampled flood fill on a coarse grid for speed
    small = Image.fromarray(m * 255).resize((w // 8, h // 8), Image.BOX)
    sm = (np.asarray(small) > 20).astype(np.uint8)
    sh, sw = sm.shape
    lab = np.zeros((sh, sw), np.int32)
    sizes = {}
    for y in range(sh):
        for x in range(sw):
            if sm[y, x] and not lab[y, x]:
                cur += 1
                stack = [(y, x)]
                lab[y, x] = cur
                n = 0
                while stack:
                    cy, cx = stack.pop()
                    n += 1
                    for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                        if 0 <= ny < sh and 0 <= nx < sw and sm[ny, nx] and not lab[ny, nx]:
                            lab[ny, nx] = cur
                            stack.append((ny, nx))
                sizes[cur] = n
    if not sizes:
        return m
    best = max(sizes, key=sizes.get)
    keep = Image.fromarray(((lab == best) * 255).astype(np.uint8)).resize((w, h), Image.NEAREST)
    keep = keep.filter(ImageFilter.MaxFilter(9))
    return (m * (np.asarray(keep) > 0)).astype(np.uint8)


# ------------------------------------------------------------------ audio envelopes
@lru_cache(maxsize=64)
def line_env(line_id):
    """Per-frame mouth level 0/1/2 for a line wav."""
    path = os.path.join(WORK, "lines", f"{line_id}.wav")
    with wave.open(path) as wf:
        sr = wf.getframerate()
        a = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float32) / 32768
    hop = sr // FPS
    n = len(a) // hop
    rms = np.array([np.sqrt(np.mean(a[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(n)])
    ref = np.percentile(rms, 90) + 1e-6
    r = rms / ref
    lv = np.where(r > 0.55, 2, np.where(r > 0.22, 1, 0))
    # avoid 1-frame flicker: alternate open frames for long vowels look more alive
    for i in range(2, len(lv), 4):
        if lv[i] == 2 and lv[i - 1] == 2:
            lv[i] = 1
    return lv


# ------------------------------------------------------------------ text overlays
def text_center(d, cx, cy, s, f, fill, stroke=0, stroke_fill=(0, 0, 0)):
    bb = d.textbbox((0, 0), s, font=f, stroke_width=stroke)
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    d.text((cx - w / 2 - bb[0], cy - h / 2 - bb[1]), s, font=f, fill=fill, stroke_width=stroke,
           stroke_fill=stroke_fill)


def overlay_title(frame, text, k, y=H * 0.82, size=64):
    """Lower-centre title card with a soft dark band; k = opacity 0..1."""
    if k <= 0:
        return frame
    ov = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    f = font(FONT_SERIF, size)
    bb = d.textbbox((0, 0), text, font=f)
    tw = bb[2] - bb[0]
    pad = 60
    band = Image.new("L", (tw + pad * 4, size * 2 + 40), 0)
    bd = ImageDraw.Draw(band)
    bd.rounded_rectangle([pad, 10, band.width - pad, band.height - 10], radius=30, fill=int(170 * k))
    band = band.filter(ImageFilter.GaussianBlur(18))
    ov.paste((10, 8, 6, 255), (int(W / 2 - band.width / 2), int(y - band.height / 2)), band)
    text_center(d, W / 2, y, text, f, (255, 236, 200, int(255 * k)))
    return Image.alpha_composite(frame.convert("RGBA"), ov).convert("RGB")


def overlay_sign(frame, lines, k, t):
    """Old-cartoon framed sign that swings in from the top."""
    if k <= 0:
        return frame
    sw, sh = 860, 300
    sign = Image.new("RGBA", (sw + 40, sh + 140), (0, 0, 0, 0))
    d = ImageDraw.Draw(sign)
    ox = 20
    # ropes
    d.line([(ox + 120, 0), (ox + 160, 120)], fill=(70, 50, 30, 255), width=6)
    d.line([(ox + sw - 120, 0), (ox + sw - 160, 120)], fill=(70, 50, 30, 255), width=6)
    d.rounded_rectangle([ox, 110, ox + sw, 110 + sh], radius=26, fill=(92, 58, 30, 255))
    d.rounded_rectangle([ox + 18, 128, ox + sw - 18, 92 + sh], radius=18, fill=(246, 230, 196, 255))
    d.rounded_rectangle([ox + 30, 140, ox + sw - 30, 80 + sh], radius=14, outline=(150, 40, 30, 255), width=4)
    for i, s in enumerate(lines):
        text_center(d, ox + sw / 2, 110 + sh / 2 + (i - (len(lines) - 1) / 2) * 92, s,
                    font(FONT_SERIF, 74), (60, 30, 20, 255))
    ang = math.sin(t * 2.6) * 4 * (1 - 0.6 * clamp(t / 3)) if k >= 1 else 0
    sign = sign.rotate(ang, resample=Image.BICUBIC, expand=True, center=(sign.width / 2, 0))
    drop = (1 - ease(k)) * -500
    x = int(W * 0.5 - sign.width / 2)
    y = int(40 + drop)
    fr = frame.convert("RGBA")
    shadow = Image.new("RGBA", sign.size, (0, 0, 0, 0))
    shadow.putalpha(sign.getchannel("A").point(lambda v: v * 0.45).filter(ImageFilter.GaussianBlur(14)))
    fr.paste(shadow, (x + 18, y + 22), shadow)
    fr.paste(sign, (x, y), sign)
    return fr.convert("RGB")


def end_card(t, dur):
    im = Image.new("RGB", (W, H), (8, 8, 10))
    d = ImageDraw.Draw(im)
    k1 = ease((t - 0.2) / 0.8)
    k2 = ease((t - 1.0) / 0.8)
    f1 = font(FONT_B, 150)
    f2 = font(FONT_SERIF, 58)
    if k1 > 0:
        col = tuple(int(c * k1) for c in (244, 136, 36))
        text_center(d, W / 2, H * 0.42, "МАТВЕЙ СТРОИТ", f1, col)
        # small north star above
        cx, cy, r = W / 2, H * 0.42 - 150, 28 * k1
        pts = []
        for i in range(8):
            a = math.pi / 4 * i - math.pi / 2
            rr = r if i % 2 == 0 else r * 0.32
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        d.polygon(pts, fill=tuple(int(c * k1) for c in (240, 240, 235)))
    if k2 > 0:
        col = tuple(int(c * k2) for c in (225, 220, 210))
        text_center(d, W / 2, H * 0.58, "Серия 1 · Почти такой же бетон", f2, col)
    return fade(im, clamp((dur - t) / 0.6))


# ------------------------------------------------------------------ particles
def smoke_puffs(frame, t, src_fn, t0=0.0, t1=99.0, rate=7, life=2.2, size=70, color=(45, 42, 40), seed=3,
                drift=(-70, -110)):
    """Draw smoke puffs emitted by src_fn(time)->(x, y) on screen between t0..t1."""
    ov = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    rng = np.random.default_rng(seed)
    n = int((t1 - t0) * rate) + 1
    offs = rng.random((n, 4))
    any_p = False
    for i in range(n):
        te = t0 + i / rate
        age = t - te
        if age < 0 or age > life or te > t1:
            continue
        sx, sy = src_fn(te)
        k = age / life
        x = sx + drift[0] * age + (offs[i, 0] - 0.5) * 60 * age
        y = sy + drift[1] * age + (offs[i, 1] - 0.5) * 30
        r = size * (0.4 + 1.6 * k) * (0.8 + 0.4 * offs[i, 2])
        a = int(150 * (1 - k) ** 1.5)
        c = tuple(int(v + 30 * offs[i, 3]) for v in color)
        d.ellipse([x - r, y - r, x + r, y + r], fill=c + (a,))
        any_p = True
    if not any_p:
        return frame
    ov = ov.filter(ImageFilter.GaussianBlur(12))
    return Image.alpha_composite(frame.convert("RGBA"), ov).convert("RGB")


def falling_specks(frame, t, n=60, seed=5, color=(150, 80, 40), area=(0, 0, W, H), speed=160, size=(2, 6),
                   blur=0.6, sway=30):
    ov = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    rng = np.random.default_rng(seed)
    p = rng.random((n, 5))
    x0, y0, x1, y1 = area
    hh = y1 - y0
    for i in range(n):
        y = y0 + ((p[i, 1] * hh + t * speed * (0.6 + 0.8 * p[i, 2])) % hh)
        x = x0 + p[i, 0] * (x1 - x0) + math.sin(t * 2 + p[i, 3] * 6) * sway
        r = size[0] + (size[1] - size[0]) * p[i, 4]
        d.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=color + (int(150 + 100 * p[i, 3]),))
    if blur:
        ov = ov.filter(ImageFilter.GaussianBlur(blur))
    return Image.alpha_composite(frame.convert("RGBA"), ov).convert("RGB")


def light_glow(frame, k=0.25, color=(255, 200, 140)):
    """Soft bloom/haze for flashbacks."""
    b = frame.filter(ImageFilter.GaussianBlur(24))
    glow = Image.blend(frame, b, 0.6)
    tint = Image.new("RGB", frame.size, color)
    glow = Image.blend(glow, tint, 0.12)
    return Image.blend(frame, glow, k)


def shake(t, amp=8, freq=23, seed=0):
    return (amp * math.sin(t * freq + seed) * math.sin(t * 7.3 + 1.7 * seed),
            amp * 0.6 * math.sin(t * freq * 1.3 + 2 + seed))
