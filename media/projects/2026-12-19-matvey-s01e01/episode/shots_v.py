"""Vertical 9:16 (1080x1920) version of the v3 cut for TikTok / Shorts.

Same segments, lines and timings as shots3.py (so the audio mix is reused), re-staged for a phone:
solo shots are bigger, two-shots are stacked one above the other, captions are burnt in word by word.
"""
import os
os.environ["VERTICAL"] = "1"
import json
import math
from functools import lru_cache

import shots
import shots3 as s3
from shots3 import *  # noqa: F401,F403
from shots3 import SEGS, big as _big, cut, head, jolt, pop, punch, hazard, note

assert (W, H) == (1080, 1920)
shots.TRUCK_W = 960
VZ = 3.0          # a 16:9 background needs this extra zoom to fill a 9:16 frame
PLATE_Y = 235


def vbg(name, t, dur, a, b, grade=None, blur=0):
    """a, b = (cx, cy, zoom) with zoom 1.0 = almost the full background height."""
    f = lambda k: (k[0], k[1], k[2] * VZ * 1.055)
    return bg_frame(name, t, dur, f(a), f(b), grade, blur=blur)


def fit(text, size, maxw):
    f = font(FONT_T, size)
    w = f.getlength(text)
    return font(FONT_T, size * min(1, maxw / w))


def plate(fr, t, t0, name, joke, py=PLATE_Y):
    if t < t0:
        return fr
    f1, f2 = fit(name, 76, 880), fit(joke, 46, 880)
    d = ImageDraw.Draw(fr)
    w = int(max(f1.getlength(name), f2.getlength(joke))) + 80
    x, y = int(50 - (w + 60) * (1 - pop(t - t0))), py
    d.rectangle([x + 10, y + 10, x + w + 10, y + 206], fill=(0, 0, 0))
    d.rectangle([x, y, x + w, y + 196], fill=INK)
    hazard(d, (x, y, x + w, y + 22))
    d.text((x + 38, y + 70), name, font=f1, fill=YEL, anchor="lm")
    d.text((x + 38, y + 146), joke, font=f2, fill=(245, 245, 240), anchor="lm")
    return fr


