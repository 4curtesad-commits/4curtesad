"""Episode 1, script v3 (comedy cut): cold open, hard cuts, joke name plates, delay counter.

Line ids start with "3" (cut by split_lines_v3.py). render.py uses this module.
"""
import math
import os
from functools import lru_cache

from shots import *  # noqa: F401,F403
from shots import PHONE, Seg, truck, exhaust_src, draw_slab, fence_gap_mask, phone_label, bg_frame, walker

FONT_T = os.path.join(ROOT, "assets", "fonts", "RussoOne-Regular.ttf")
PHONE.update({"3A1", "3A6", "3A7"})
YEL, INK = (255, 200, 30), (24, 24, 26)


# ------------------------------------------------------------------ helpers
def cut(fr, S, t, vig=0.28, fin=0.0, fout=0.0):
    fr = vignette(fr.convert("RGB"), vig)
    k = min(clamp(t / fin) if fin else 1, clamp((S.dur - t) / fout) if fout else 1)
    return fade(fr, k)


def pop(t, d=0.28):
    """0..1 with overshoot."""
    x = clamp(t / d)
    return 1 + 2.7 * (x - 1) ** 3 + 1.7 * (x - 1) ** 2


@lru_cache(maxsize=64)
def _sized(name, lv, h):
    im = mcu_states(name)[lv]
    return im.resize((round(im.width * h / im.height), h), Image.BILINEAR)


def head(fr, S, t, who, x, size, var=None, ph=0.0, y=H + 40, lean=0.0, mouth=None):
    """Talking head that sways, nods and leans with the speech."""
    spk = who.upper()
    talk = S.talking(spk, t)
    lv = 0 if var else (S.level(spk, t) if mouth is None else mouth)
    amp = 1.0 if talk else 0.35
    ang = lean + amp * (1.9 * math.sin(t * 5.1 + ph) + 1.1 * math.sin(t * 8.7 + ph * 2))
    bob = amp * 9 * abs(math.sin(t * 6.3 + ph))
    im = _sized(f"{who}_{var}" if var else who, lv, int(size))
    pad = 60
    c = Image.new("RGBA", (im.width + 2 * pad, im.height + pad), (0, 0, 0, 0))
    c.paste(im, (pad, pad))
    c = c.rotate(ang, Image.BILINEAR, center=(c.width / 2, c.height))
    fr.paste(c, (int(x - c.width / 2), int(y - c.height - bob + 12)), c)


def punch(fr, t, t0, z=1.13, cx=0.5, cy=0.42):
    """Hard punch-in on the punchline."""
    if t < t0:
        return fr
    z = 1 + (z - 1) * clamp((t - t0) / 0.1) + 0.012 * (t - t0)
    w, h = W / z, H / z
    x0, y0 = (W - w) * cx, (H - h) * cy
    return fr.transform((W, H), Image.EXTENT, (x0, y0, x0 + w, y0 + h), Image.BILINEAR)


def jolt(fr, t, amp=8, freq=40):
    sx, sy = shake(t, amp, freq)
    m = amp * 1.6
    return fr.transform((W, H), Image.EXTENT, (m + sx, m + sy, W - m + sx, H - m + sy), Image.BILINEAR)


def hazard(d, box, step=34):
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=YEL)
    h = y1 - y0
    x = x0 - h
    while x < x1:
        pts = [(x, y1), (x + h, y0), (x + h + step / 2, y0), (x + step / 2, y1)]
        d.polygon([(clamp(px, x0, x1), py) for px, py in pts], fill=INK)
        x += step


def plate(fr, t, t0, name, joke, right=False, y=800):
    """Joke name plate that slams in from the side."""
    if t < t0:
        return fr
    f1, f2 = font(FONT_T, 66), font(FONT_T, 38)
    d = ImageDraw.Draw(fr)
    w = int(max(d.textlength(name, f1), d.textlength(joke, f2))) + 80
    k = pop(t - t0)
    x = (W - 60 - w * k) if right else (60 - w + w * k)
    x = int(x)
    d.rectangle([x + 10, y + 10, x + w + 10, y + 188], fill=(0, 0, 0))
    d.rectangle([x, y, x + w, y + 178], fill=INK)
    hazard(d, (x, y, x + w, y + 20))
    d.text((x + 38, y + 30), name, font=f1, fill=YEL)
    d.text((x + 38, y + 114), joke, font=f2, fill=(245, 245, 240))
    return fr


def counter(fr, t, t0, days, label="ОТСТАВАНИЕ ОТ ГРАФИКА", word="ДЕНЬ", x=W - 700, y=60, bump=None):
    if t < t0:
        return fr
    k = pop(t - t0)
    y = int(y - 360 + 360 * k)
    ov = Image.new("RGBA", (640, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.rounded_rectangle([0, 0, 639, 299], 22, fill=(245, 240, 225), outline=INK, width=8)
    hazard(d, (8, 8, 631, 40))
    text_center(d, 320, 78, label, font(FONT_T, 38), INK)
    s = 150
    if bump is not None and t > bump:
        s = int(150 + 50 * max(0, 1 - (t - bump) / 0.35))
    text_center(d, 210, 190, str(days), font(FONT_T, s), (205, 35, 25))
    text_center(d, 455, 200, word, font(FONT_T, 66), INK)
    fr.paste(ov, (x, y), ov)
    return fr


def big(fr, t, t0, text, y=150, size=88, dur=99):
    if not t0 <= t < t0 + dur:
        return fr
    d = ImageDraw.Draw(fr)
    text_center(d, W / 2, y, text, font(FONT_T, size * (0.6 + 0.4 * pop(t - t0))), YEL, stroke=10, stroke_fill=INK)
    return fr


BGK = {"L2.jpg": (900, 750), "L3.jpg": (1500, 750), "L4.jpg": (1500, 700), "L5.jpg": (1500, 800),
       "L6.jpg": (1400, 800), "L7.jpg": (1900, 700), "L9.jpg": (1300, 650)}


def solo(S, t, bg, who, var=None, x=0.5, size=1120, dx=0, grade=None, z=1.35):
    cx, cy = BGK[bg]
    fr, _ = bg_frame(bg, t, S.dur, (cx + dx, cy, z), (cx + dx, cy, z + 0.09), grade, blur=11)
    head(fr, S, t, who, W * x, size * (1 + 0.012 * t), var=var)
    return fr


def duo(S, t, bg, l, r, lv=None, rv=None, grade=None, z=1.2, lx=500, rx=1420, size=980):
    cx, cy = BGK[bg]
    fr, _ = bg_frame(bg, t, S.dur, (cx - 40, cy, z), (cx + 40, cy, z + 0.05), grade, blur=8)
    head(fr, S, t, l, lx, size, var=lv)
    head(fr, S, t, r, rx, size, var=rv, ph=1.7)
    return fr


def mk(fn):
    """Wrap a frame function: hard cut + light vignette."""
    return lambda t, S: cut(fn(t, S), S, t)


def solo_(bg, who, var=None, pz=None, **kw):
    def f(t, S):
        fr = solo(S, t, bg, who, var, **kw)
        return punch(fr, t, S.placed[0][1] + pz) if pz is not None else fr
    return mk(f)


def note(fr, x, y, pen=False):
    d = ImageDraw.Draw(fr)
    d.polygon([(x, y), (x + 150, y - 18), (x + 162, y + 160), (x + 10, y + 178)], fill=(240, 236, 222),
              outline=(120, 110, 95))
    for i in range(4):
        d.line([(x + 24, y + 34 + i * 30), (x + 132, y + 20 + i * 30)], fill=(90, 90, 120), width=4)
    if pen:
        d.line([(x + 60, y + 150), (x + 200, y + 40)], fill=(30, 60, 170), width=11)


# ------------------------------------------------------------------ cold open
def yard_truck(t, S, a, b, wd, flip=False, t0=0.0, col=(45, 42, 40)):
    fr, cam = bg_frame("L6.jpg", t, S.dur, (1360, 900, 1.15), (1360, 900, 1.28))
    f = lambda tt: lerp(a, b, ease(clamp((tt - t0) / wd)))
    truck(fr, cam, t, f(t), 1330, flip=flip)
    fr = smoke_puffs(fr, t, exhaust_src(cam, f, 1330, flip), 0, S.dur, rate=10, size=60,
                     drift=(110 if flip else -110, -120), color=col)
    return jolt(fr, t, 6 if t < t0 + wd else 2)


def s01(t, S):
    return cut(yard_truck(t, S, -900, 1300, 1.3), S, t)


def s02(t, S):
    fr, _ = bg_frame("ins_pour_watery.jpg", t, S.dur, (1360, 800, 1.1), (1450, 880, 1.32))
    fr = falling_specks(fr, t, n=70, seed=8, color=(120, 116, 108), area=(W * 0.3, H * 0.4, W * 0.7, H),
                        speed=560, size=(3, 9), sway=10)
    return cut(jolt(fr, t, 3), S, t)


def phone(t, S, buzz=0.5, amp=5):
    fr, cam = bg_frame("ins_phone_hand.jpg", t, S.dur, (1350, 850, 1.3), (1330, 800, 1.42))
    d = ImageDraw.Draw(fr)
    (x0, y0), (x1, y1) = cam.to_screen(1240, 385), cam.to_screen(1580, 475)
    d.rounded_rectangle([x0, y0, x1, y1], 18, fill=(30, 44, 58))
    text_center(d, (x0 + x1) / 2, (y0 + y1) / 2, "Азиз (бай)", font(FONT_T, 50 * cam.s), (255, 255, 255))
    if t < buzz or amp > 8:
        fr = jolt(fr, t, amp, 60)
    return fr


s04 = mk(phone)


def s05(t, S):
    """Freeze frame on Matvey's look."""
    fz = 0.55
    fr = solo(S, min(t, fz), "L6.jpg", "matvey", "skept", x=0.62, z=1.4)
    if t >= fz:
        g = np.asarray(fr).astype(np.float32).mean(2, keepdims=True)
        fr = Image.fromarray(np.clip(g * np.array([1.08, 0.98, 0.8]), 0, 255).astype(np.uint8))
        fr = punch(fr, t, fz, 1.1, cx=0.7)
        if t < fz + 0.12:
            fr = Image.blend(fr, Image.new("RGB", fr.size, (255, 255, 255)), 0.6)
        fr = plate(fr, t, fz + 0.35, "МАТВЕЙ, ИНЖЕНЕР", "Стаж на объекте: 4 часа", y=780)
    return cut(fr, S, t)


def title(t, dur, end=False):
    im = Image.new("RGB", (W, H), YEL)
    d = ImageDraw.Draw(im)
    hazard(d, (0, 0, W, 90), 120)
    hazard(d, (0, H - 90, W, H), 120)
    s = 190 * (1 + 1.6 * (1 - clamp(t / 0.16)))
    text_center(d, W / 2, H * 0.43, "МАТВЕЙ СТРОИТ", font(FONT_T, s), INK)
    sub = "Продолжение следует" if end else "Серия 1. Почти такой же бетон"
    if t > 0.45:
        text_center(d, W / 2, H * 0.62, sub, font(FONT_T, 66 * pop(t - 0.45)), (200, 40, 25))
    if t < 0.5:
        im = jolt(im, t, 16 * (1 - t / 0.5), 50)
    return im


def s06(t, S):
    return title(t, S.dur)


# ------------------------------------------------------------------ four hours earlier
def s07(t, S):
    fr, cam = bg_frame("L1b_gate.jpg", t, S.dur, (1360, 765, 1.0), (1380, 820, 1.18))
    walker(fr, cam, load("matvey.png", 1400), lerp(2300, 1450, clamp(t / S.dur)), 1500, 560, t, flip=True, stride=2.4)
    draw_slab(fr, cam, lerp(-700, 3600, t / S.dur), 560 + 30 * math.sin(t * 1.2))
    fr = big(fr, t, 0.1, "ЧЕТЫРЬМЯ ЧАСАМИ РАНЬШЕ", dur=2.0)
    fr = counter(fr, t, S.line_start("3N2") + LINES["3N2"]["dur"] - 1.9, 21)
    return cut(fr, S, t)


def s08(t, S):
    fr = duo(S, t, "L2.jpg", "matvey", "grig", z=1.4)
    fr = plate(fr, t, 0.5, "ГРИГОРЬИЧ, ПРОРАБ", "30 лет на стройке. Улыбнулся дважды", right=True)
    return cut(fr, S, t)


def s10(t, S):
    return cut(duo(S, t, "L2.jpg", "matvey", "grig", z=1.4, lv="skept" if t > S.line_start("3G3") + 1.6 and
                   not S.talking("MATVEY", t) else None), S, t)


def s12(t, S):
    """Boruzdin with two phones."""
    fr = solo(S, t, "L3.jpg", "boruzdin", x=0.5 + 0.02 * math.sin(t * 7), size=1120)
    fr = plate(fr, t, 0.35, "БОРУЗДИН, НАЧАЛЬНИК УЧАСТКА", "Спит стоя. По графику")
    return cut(jolt(fr, t, 4, 30), S, t)


def s13(t, S):
    b = S.line_start("3B2") + LINES["3B2"]["dur"] - 0.75
    cx, cy = BGK["L3.jpg"]
    fr, _ = bg_frame("L3.jpg", t, S.dur, (cx - 60, cy, 1.2), (cx, cy, 1.26), blur=8)
    k = clamp((t - b) / 0.55) ** 2
    head(fr, S, t, "matvey", 500, 980, var="skept" if t > b + 0.3 else None)
    if k < 1:
        head(fr, S, t, "boruzdin", 1420 + 1300 * k, 1000, ph=1.7, lean=-10 * k)
    return cut(fr, S, t)


def s14(t, S):
    cx, cy = BGK["L3.jpg"]
    fr, _ = bg_frame("L3.jpg", t, S.dur, (cx + 200, cy, 1.25), (cx + 260, cy, 1.36), blur=8)
    rise = ease(clamp((t - 0.2) / 1.0))
    head(fr, S, t, "aziz", W * 0.55, 1060, y=H + 40 + (1 - rise) * 620)
    fr = plate(fr, t, 1.3, "АЗИЗ, БАЙ", "Должность: незаменимый")
    return cut(fr, S, t)


def s19(t, S):
    """Offended face, then the call to Zhora."""
    a = S.line_start("3A5") - 0.15
    fr = solo(S, t, "L3.jpg", "aziz", "angry" if t < a else None, x=0.55, size=1200)
    if t < a:
        fr = apply_grade(fr, "cold", 0.6)
    return cut(fr, S, t)


# ------------------------------------------------------------------ the neighbour
def s20(t, S):
    fr, cam = bg_frame("L5.jpg", t, S.dur, (1700, 900, 1.35), (1750, 900, 1.6))
    walker(fr, cam, load("mert.png", 1400), 1520, 1170, 540, t, walking=False)
    return cut(fence_gap_mask(fr, t), S, t, vig=0.4)


def s21(t, S):
    fr = solo(S, t, "L5.jpg", "mert", x=0.52, size=1080)
    fr = fence_gap_mask(fr, t)
    if S.id == "S21":
        fr = plate(fr, t, 0.3, "МЕРТ, СОСЕД", "Опоздал один раз. В 2009-м")
    return cut(fr, S, t, vig=0.4)


# ------------------------------------------------------------------ the concrete
def s25(t, S):
    cx, cy = BGK["L6.jpg"]
    fr, _ = bg_frame("L6.jpg", t, S.dur, (cx + 300, cy + 60, 1.25), (cx + 240, cy + 60, 1.32), blur=6)
    head(fr, S, t, "grig", 900, 820, ph=2.2)
    head(fr, S, t, "matvey", 400, 960, var="skept" if t < S.line_start("3M9") - 0.1 and t > 1.6 else None)
    head(fr, S, t, "zhora", 1450, 1000, ph=1.0)
    note(fr, 1130 + 25 * math.sin(t * 7), 600 + 15 * math.cos(t * 7))
    fr = big(fr, t, 0.05, "И СНОВА БЕТОН", dur=1.5)
    fr = plate(fr, t, 0.5, "ЖОРА, ВОДИТЕЛЬ МИКСЕРА", "Ни разу не врал. Почти", right=True, y=840)
    return cut(fr, S, t)


def s29(t, S):
    fr = duo(S, t, "L6.jpg", "matvey", "grig", lv="skept")
    return cut(punch(fr, t, 0.5, 1.12), S, t)


def cone(t, S, after, sw, lid=None):
    a, _ = bg_frame("ins_cone_full.jpg", t, S.dur, (1360, 765, 1.15), (1360, 765, 1.25))
    if t < sw:
        return a
    b, _ = bg_frame(after, t, S.dur, (1360, 800, 1.1), (1360, 800, 1.2))
    fr = Image.blend(a, b, clamp((t - sw) / 0.14))
    return jolt(fr, t, 12 * max(0, 1 - (t - sw) / 0.4), 50)


def s30(t, S):
    return cut(cone(t, S, "ins_cone_collapsed.jpg", S.dur - 1.3), S, t)


def s32(t, S):
    fr, _ = bg_frame("ins_mug_spoon.jpg", t, S.dur, (1100, 850, 1.2), (1150, 900, 1.5))
    return cut(fr, S, t)


def panic(t, S):
    fr = solo(S, t, "L6.jpg", "zhora", "panic", x=0.5 + 0.03 * math.sin(t * 11), size=1180)
    return cut(jolt(fr, t, 12, 45), S, t)


def s39(t, S):
    fr = duo(S, t, "L6.jpg", "matvey", "zhora", rv="panic" if t > 1.8 else None, z=1.25)
    note(fr, lerp(700, 930, ease((t - 0.3) / 0.6)), 640, pen=True)
    return cut(fr, S, t)


def s40(t, S):
    fr = solo(S, t, "L6.jpg", "zhora", x=0.5, size=1240)
    d = ImageDraw.Draw(fr)
    for i, (dx, st) in enumerate(((190, 0.0), (-170, 0.7), (150, 1.6))):
        k = clamp((t - st) / 1.6)
        if 0 < k < 1:
            x, y, r = W / 2 + dx, 300 + 330 * k, 13
            d.polygon([(x - r * 0.8, y - 3), (x + r * 0.8, y - 3), (x, y - r * 2.4)], fill=(205, 230, 248))
            d.ellipse([x - r, y - r, x + r, y + r * 1.2], fill=(205, 230, 248))
    return cut(fr, S, t)


def s41(t, S):
    if t < 1.9:
        return cut(phone(t, S, amp=14), S, t)
    return cut(yard_truck(t, S, 1300, 4300, S.dur - 1.9, t0=2.0, col=(30, 28, 26)), S, t)


def s42(t, S):
    fr = yard_truck(t, S, 3900, 1400, 1.5, flip=True)
    return cut(big(fr, t, 0.1, "ЧЕРЕЗ 40 МИНУТ"), S, t)


def s43(t, S):
    return cut(cone(t, S, "ins_cone_holds.jpg", 0.9), S, t)


# ------------------------------------------------------------------ evening
def s45(t, S):
    k = clamp(t / S.dur)
    a, _ = bg_frame("L7.jpg", t, S.dur, (1360, 765, 1.05), (1360, 800, 1.2))
    b, _ = bg_frame("L7_pour.jpg", t, S.dur, (1360, 765, 1.05), (1360, 800, 1.2))
    fr = apply_grade(Image.blend(a, b, ease(t / 0.8)), "sunset", ease(k))
    flip = S.dur - 1.5
    fr = counter(fr, t, 0.5, 21 if t < flip else 20, word="ДЕНЬ" if t < flip else "ДНЕЙ", bump=flip)
    return cut(fr, S, t)


def s46(t, S):
    return cut(duo(S, t, "L7.jpg", "matvey", "grig", grade="sunset"), S, t)


def s47(t, S):
    """Boruzdin bursts in from the right."""
    cx, cy = BGK["L7.jpg"]
    fr, _ = bg_frame("L7.jpg", t, S.dur, (cx, cy, 1.2), (cx, cy, 1.26), "sunset", blur=8)
    head(fr, S, t, "matvey", 500, 980)
    head(fr, S, t, "boruzdin", 1420 + 1200 * (1 - pop(t, 0.35)), 1010, ph=1.7)
    return cut(fr, S, t)


def s48(t, S):
    fr = duo(S, t, "L9.jpg", "matvey", "grig", grade="dusk")
    return cut(jolt(fr, t, 14, 34) if t < 0.9 else fr, S, t)


def s49(t, S):
    a = S.dur * 0.42
    if t < a:
        img = graded_bg("L10.jpg", "night_blue")
        fr = render_bg(img, Cam(img.size, 765, lerp(1900, 650, ease(t / a)), 1.0))
    else:
        fr, _ = bg_frame("ins_truss_crack.jpg", t - a, S.dur - a, (1360, 765, 1.1), (1360, 765, 1.75),
                         grade="night_blue")
    fr = falling_specks(jolt(fr, t, 6, 30), t, n=90, seed=11, color=(150, 90, 50), speed=200, size=(2, 6))
    return cut(fr, S, t, vig=0.5)


def s50(t, S):
    return title(t, S.dur, end=True)


def seg(sid, lines, fn, dur=0.0, lead=0.1, gap=0.16, tail=0.22):
    return Seg(sid, dur, lines, fn, lead=lead, gap=gap, tail=tail)


SEGS = [
    seg("S01", ["3Z1"], s01, lead=0.7),
    seg("S02", ["3M1"], s02, lead=0.8, tail=0.5),
    seg("S03", ["3Z2"], solo_("L6.jpg", "zhora")),
    seg("S04", ["3A1"], s04, lead=0.5),
    seg("S05", ["3N1"], s05, lead=1.2, tail=0.3),
    seg("S06", [], s06, 1.9),
    seg("S07", ["3N2"], s07, lead=0.5, tail=0.8),
    seg("S08", ["3G1", "3M2"], s08, lead=0.3),
    seg("S09", ["3G2"], solo_("L2.jpg", "grig", pz=1.6), tail=0.4),
    seg("S10", ["3M3", "3G3", "3M4"], s10),
    seg("S11", ["3G4"], solo_("L2.jpg", "grig", pz=0.9), tail=1.1),
    seg("S12", ["3B1"], s12),
    seg("S13", ["3M5", "3B2"], s13, tail=0.5),
    seg("S14", ["3N3", "3A2"], s14, lead=0.5),
    seg("S15", ["3A3"], solo_("L3.jpg", "aziz", x=0.55, size=1200, dx=200)),
    seg("S16", ["3M6"], solo_("L3.jpg", "matvey", x=0.44)),
    seg("S17", ["3A4"], solo_("L3.jpg", "aziz", x=0.55, size=1240, dx=200)),
    seg("S18", ["3M7"], solo_("L3.jpg", "matvey", x=0.44, pz=1.4)),
    seg("S19", ["3A5"], s19, lead=1.1, tail=0.4),
    seg("S20", ["3N4"], s20),
    seg("S21", ["3T1"], s21, lead=0.3),
    seg("S22", ["3M8"], solo_("L4.jpg", "matvey", x=0.45)),
    seg("S23", ["3T2"], s21, lead=0.55, tail=0.3),
    seg("S24", [], solo_("L4.jpg", "matvey", "skept", x=0.45, size=1200), 1.2),
    seg("S25", ["3Z3", "3M9"], s25, lead=0.5),
    seg("S26", ["3Z4"], solo_("L6.jpg", "zhora"), lead=0.35),
    seg("S27", ["3M10"], solo_("L6.jpg", "matvey", x=0.45)),
    seg("S28", ["3Z5"], solo_("L6.jpg", "zhora", size=1220, pz=0.8)),
    seg("S29", [], s29, 1.3),
    seg("S30", ["3N5"], s30, tail=1.3),
    seg("S31", ["3G5"], solo_("L6.jpg", "grig", x=0.55), tail=0.9),
    seg("S32", ["3G6"], s32, lead=0.4, tail=0.5),
    seg("S33", ["3M11"], solo_("L6.jpg", "matvey", x=0.45, size=1180)),
    seg("S34", ["3Z6"], solo_("L6.jpg", "zhora"), lead=0.4, tail=0.3),
    seg("S35", [], solo_("L6.jpg", "matvey", "skept", x=0.45, size=1250), 1.0),
    seg("S36", ["3A6"], s04, lead=0.35),
    seg("S37", ["3M12"], solo_("L6.jpg", "matvey", x=0.45)),
    seg("S38", ["3Z7"], panic, tail=0.15),
    seg("S39", ["3M13"], s39, tail=0.4),
    seg("S40", ["3Z8"], s40, lead=0.5, tail=0.4),
    seg("S41", ["3A7"], s41, tail=0.8),
    seg("S42", [], s42, 2.1),
    seg("S43", [], s43, 1.9),
    seg("S44", ["3G7"], solo_("L6.jpg", "grig", "moved", x=0.55), tail=0.4),
    seg("S45", ["3N6"], s45, tail=0.7),
    seg("S46", ["3G8"], s46, tail=0.4),
    seg("S47", ["3B3", "3M14"], s47, lead=0.2),
    seg("S48", ["3B4"], solo_("L7.jpg", "boruzdin", size=1240, grade="sunset", pz=0.4), lead=0.45, tail=0.6),
    seg("S49", ["3M15", "3G9", "3M16"], s48, lead=1.3),
    seg("S50", ["3G10"], solo_("L9.jpg", "grig", x=0.55, grade="dusk"), tail=0.4),
    seg("S51", ["3B5"], s49, 4.6, lead=1.9, tail=0.5),
    seg("S52", ["3N7"], s50, lead=0.7, tail=1.3),
]
END = "S49"  # the closing music starts here

AMB = {
    "out": {"S07", "S20", "S21", "S22", "S23", "S24", "S49", "S50"},
    "room": {"S08", "S09", "S10", "S11", "S12", "S13", "S14", "S15", "S16", "S17", "S18", "S19",
             "S45", "S46", "S47", "S48", "S51"},
    "none": {"S06", "S52"},
}
_e = {s.id: s.dur for s in SEGS}
_b2 = next(s for s in SEGS if s.id == "S13")
# (shot, offset, file, start in file, length, gain, fade)
SFX = [
    ("S01", 0.0, "sfx_truck", 0.0, _e["S01"], 0.6, 0.2),
    ("S02", 0.0, "sfx_pour", 0.0, _e["S02"], 0.5, 0.2),
    ("S02", 0.1, "sfx_gurgle", 0.0, 2.5, 0.8, 0.05),
    ("S04", 0.0, "sfx_vibrate", 0.0, 0.5, 0.8, 0.05),
    ("S05", 0.5, "sfx_scratch", 0.0, 1.2, 0.8, 0.0),
    ("S06", 0.05, "sfx_hit", 0.0, 1.8, 0.9, 0.0),
    ("S07", 0.0, "sfx_crane", 0.0, 5.0, 0.4, 0.5),
    ("S11", _e["S11"] - 1.2, "sfx_pigeon", 0.0, 1.8, 0.7, 0.1),
    ("S13", _b2.line_start("3B2") + LINES["3B2"]["dur"] - 0.8, "sfx_whoosh", 0.0, 1.0, 0.7, 0.0),
    ("S20", 0.1, "sfx_click", 0.0, 0.48, 0.9, 0.0),
    ("S24", 0.0, "sfx_pigeon", 0.0, 1.2, 0.5, 0.1),
    ("S25", 0.0, "sfx_truck", 4.0, 2.0, 0.2, 0.5),
    ("S30", _e["S30"] - 1.3, "sfx_splat", 0.0, 1.3, 1.0, 0.0),
    ("S31", _e["S31"] - 0.95, "sfx_rimshot", 0.0, 1.8, 0.6, 0.0),
    ("S36", 0.0, "sfx_vibrate", 0.0, 0.35, 0.8, 0.05),
    ("S41", 1.9, "sfx_truck", 8.0, 3.0, 0.7, 0.4),
    ("S42", 0.0, "sfx_truck", 12.0, 2.1, 0.6, 0.3),
    ("S43", 0.9, "sfx_hit", 0.0, 1.0, 0.4, 0.0),
    ("S45", _e["S45"] - 1.5, "sfx_hit", 0.0, 1.2, 0.6, 0.0),
    ("S47", 0.0, "sfx_whoosh", 0.0, 1.0, 0.6, 0.0),
    ("S49", 0.0, "sfx_creak", 0.0, 5.0, 0.9, 0.3),
    ("S51", 0.0, "sfx_creak", 4.0, 5.0, 0.9, 0.3),
    ("S52", 0.0, "sfx_hit", 0.0, 1.8, 0.9, 0.0),
]
# music drops out for these (shot, from, to): silence sells the joke
MUTE = [("S05", 0.5, 1.1), ("S11", _e["S11"] - 1.2, _e["S11"]), ("S23", 0.0, _e["S23"]), ("S24", 0.0, 0.8),
        ("S29", 0.2, 1.3), ("S31", 0.0, _e["S31"]), ("S34", 0.0, _e["S34"]), ("S35", 0.0, 1.0),
        ("S40", 0.0, _e["S40"]), ("S48", 0.0, _e["S48"])]
LOUD = ["S01", "S06", "S42", "S43", "S45"]