def counter(fr, t, t0, days, **kw):
    return s3.counter(fr, t, t0, days, x=(W - 640) // 2, y=PLATE_Y, **kw)


def big(fr, t, t0, lines, dur=99, y=340, size=112):
    if not t0 <= t < t0 + dur:
        return fr
    d = ImageDraw.Draw(fr)
    for i, s in enumerate(lines):
        f = fit(s, size, 940)
        f = font(FONT_T, f.size * (0.6 + 0.4 * pop(t - t0)))
        text_center(d, W / 2, y + i * size * 1.15, s, f, YEL, stroke=12, stroke_fill=INK)
    return fr


# ------------------------------------------------------------------ staging
def solo(S, t, bg, who, var=None, size=1400, dx=0, grade=None, hx=0, y=H + 30, z=1.05, ph=0.0):
    cx, cy = BGK[bg]
    fr, _ = vbg(bg, t, S.dur, (cx + dx, cy, z), (cx + dx, cy, z + 0.08), grade, blur=10)
    head(fr, S, t, who, W / 2 + hx, size * (1 + 0.012 * t), var=var, ph=ph, y=y)
    return fr


PH = H // 2


def panel(S, t, bg, heads, grade=None, dx=0):
    """Half-height panel; heads = [(who, var, x, size, ph, extra kwargs)]."""
    img = blurred(bg, 8)
    cx, cy = BGK[bg]
    z = 1.35 + 0.05 * t / S.dur
    h = img.height / z
    w = h * W / PH
    x0 = clamp(cx + dx - w / 2, 0, img.width - w)
    y0 = clamp(cy - h / 2, 0, img.height - h)
    fr = img.transform((W, PH), Image.EXTENT, (x0, y0, x0 + w, y0 + h), Image.BILINEAR).convert("RGB")
    if grade:
        fr = apply_grade(fr, grade)
    for who, var, x, size, ph, kw in heads:
        kw = dict(kw)
        head(fr, S, t, who, x, size, var=var, ph=ph, y=kw.pop("y", PH + 40), **kw)
    return fr


def stack(top, bot):
    fr = Image.new("RGB", (W, H))
    fr.paste(top, (0, 0))
    fr.paste(bot, (0, PH))
    hazard(ImageDraw.Draw(fr), (0, PH - 9, W, PH + 9))
    return fr


def duo(S, t, bg, l, r, lv=None, rv=None, grade=None, rkw=None, rx=W / 2):
    # faces stay below the caption/top safe zone in the upper panel
    return stack(panel(S, t, bg, [(l, lv, W / 2, 900, 0.0, {"y": PH + 90})], grade, -350),
                 panel(S, t, bg, [(r, rv, rx, 960, 1.7, rkw or {})], grade, 350))


def solo_(bg, who, var=None, pz=None, **kw):
    def f(t, S):
        fr = solo(S, t, bg, who, var, **kw)
        return cut(punch(fr, t, S.placed[0][1] + pz) if pz is not None else fr, S, t)
    return f


# ------------------------------------------------------------------ shots
def yard(t, S, a, b, wd, flip=False, t0=0.0, col=(45, 42, 40)):
    fr, cam = vbg("L6.jpg", t, S.dur, (1360, 900, 1.0), (1360, 950, 1.1))
    f = lambda tt: lerp(a, b, ease(clamp((tt - t0) / wd)))
    truck(fr, cam, t, f(t), 1290, flip=flip)
    fr = smoke_puffs(fr, t, exhaust_src(cam, f, 1290, flip), 0, S.dur, rate=10, size=70,
                     drift=(110 if flip else -110, -150), color=col)
    return jolt(fr, t, 6 if t < t0 + wd else 2)


def s01(t, S):
    return cut(yard(t, S, 200, 1370, 1.1), S, t)


def s02(t, S):
    fr, _ = vbg("ins_pour_watery.jpg", t, S.dur, (1330, 765, 1.0), (1400, 850, 1.2))
    fr = falling_specks(fr, t, n=70, seed=8, color=(120, 116, 108), area=(W * 0.1, H * 0.45, W * 0.95, H),
                        speed=700, size=(4, 11), sway=10)
    return cut(jolt(fr, t, 3), S, t)


def phone(t, S, buzz=0.5, amp=5):
    fr, cam = vbg("ins_phone_hand.jpg", t, S.dur, (1360, 765, 1.0), (1370, 750, 1.07))
    d = ImageDraw.Draw(fr)
    (x0, y0), (x1, y1) = cam.to_screen(1240, 385), cam.to_screen(1580, 475)
    d.rounded_rectangle([x0, y0, x1, y1], 18, fill=(30, 44, 58))
    text_center(d, (x0 + x1) / 2, (y0 + y1) / 2, "Азиз (бай)", font(FONT_T, 50 * cam.s), (255, 255, 255))
    return jolt(fr, t, amp, 60) if t < buzz or amp > 8 else fr


def s04(t, S):
    return cut(phone(t, S), S, t)


def s05(t, S):
    fz = 0.55
    fr = solo(S, min(t, fz), "L6.jpg", "matvey", "skept")
    if t >= fz:
        g = np.asarray(fr).astype(np.float32).mean(2, keepdims=True)
        fr = Image.fromarray(np.clip(g * np.array([1.08, 0.98, 0.8]), 0, 255).astype(np.uint8))
        fr = punch(fr, t, fz, 1.1)
        if t < fz + 0.12:
            fr = Image.blend(fr, Image.new("RGB", fr.size, (255, 255, 255)), 0.6)
        fr = plate(fr, t, fz + 0.35, "МАТВЕЙ, ИНЖЕНЕР", "Стаж на объекте: 4 часа")
    return cut(fr, S, t)


def card(t, sub, y=0.60):
    im = Image.new("RGB", (W, H), YEL)
    d = ImageDraw.Draw(im)
    hazard(d, (0, 0, W, 110), 120)
    hazard(d, (0, H - 110, W, H), 120)
    k = 1 + 1.2 * (1 - clamp(t / 0.16))
    text_center(d, W / 2, H * 0.38, "МАТВЕЙ", font(FONT_T, 210 * k), INK)
    text_center(d, W / 2, H * 0.50, "СТРОИТ", font(FONT_T, 210 * k), INK)
    if t > 0.35:
        for i, s in enumerate(sub):
            f = fit(s, 84, 940)
            text_center(d, W / 2, H * y + i * 105, s, font(FONT_T, f.size * pop(t - 0.35)), (200, 40, 25))
    return jolt(im, t, 16 * (1 - t / 0.5), 50) if t < 0.5 else im


def s07(t, S):
    k = ease(t / S.dur)
    fr, cam = vbg("L1b_gate.jpg", t, S.dur, (1000, 765, 1.0), (1480, 800, 1.02))
    walker(fr, cam, load("matvey.png", 1400), lerp(1900, 1480, clamp(t / S.dur)), 1470, 520, t, flip=True, stride=2.4)
    draw_slab(fr, cam, lerp(300, 2700, t / S.dur), 600 + 25 * math.sin(t * 1.2))
    fr = big(fr, t, 0.1, ["ЧЕТЫРЬМЯ", "ЧАСАМИ РАНЬШЕ"], dur=2.0)
    return cut(counter(fr, t, S.line_start("3N2") + LINES["3N2"]["dur"] - 1.9, 21), S, t)


def s08(t, S):
    fr = duo(S, t, "L2.jpg", "matvey", "grig")
    d_ = plate(fr, t, 0.5, "ГРИГОРЬИЧ, ПРОРАБ", "30 лет на стройке. Улыбнулся дважды", py=1575)
    return cut(d_, S, t)


def s10(t, S):
    sk = t > S.line_start("3G3") + 1.6 and not S.talking("MATVEY", t)
    return cut(duo(S, t, "L2.jpg", "matvey", "grig", lv="skept" if sk else None), S, t)


def s12(t, S):
    fr = solo(S, t, "L3.jpg", "boruzdin", hx=30 * math.sin(t * 7), size=1380)
    fr = plate(fr, t, 0.35, "БОРУЗДИН, НАЧАЛЬНИК УЧАСТКА", "Спит стоя. По графику")
    return cut(jolt(fr, t, 4, 30), S, t)


def s13(t, S):
    b = S.line_start("3B2") + LINES["3B2"]["dur"] - 0.75
    k = clamp((t - b) / 0.55) ** 2
    return cut(duo(S, t, "L3.jpg", "matvey", "boruzdin", lv="skept" if t > b + 0.3 else None,
                   rx=W / 2 + 1300 * k, rkw={"lean": -10 * k}), S, t)


def s14(t, S):
    rise = ease(clamp((t - 0.2) / 1.0))
    fr = solo(S, t, "L3.jpg", "aziz", dx=230, y=H + 30 + (1 - rise) * 800)
    return cut(plate(fr, t, 1.3, "АЗИЗ, БАЙ", "Должность: незаменимый"), S, t)


def s19(t, S):
    a = S.line_start("3A5") - 0.15
    fr = solo(S, t, "L3.jpg", "aziz", "angry" if t < a else None, dx=200, size=1480)
    return cut(apply_grade(fr, "cold", 0.6) if t < a else fr, S, t)


def fence(fr, t):
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    s = 12 * math.sin(t * 0.8)
    d.rectangle([0, 0, 105 + s, H], fill=255)
    d.rectangle([W - 105 + s, 0, W, H], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(26))
    boards = Image.new("RGB", (W, H), (48, 40, 32))
    fr.paste(boards, (0, 0), m)
    return fr


def s20(t, S):
    fr, cam = vbg("L5.jpg", t, S.dur, (1700, 850, 1.0), (1640, 850, 1.2))
    walker(fr, cam, load("mert.png", 1400), 1520, 1200, 620, t, walking=False)
    return cut(fence(fr, t), S, t)


def s21(t, S):
    fr = fence(solo(S, t, "L5.jpg", "mert", size=1340), t)
    if S.id == "S21":
        fr = plate(fr, t, 0.3, "МЕРТ, СОСЕД", "Опоздал один раз. В 2009-м")
    return cut(fr, S, t)


def s25(t, S):
    sk = "skept" if 1.6 < t < S.line_start("3M9") - 0.1 else None
    top = panel(S, t, "L6.jpg", [("grig", None, 790, 720, 2.2, {}), ("matvey", sk, 330, 840, 0.0, {"y": PH + 60})], dx=-250)
    bot = panel(S, t, "L6.jpg", [("zhora", None, W / 2 + 60, 960, 1.0, {})], dx=350)
    note(bot, 110 + 25 * math.sin(t * 7), 560 + 15 * math.cos(t * 7))
    fr = stack(top, bot)
    if t < 1.5:
        fr = big(fr, t, 0.05, ["И СНОВА БЕТОН"], y=1660)
    return cut(plate(fr, t, 1.5, "ЖОРА, ВОДИТЕЛЬ МИКСЕРА", "Ни разу не врал. Почти", py=1575), S, t)


def s29(t, S):
    return cut(duo(S, t, "L6.jpg", "matvey", "grig", lv="skept"), S, t)


def cone(t, S, after, sw, cx):
    a, _ = vbg("ins_cone_full.jpg", t, S.dur, (1360, 765, 1.0), (1360, 765, 1.12))
    if t < sw:
        return a
    b, _ = vbg(after, t, S.dur, (cx, 800, 1.0), (cx, 800, 1.06))
    return jolt(Image.blend(a, b, clamp((t - sw) / 0.14)), t, 12 * max(0, 1 - (t - sw) / 0.4), 50)


def s30(t, S):
    return cut(cone(t, S, "ins_cone_collapsed.jpg", S.dur - 1.3, 1180), S, t)


def s43(t, S):
    return cut(cone(t, S, "ins_cone_holds.jpg", 0.9, 1360), S, t)


def s32(t, S):
    fr, _ = vbg("ins_mug_spoon.jpg", t, S.dur, (1130, 765, 1.0), (1100, 850, 1.2))
    return cut(fr, S, t)


def panic(t, S):
    return cut(jolt(solo(S, t, "L6.jpg", "zhora", "panic", hx=30 * math.sin(t * 11)), t, 12, 45), S, t)


def s39(t, S):
    fr = duo(S, t, "L6.jpg", "matvey", "zhora", rv="panic" if t > 1.8 else None)
    note(fr, 800, lerp(620, 1120, ease((t - 0.3) / 0.6)), pen=True)
    return cut(fr, S, t)


def s40(t, S):
    fr = solo(S, t, "L6.jpg", "zhora", size=1440)
    d = ImageDraw.Draw(fr)
    for dx, st in ((250, 0.0), (-215, 0.7), (190, 1.6)):
        k = clamp((t - st) / 1.6)
        if 0 < k < 1:
            x, y, r = W / 2 + dx, 860 + 330 * k, 17
            d.polygon([(x - r * 0.8, y - 3), (x + r * 0.8, y - 3), (x, y - r * 2.4)], fill=(205, 230, 248))
            d.ellipse([x - r, y - r, x + r, y + r * 1.2], fill=(205, 230, 248))
    return cut(fr, S, t)


def s41(t, S):
    if t < 1.9:
        return cut(phone(t, S, amp=14), S, t)
    return cut(yard(t, S, 1370, 3000, S.dur - 1.9, t0=2.0, col=(30, 28, 26)), S, t)


def s42(t, S):
    return cut(big(yard(t, S, 2500, 1370, 1.3, flip=True), t, 0.1, ["ЧЕРЕЗ", "40 МИНУТ"]), S, t)


def s45(t, S):
    a, _ = vbg("L7.jpg", t, S.dur, (1000, 765, 1.0), (1450, 765, 1.02))
    b, _ = vbg("L7_pour.jpg", t, S.dur, (1000, 765, 1.0), (1450, 765, 1.02))
    fr = apply_grade(Image.blend(a, b, ease(t / 0.8)), "sunset", ease(t / S.dur))
    fl = S.dur - 1.5
    return cut(counter(fr, t, 0.5, 21 if t < fl else 20, word="ДЕНЬ" if t < fl else "ДНЕЙ", bump=fl), S, t)


def s46(t, S):
    return cut(duo(S, t, "L7.jpg", "matvey", "grig", grade="sunset"), S, t)


def s47(t, S):
    return cut(duo(S, t, "L7.jpg", "matvey", "boruzdin", grade="sunset", rx=W / 2 + 1200 * (1 - pop(t, 0.35))), S, t)


def s49(t, S):
    fr = duo(S, t, "L9.jpg", "matvey", "grig", grade="dusk")
    return cut(jolt(fr, t, 14, 34) if t < 0.9 else fr, S, t)


def s51(t, S):
    a = S.dur * 0.42
    if t < a:
        img = graded_bg("L10.jpg", "night_blue")
        fr = render_bg(img, Cam(img.size, img.width / 2, lerp(img.height * .75, img.height * .3, ease(t / a)), 1.3))
    else:
        fr, _ = vbg("ins_truss_crack.jpg", t - a, S.dur - a, (1450, 765, 1.0), (1450, 765, 1.5), "night_blue")
    fr = falling_specks(jolt(fr, t, 6, 30), t, n=90, seed=11, color=(150, 90, 50), speed=240, size=(3, 8))
    return cut(fr, S, t, vig=0.4)


FN = {
    "S01": s01, "S02": s02, "S03": solo_("L6.jpg", "zhora"), "S04": s04, "S05": s05,
    "S06": lambda t, S: card(t, ["Серия 1", "Почти такой же бетон"], 0.62), "S07": s07, "S08": s08,
    "S09": solo_("L2.jpg", "grig", pz=1.6), "S10": s10, "S11": solo_("L2.jpg", "grig", pz=0.9), "S12": s12,
    "S13": s13, "S14": s14, "S15": solo_("L3.jpg", "aziz", dx=200, size=1460), "S16": solo_("L3.jpg", "matvey"),
    "S17": solo_("L3.jpg", "aziz", dx=200, size=1500), "S18": solo_("L3.jpg", "matvey", pz=1.4), "S19": s19,
    "S20": s20, "S21": s21, "S22": solo_("L4.jpg", "matvey"), "S23": s21,
    "S24": solo_("L4.jpg", "matvey", "skept", size=1480), "S25": s25, "S26": solo_("L6.jpg", "zhora"),
    "S27": solo_("L6.jpg", "matvey"), "S28": solo_("L6.jpg", "zhora", size=1450, pz=0.8), "S29": s29, "S30": s30,
    "S31": solo_("L6.jpg", "grig"), "S32": s32, "S33": solo_("L6.jpg", "matvey", size=1440),
    "S34": solo_("L6.jpg", "zhora"), "S35": solo_("L6.jpg", "matvey", "skept", size=1520), "S36": s04,
    "S37": solo_("L6.jpg", "matvey"), "S38": panic, "S39": s39, "S40": s40, "S41": s41, "S42": s42, "S43": s43,
    "S44": solo_("L6.jpg", "grig", "moved"), "S45": s45, "S46": s46, "S47": s47,
    "S48": solo_("L7.jpg", "boruzdin", size=1450, grade="sunset", pz=0.4), "S49": s49,
    "S50": solo_("L9.jpg", "grig", grade="dusk"), "S51": s51,
    "S52": lambda t, S: card(t, ["Продолжение следует.", "Если крыша позволит"], 0.62),
}
STACKED = {"S08", "S10", "S13", "S25", "S29", "S39", "S46", "S47", "S49"}

# ------------------------------------------------------------------ captions
WHO = {"Xenia": "N", "Vishnevski": "M", "Alexei": "G", "Miron": "A", "Joker": "Z", "Anton": "B", "Amin": "T"}


def _words():
    out = {}
    d = json.load(open(os.path.join(ROOT, "assets", "audio", "tts_status_v3.json")))
    for m in d["media"]:
        c = [v for k, v in WHO.items() if m["voice"]["name"].startswith(k)][0]
        i = 0
        for n, txt in enumerate([x for x in m["prompt"].split("\n\n") if x.strip()], 1):
            k = len(txt.split())
            ws, i, real, depth = m["words"][i:i + k], i + k, [], 0
            for x in ws:
                if x["text"].startswith("["):
                    depth = 1
                if not depth:
                    real.append(x)
                if x["text"].endswith("]"):
                    depth = 0
            lid = f"3{c}{n}"
            st = real[0]["start"] - 0.05
            q = LINES[lid]["dur"] / (real[-1]["end"] + 0.12 - st)
            chunks, cur = [], []
            for x in real:
                if x["text"] == "—":
                    if cur:
                        cur[-1][0] += " —"
                    continue
                cur.append([x["text"], (x["start"] - st) * q])
                s = " ".join(w for w, _ in cur)
                if len(s) >= 15 or len(cur) == 3 or x["text"][-1] in ".!?…:":
                    chunks.append(cur)
                    cur = []
            if cur:
                chunks.append(cur)
            out[lid] = chunks
    return out


WORDS = _words()


def captions(fr, S, t):
    for lid, st in S.placed:
        if not st <= t < st + LINES[lid]["dur"] + 0.12:
            continue
        tt = t - st
        ch = [c for c in WORDS[lid] if c[0][1] <= tt + 0.04]
        if not ch:
            return fr
        ch = ch[-1]
        s = " ".join(w for w, _ in ch)
        f = fit(s, 92, 900)
        d = ImageDraw.Draw(fr)
        x = (W - f.getlength(s)) / 2
        y = PH if S.id in STACKED else 1440
        for w, ws in ch:
            on = ws <= tt + 0.04
            d.text((x, y), w, font=f, anchor="lm", fill=YEL if on else (255, 255, 255), stroke_width=11,
                   stroke_fill=INK)
            x += f.getlength(w + " ")
        return fr
    return fr


# ------------------------------------------------------------------ parts
PARTS = [
    {"n": 1, "ids": ("S01", "S13"), "hook": None, "end": ["Дальше — часть 2:", "сделка с баем"]},
    {"n": 2, "ids": ("S14", "S32"), "hook": ["БАЙ ДЕЛАЕТ", "ПРЕДЛОЖЕНИЕ"], "end": ["Дальше — часть 3:", "подпишет или нет?"]},
    {"n": 3, "ids": ("S33", "S52"), "hook": ["ПОДПИШЕТ", "ИЛИ НЕТ?"], "end": None},
]
_ix = {s.id: i for i, s in enumerate(SEGS)}
for p in PARTS:
    p["segs"] = SEGS[_ix[p["ids"][0]]:_ix[p["ids"][1]] + 1]
PART_OF = {s.id: p for p in PARTS for s in p["segs"]}


def badge(fr, n):
    d = ImageDraw.Draw(fr)
    s, f = f"Матвей строит  {n}/3", font(FONT_T, 38)
    w = f.getlength(s) + 48
    d.rounded_rectangle([50, 150, 50 + w, 212], 16, fill=INK)
    d.text((74, 181), s, font=f, fill=YEL, anchor="lm")
    return fr


def frame(S, t):
    p = PART_OF[S.id]
    fr = FN[S.id](t, S).convert("RGB")
    if S.id in ("S06", "S52"):
        return fr
    if p["hook"] and S.id == p["ids"][0]:
        fr = big(fr, t, 0.0, p["hook"], dur=1.3 if p["n"] == 2 else 2.4)
    return captions(badge(fr, p["n"]), S, t)
