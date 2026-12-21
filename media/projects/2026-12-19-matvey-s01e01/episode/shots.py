"""Shot list for episode 1: every segment is (id, min_dur, lines, render_fn, opts)."""
import json
import math
import os

from lib import *  # noqa: F401,F403

LINES = json.load(open(os.path.join(WORK, "lines.json")))
SCRIPT = json.load(open(os.path.join(ROOT, "script.json")))
PHONE = {l["id"] for l in SCRIPT["lines"] if l.get("phone_filter")}
SPK = {"BORUZDIN": "boruzdin", "MATVEY": "matvey", "GRIG": "grig", "AZIZ": "aziz", "MERT": "mert", "ZHORA": "zhora"}
BG = (2720, 1530)


class Seg:
    def __init__(self, sid, dur, lines, fn, lead=0.35, gap=0.3, tail=0.55, at=None):
        self.id, self.fn = sid, fn
        self.placed = []  # (line_id, start)
        t = lead
        at = at or {}
        for lid in lines:
            t = at.get(lid, t)
            self.placed.append((lid, t))
            t += LINES[lid]["dur"] + gap
        end = (self.placed[-1][1] + LINES[self.placed[-1][0]]["dur"] + tail) if lines else 0
        self.dur = max(dur, end)

    def line_start(self, lid):
        return dict(self.placed)[lid]

    def level(self, speaker, t):
        """Mouth level for an on-screen speaker at segment time t."""
        for lid, st in self.placed:
            if LINES[lid]["speaker"] != speaker or lid in PHONE:
                continue
            if st <= t < st + LINES[lid]["dur"]:
                env = line_env(lid)
                i = int((t - st) * FPS)
                return int(env[i]) if i < len(env) else 0
        return 0

    def talking(self, speaker, t):
        for lid, st in self.placed:
            if LINES[lid]["speaker"] == speaker and lid not in PHONE and st - 0.1 <= t < st + LINES[lid]["dur"] + 0.1:
                return True
        return False


# ------------------------------------------------------------------ building blocks
def mcu(frame, S, t, name, x, size, flip=False, y_bottom=H + 20, phase=0.0, alpha=1.0, mouth=None):
    """Talking head: chest-up cutout standing on the bottom edge."""
    spk = name.upper()
    lv = S.level(spk, t) if mouth is None else mouth
    img = mcu_states(name)[lv]
    breathe = 1 + 0.006 * math.sin(t * 1.9 + phase)
    talk = S.talking(spk, t)
    bob = (lv * 2.5 if talk else 0) + 3 * math.sin(t * 1.3 + phase)
    paste_sprite(frame, img, x, y_bottom + bob, size * breathe, anchor="bottom", flip=flip, alpha=alpha)


def bg_frame(name, t, dur, k0, k1, grade=None, blur=0):
    if blur:
        img = blurred(name, blur)
        if grade:
            img = apply_grade(img.convert("RGB"), grade)
    elif grade:
        img = graded_bg(name, grade)
    else:
        img = load(name)
    cam = cam_at(img.size, k0, k1, t / dur)
    return render_bg(img, cam), cam


def walker(frame, cam, spr, wx, wy, wh, t, flip=False, walking=True, stride=1.9):
    bob = abs(math.sin(math.pi * t * stride)) * wh * 0.012 if walking else 0
    sx, sy = cam.to_screen(wx, wy)
    h = wh * cam.s
    shadow_ellipse(frame, sx, sy - 4, h * 0.32, alpha=80)
    squash = 1 - (0.006 if walking and math.sin(math.pi * t * stride * 2) > 0.6 else 0)
    paste_sprite(frame, spr, sx, sy - bob * cam.s, h * squash, flip=flip)


def two_shot(S, t, bgname, left, right, k0=(1360, 760, 1.15), k1=(1360, 760, 1.22), grade=None, size=980,
             blur=9, lx=520, rx=1400, flip_l=False, flip_r=False):
    fr, _ = bg_frame(bgname, t, S.dur, k0, k1, grade, blur=blur)
    # speaker slightly bigger and in front
    order = [(left, lx, flip_l, 0.0), (right, rx, flip_r, 1.7)]
    for name, x, fl, ph in order:
        if name:
            emph = 1.0 + (0.02 if S.talking(name.upper(), t) else 0)
            mcu(fr, S, t, name, x, size * emph, flip=fl, phase=ph)
    return fr


def close_up(S, t, bgname, name, x=W * 0.5, size=1180, k0=(1360, 700, 1.3), k1=(1360, 700, 1.42), grade=None,
             blur=12, flip=False, push=(1.0, 1.06)):
    fr, _ = bg_frame(bgname, t, S.dur, k0, k1, grade, blur=blur)
    z = lerp(push[0], push[1], ease(t / S.dur))
    mcu(fr, S, t, name, x, size * z, flip=flip, y_bottom=H + 20 + (z - 1) * 600)
    return fr


def finish(fr, t, S, fin=0.25, fout=0.25, vig=0.3, grade=None):
    if grade:
        fr = apply_grade(fr, grade)
    fr = vignette(fr, vig)
    k = min(clamp(t / fin) if fin else 1, clamp((S.dur - t) / fout) if fout else 1)
    return fade(fr, k)


# ------------------------------------------------------------------ shots
def k01(t, S):
    k0, k1 = (900, 900, 1.25), (1500, 900, 1.25)
    fr, cam = bg_frame("L1.jpg", t, S.dur, k0, k1)
    wx = lerp(500, 1900, t / S.dur)
    walker(fr, cam, load("matvey.png", 1400), wx, 1470, 1000, t)
    return finish(fr, t, S, fin=0.6, fout=0)


def k02(t, S):
    fr, _ = bg_frame("L8_kid_stack.jpg", t, S.dur, (1360, 765, 1.0), (1500, 800, 1.18), grade="memory")
    fr = light_glow(fr, 0.45)
    return finish(fr, t, S, fin=0.5, fout=0.4, vig=0.5)


def draw_slab(fr, cam, wx, wy):
    """Concrete slab hanging on crane cables (world coords of L1b)."""
    d = ImageDraw.Draw(fr)
    sw, sh, depth = 1000, 110, 80
    x0, y0 = cam.to_screen(wx - sw / 2, wy)
    x1, y1 = cam.to_screen(wx + sw / 2, wy + sh)
    dd = depth * cam.s
    hx, hy = cam.to_screen(wx, wy - 420)
    for cx in (x0 + 30, x1 - 30):
        d.line([(hx, -50), (hx, hy)], fill=(40, 38, 36), width=max(2, int(6 * cam.s)))
        d.line([(hx, hy), (cx, y0 - dd * 0.4)], fill=(50, 48, 46), width=max(2, int(4 * cam.s)))
    d.polygon([(x0, y0), (x0 + dd, y0 - dd * 0.4), (x1 + dd, y0 - dd * 0.4), (x1, y0)], fill=(168, 164, 156))
    d.polygon([(x1, y0), (x1 + dd, y0 - dd * 0.4), (x1 + dd, y1 - dd * 0.4), (x1, y1)], fill=(110, 106, 100))
    d.rectangle([x0, y0, x1, y1], fill=(140, 136, 128))
    for i in range(1, 8):
        xx = lerp(x0, x1, i / 8)
        d.line([(xx, y0 + 4), (xx, y1 - 4)], fill=(124, 120, 114), width=2)
    d.ellipse([hx - 14 * cam.s, hy - 20 * cam.s, hx + 14 * cam.s, hy + 10 * cam.s], fill=(200, 150, 30))


def k03(t, S):
    fr, cam = bg_frame("L1b_gate.jpg", t, S.dur, (1360, 765, 1.0), (1380, 820, 1.18))
    wx = lerp(2300, 1500, ease(t / S.dur))
    walker(fr, cam, load("matvey.png", 1400), wx, 1500, 560, t, flip=True)
    # slab glides over him; brief shadow pass on the ground
    sx = lerp(-700, 3400, t / S.dur)
    draw_slab(fr, cam, sx, 560 + 30 * math.sin(t * 1.2))
    # he glances up as it passes overhead -> tiny pause handled by easing
    return finish(fr, t, S, fin=0.2, fout=0.2)


def k04(t, S):
    fr, _ = bg_frame("L1b_gate.jpg", t, S.dur, (1120, 660, 1.9), (1150, 620, 2.05))
    mcu(fr, S, t, "matvey", 470, 900, y_bottom=H + 30)
    return finish(fr, t, S)


def k05(t, S):
    # door -> pan to the red schedule
    fr, cam = bg_frame("L2.jpg", t, S.dur, (900, 800, 1.35), (2100, 650, 1.6))
    wx = lerp(250, 780, ease(t / (S.dur * 0.6)))
    walker(fr, cam, load("matvey.png", 1400), wx, 1500, 1000, t, walking=t < S.dur * 0.6)
    return finish(fr, t, S)


def k06(t, S):
    return finish(two_shot(S, t, "L2.jpg", "matvey", "grig", k0=(1500, 700, 1.15), k1=(1500, 720, 1.22)), t, S)


def k07(t, S):
    fr = two_shot(S, t, "L2.jpg", "matvey", "grig", k0=(1700, 700, 1.25), k1=(1600, 720, 1.3))
    # rolled schedule handed over at the end (simple white roll sliding from right to left)
    st = S.line_start("G3") + 1.5
    if t > st:
        k = ease((t - st) / 1.0)
        d = ImageDraw.Draw(fr)
        x = lerp(1350, 900, k)
        d.rounded_rectangle([x - 150, 820, x + 150, 868], radius=24, fill=(238, 232, 218), outline=(150, 140, 120),
                            width=3)
        d.line([(x - 60, 822), (x - 60, 866)], fill=(200, 60, 50), width=5)
    return finish(fr, t, S)


def k08(t, S):
    """Boruzdin, phone in hand, introduces Aziz and rushes out to the right."""
    fr, _ = bg_frame("L3.jpg", t, S.dur, (1300, 800, 1.2), (1350, 800, 1.28), blur=9)
    mcu(fr, S, t, "matvey", 480, 980)
    out = S.line_start("B1") + 7.6  # "[into the phone] Да! Иду, иду!"
    k = ease(clamp((t - out) / 1.6))
    jitter = 6 * math.sin(t * 9) if S.talking("BORUZDIN", t) else 0  # fidgety, in a hurry
    emph = 1.0 + (0.02 if S.talking("BORUZDIN", t) else 0)
    mcu(fr, S, t, "boruzdin", 1420 + jitter + k * 1100, 1000 * emph, phase=1.7)
    return finish(fr, t, S)


def k08a(t, S):
    """Door closed behind the chief: Aziz rises from the armchair as if it were his own."""
    fr, _ = bg_frame("L3.jpg", t, S.dur, (1400, 800, 1.22), (1450, 800, 1.3), blur=9)
    mcu(fr, S, t, "matvey", 480, 980)
    rise = ease(clamp((t - 1.0) / 2.2))
    emph = 1.0 + (0.02 if S.talking("AZIZ", t) else 0)
    mcu(fr, S, t, "aziz", 1420, 980 * emph, y_bottom=H + 20 + (1 - rise) * 260, phase=1.7)
    return finish(fr, t, S)


def k09(t, S):
    fr = two_shot(S, t, "L3.jpg", "matvey", "aziz", k0=(1500, 800, 1.3), k1=(1500, 820, 1.35), lx=500, rx=1400)
    return finish(fr, t, S)


def k10(t, S):
    return finish(close_up(S, t, "L3.jpg", "aziz", x=W * 0.56, k0=(1900, 700, 1.4), k1=(1900, 700, 1.5),
                           push=(1.0, 1.12)), t, S)


def k11(t, S):
    return finish(close_up(S, t, "L3.jpg", "matvey", x=W * 0.42, k0=(900, 700, 1.4), k1=(900, 700, 1.45)), t, S)


def k12(t, S):
    fr = close_up(S, t, "L3.jpg", "aziz", x=W * 0.56, k0=(1900, 700, 1.4), k1=(1900, 700, 1.5), push=(1.12, 1.25))
    cold = math.sin(clamp(t / S.dur) * math.pi)  # eyes go cold, then smile back
    fr = apply_grade(fr, "cold", cold * 0.8)
    return finish(fr, t, S, fin=0, fout=0, vig=0.45 + 0.2 * cold)


def k13(t, S):
    a3 = S.line_start("A3") - 0.25
    if t < a3:
        fr, cam = bg_frame("L3.jpg", t, a3, (1360, 800, 1.05), (1200, 800, 1.1))
        wx = lerp(1500, -300, ease(t / a3))
        walker(fr, cam, load("matvey.png", 1400), wx, 1480, 1100, t, flip=True)
        return finish(fr, t, S, fout=0)
    tt = t - a3
    fr, _ = bg_frame("L3.jpg", tt, S.dur - a3, (1900, 700, 1.4), (1900, 700, 1.45), blur=12)
    mcu(fr, S, t, "aziz", W * 0.56, 1150)
    return finish(fr, t, S, fin=0)


def k14(t, S):
    fr, cam = bg_frame("L4.jpg", t, S.dur, (700, 800, 1.3), (1400, 820, 1.35))
    wx = lerp(300, 1350, ease(t / (S.dur * 0.85)))
    walker(fr, cam, load("matvey.png", 1400), wx, 1440, 950, t, walking=t < S.dur * 0.85)
    return finish(fr, t, S)


def fence_gap_mask(fr, t, wiggle=0.0):
    """POV through a gap in the fence: dark blurred boards at both sides."""
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    lx = 470 + 20 * math.sin(t * 0.8) + wiggle
    rx = W - 470 + 20 * math.sin(t * 0.8) + wiggle
    d.rectangle([0, 0, lx, H], fill=255)
    d.rectangle([rx, 0, W, H], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(40))
    boards = Image.new("RGB", (W, H), (48, 40, 32))
    bd = ImageDraw.Draw(boards)
    for x in range(0, W, 90):
        bd.line([(x, 0), (x, H)], fill=(30, 24, 18), width=6)
    fr.paste(boards, (0, 0), m)
    return fr


def k15(t, S):
    fr, cam = bg_frame("L5.jpg", t, S.dur, (1700, 900, 1.45), (1750, 880, 1.6))
    walker(fr, cam, load("mert.png", 1400), 1520, 1170, 540, t, walking=False)
    # stopwatch click flash
    if 0.8 < t < 1.0:
        fr = Image.blend(fr, Image.new("RGB", fr.size, (255, 255, 255)), 0.15)
    fr = fence_gap_mask(fr, t)
    return finish(fr, t, S, vig=0.5)


def k16(t, S):
    fr, _ = bg_frame("L5.jpg", t, S.dur, (1500, 800, 1.5), (1500, 800, 1.55), blur=10)
    z = lerp(0.85, 1.0, ease(t / 1.2))  # walks closer
    mcu(fr, S, t, "mert", W * 0.52, 1150 * z)
    fr = fence_gap_mask(fr, t)
    return finish(fr, t, S, vig=0.5)


def k17(t, S):
    return finish(close_up(S, t, "L4.jpg", "matvey", x=W * 0.42, k0=(1500, 700, 1.4), k1=(1500, 700, 1.45)), t, S)


TRUCK_W = 1500


def truck(fr, cam, t, wx, wy, flip=False, smoke_t=None, moving=True):
    spr = load("truck.png", 1600)
    h = TRUCK_W * spr.height / spr.width
    jig = (math.sin(t * 31) * 3 + math.sin(t * 17) * 2) if moving else math.sin(t * 25) * 1.2
    sx, sy = cam.to_screen(wx, wy)
    shadow_ellipse(fr, sx, sy - 8, TRUCK_W * cam.s * 0.75, alpha=110)
    paste_sprite(fr, spr, sx, sy + jig, h * cam.s, flip=flip)


def exhaust_src(cam, wx_fn, wy, flip):
    def f(tt):
        wx = wx_fn(tt)
        # exhaust near the rear (left end when facing right)
        ex = wx - TRUCK_W * 0.48 if not flip else wx + TRUCK_W * 0.48
        return cam.to_screen(ex, wy - 230)
    return f


def k18(t, S):
    fr, cam = bg_frame("L6.jpg", t, S.dur, (1360, 900, 1.15), (1360, 900, 1.2))
    wxf = lambda tt: lerp(-900, 1300, ease(clamp(tt / (S.dur * 0.9))))
    truck(fr, cam, t, wxf(t), 1330)
    fr = smoke_puffs(fr, t, exhaust_src(cam, wxf, 1330, False), 0, S.dur, rate=8, size=50, drift=(-90, -120))
    sx, sy = shake(t, 4)
    fr = fr.transform(fr.size, Image.AFFINE, (1, 0, sx, 0, 1, sy), Image.BILINEAR)
    return finish(fr, t, S, fin=0.15)


def k19(t, S):
    fr, cam = bg_frame("L6.jpg", t, S.dur, (1800, 900, 1.3), (1700, 900, 1.36), blur=7)
    mcu(fr, S, t, "grig", 860, 820, phase=2.2)
    mcu(fr, S, t, "matvey", 380, 960)
    # Zhora waves a delivery note
    mcu(fr, S, t, "zhora", 1430, 1020 * (1 + 0.01 * math.sin(t * 5)), phase=1.0)
    d = ImageDraw.Draw(fr)
    nx, ny = 1180 + 25 * math.sin(t * 6), 640 + 15 * math.cos(t * 6)
    d.polygon([(nx, ny), (nx + 120, ny - 18), (nx + 132, ny + 120), (nx + 8, ny + 136)], fill=(240, 236, 222),
              outline=(150, 140, 120))
    for i in range(4):
        d.line([(nx + 20, ny + 25 + i * 24), (nx + 110, ny + 12 + i * 24)], fill=(90, 90, 120), width=3)
    return finish(fr, t, S)


def k20(t, S):
    fr, _ = bg_frame("ins_pour_watery.jpg", t, S.dur, (1360, 765, 1.05), (1500, 900, 1.22))
    # shimmer: displace a band around the stream
    a = np.asarray(fr)
    rows = np.arange(H)
    off = (np.sin(rows / 18 + t * 9) * 3).astype(int)
    band = slice(int(W * 0.38), int(W * 0.62))
    sub = a[:, band].copy()
    for r in range(0, H, 2):
        sub[r] = np.roll(sub[r], off[r], axis=0)
    a = a.copy()
    a[:, band] = sub
    fr = Image.fromarray(a)
    fr = falling_specks(fr, t, n=40, seed=8, color=(120, 116, 108), area=(W * 0.4, H * 0.45, W * 0.62, H),
                        speed=520, size=(3, 7), sway=8)
    st = 1.2
    k = clamp((t - st) / 0.7)
    fr = overlay_sign(fr, ["вода + бетон", "= слабо!"], k, t - st)
    return finish(fr, t, S)


def k21(t, S):
    return finish(close_up(S, t, "L6.jpg", "matvey", x=W * 0.42, k0=(1400, 800, 1.4), k1=(1400, 800, 1.45)), t, S)


def k22(t, S):
    sw = 2.2  # cone lifted -> collapses
    if t < sw:
        fr, _ = bg_frame("ins_cone_full.jpg", t, S.dur, (1360, 765, 1.15), (1360, 765, 1.2))
    else:
        k = ease((t - sw) / 0.9)
        a, _ = bg_frame("ins_cone_full.jpg", t, S.dur, (1360, 765, 1.15), (1360, 765, 1.2))
        b, _ = bg_frame("ins_cone_collapsed.jpg", t, S.dur, (1360, 800, 1.1), (1360, 800, 1.18))
        fr = Image.blend(a, b, k)
    return finish(fr, t, S)


def k23(t, S):
    g4 = S.line_start("G4") - 0.2
    if t < g4:
        fr, _ = bg_frame("ins_mug_spoon.jpg", t, g4, (1100, 900, 1.3), (1150, 900, 1.42))
        return finish(fr, t, S, fout=0)
    return finish(close_up(S, t, "L6.jpg", "grig", x=W * 0.58, k0=(1800, 800, 1.4), k1=(1800, 800, 1.45)), t, S,
                  fin=0)


def phone_label(fr, cam, k):
    """Caller name over the blank name bar of the phone in ins_phone_hand (world coords)."""
    if k <= 0:
        return fr
    ov = Image.new("RGBA", fr.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    cx, cy = cam.to_screen(1396, 432)
    s = cam.s
    d.rounded_rectangle([cx - 128 * s, cy - 30 * s, cx + 128 * s, cy + 30 * s], radius=int(12 * s),
                        fill=(30, 40, 52, int(255 * k)))
    text_center(d, cx, cy, "Азиз — бай", font(FONT_B, 29 * s), (255, 255, 255, int(255 * k)))
    return Image.alpha_composite(fr.convert("RGBA"), ov).convert("RGB")


def k24(t, S):
    fr, cam = bg_frame("ins_phone_hand.jpg", t, S.dur, (1350, 900, 1.25), (1300, 850, 1.35))
    vib = 1 if t < S.line_start("A4") - 0.1 else 0
    if vib:
        sx, sy = shake(t, 6, 60)
        fr = fr.transform(fr.size, Image.AFFINE, (1, 0, sx, 0, 1, sy), Image.BILINEAR)
    fr = phone_label(fr, cam, clamp(t / 0.4))
    # Aziz waving in a distant cabin window: small figure top-right
    wx, wy = cam.to_screen(2310, 400)
    small = mcu_states("aziz")[0]
    paste_sprite(fr, small, wx, wy + 8 * math.sin(t * 6), 120 * cam.s, anchor="bottom")
    return finish(fr, t, S)


def k25(t, S):
    fr = close_up(S, t, "L6.jpg", "zhora", x=W * 0.5 + 25 * math.sin(t * 3.1), k0=(1300, 800, 1.4),
                  k1=(1300, 800, 1.5), push=(1.0, 1.1))
    return finish(fr, t, S)


def k26(t, S):
    z2 = S.line_start("Z2")
    fr = two_shot(S, t, "L6.jpg", "matvey", "zhora", k0=(1500, 850, 1.25), k1=(1500, 850, 1.3))
    if t > z2:
        sx, sy = shake(t, 5)
        fr = fr.transform(fr.size, Image.AFFINE, (1, 0, sx, 0, 1, sy), Image.BILINEAR)
    return finish(fr, t, S)


def k27(t, S):
    fr = two_shot(S, t, "L6.jpg", "matvey", "zhora", k0=(1500, 850, 1.3), k1=(1400, 850, 1.36))
    # Matvey hands back the note with a pen
    d = ImageDraw.Draw(fr)
    k = ease((t - 2.0) / 1.2)
    nx = lerp(1150, 980, k)
    d.polygon([(nx, 780), (nx + 150, 760), (nx + 160, 900), (nx + 10, 920)], fill=(240, 236, 222),
              outline=(150, 140, 120))
    d.line([(nx + 40, 800), (nx + 150, 870)], fill=(30, 60, 160), width=8)
    return finish(fr, t, S)


def k28(t, S):
    fr = close_up(S, t, "L6.jpg", "zhora", x=W * 0.5 + 18 * math.sin(t * 4.3), k0=(1300, 800, 1.5),
                  k1=(1300, 800, 1.6), push=(1.08, 1.22))
    # sweat drop running down the temple
    z = lerp(1.08, 1.22, ease(t / S.dur))
    k = clamp((t - 1.0) / 3.0)
    x = W * 0.5 + 18 * math.sin(t * 4.3) + 150 * z
    y = H - 1180 * z * 0.62 + k * 160 * z
    d = ImageDraw.Draw(fr)
    r = 11 * z
    d.ellipse([x - r, y - r, x + r, y + r * 1.3], fill=(210, 230, 245), outline=(150, 180, 200))
    d.polygon([(x - r * 0.7, y - r * 0.4), (x + r * 0.7, y - r * 0.4), (x, y - r * 2.3)], fill=(210, 230, 245))
    d.ellipse([x - r * 0.4, y - r * 0.2, x, y + r * 0.3], fill=(255, 255, 255))
    return finish(fr, t, S, vig=0.5)


def k29(t, S):
    fr, cam = bg_frame("L6.jpg", t, S.dur, (1360, 900, 1.15), (1460, 880, 1.2))
    t0 = 1.6
    wxf = lambda tt: lerp(1300, 3900, ease(clamp((tt - t0) / (S.dur - t0))) ** 1.2)
    truck(fr, cam, t, wxf(t), 1330, moving=t > t0)
    fr = smoke_puffs(fr, t, exhaust_src(cam, wxf, 1330, False), 0.3, S.dur, rate=10, size=70,
                     drift=(-120, -110), color=(35, 32, 30))
    return finish(fr, t, S)


def k30(t, S):
    return finish(close_up(S, t, "L6.jpg", "matvey", x=W * 0.42, k0=(1400, 800, 1.4), k1=(1400, 800, 1.5)), t, S)


def k31(t, S):
    fr, cam = bg_frame("L6.jpg", t, S.dur, (1360, 900, 1.15), (1360, 900, 1.2))
    wxf = lambda tt: lerp(3700, 1500, ease(clamp(tt / (S.dur * 0.85))))
    truck(fr, cam, t, wxf(t), 1330, flip=True)
    fr = smoke_puffs(fr, t, exhaust_src(cam, wxf, 1330, True), 0, S.dur, rate=7, size=50, drift=(90, -110))
    k = min(clamp((t - 0.3) / 0.5), clamp((S.dur - t - 0.2) / 0.5))
    fr = overlay_title(fr, "Через сорок минут", k, y=H * 0.16, size=72)
    return finish(fr, t, S)


def k32(t, S):
    sw = 1.6
    a, _ = bg_frame("ins_cone_full.jpg", t, S.dur, (1360, 765, 1.15), (1360, 765, 1.2))
    if t < sw:
        fr = a
    else:
        b, _ = bg_frame("ins_cone_holds.jpg", t, S.dur, (1360, 800, 1.1), (1360, 820, 1.2))
        fr = Image.blend(a, b, ease((t - sw) / 0.8))
    # thumbs-up: Grig nods in from the right edge
    if t > S.dur - 2.4:
        k = ease((t - (S.dur - 2.4)) / 0.6)
        mcu(fr, S, t, "grig", lerp(W + 400, W - 260, k), 820, mouth=0)
    return finish(fr, t, S)


def k33(t, S):
    k = clamp(t / S.dur)
    a, _ = bg_frame("L7.jpg", t, S.dur, (1360, 765, 1.05), (1360, 800, 1.15))
    b, _ = bg_frame("L7_pour.jpg", t, S.dur, (1360, 765, 1.05), (1360, 800, 1.15))
    fr = Image.blend(a, b, ease(clamp((t - 0.4) / 1.4)))
    fr = apply_grade(fr, "sunset", ease(k))
    # light flicker for the time-lapse feeling
    fr = fade(fr, 0.94 + 0.06 * math.sin(t * 13))
    return finish(fr, t, S)


def k34(t, S):
    fr, _ = bg_frame("L8_kid_proud.jpg", t, S.dur, (1360, 765, 1.1), (1300, 740, 1.2), grade="memory")
    fr = light_glow(fr, 0.5, (255, 190, 120))
    return finish(fr, t, S, fin=0.4, fout=0.4, vig=0.5)


def k35(t, S):
    return finish(close_up(S, t, "L7.jpg", "matvey", x=W * 0.42, k0=(2200, 700, 1.4), k1=(2200, 700, 1.45),
                           grade="sunset"), t, S)


def k36(t, S):
    fr = two_shot(S, t, "L7.jpg", "matvey", "grig", k0=(1900, 700, 1.2), k1=(1900, 720, 1.26), grade="sunset")
    n14 = S.line_start("N14")
    if t > n14:  # turn into silhouettes against the sunset
        k = ease((t - n14) / 2.0)
        a = np.asarray(fr).astype(np.float32)
        a *= (1 - 0.45 * k)
        a[..., 0] *= 1 + 0.15 * k
        fr = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    return finish(fr, t, S, fout=0.5)


def k37(t, S):
    fr = two_shot(S, t, "L9.jpg", "matvey", "mert", k0=(1600, 650, 1.25), k1=(1600, 650, 1.3), grade="dusk")
    return finish(fr, t, S)


def k38(t, S):
    fr = two_shot(S, t, "L9.jpg", "matvey", "grig", k0=(1000, 650, 1.25), k1=(1000, 650, 1.32), grade="dusk",
                  flip_r=t > 0.9)
    if 0.6 < t < 1.6:
        sx, sy = shake(t, 7)
        fr = fr.transform(fr.size, Image.AFFINE, (1, 0, sx, 0, 1, sy), Image.BILINEAR)
    return finish(fr, t, S)


def k39(t, S):
    img = graded_bg("L10.jpg", "night_blue")
    cy = lerp(2150, 650, ease(t / S.dur))
    cam = Cam(img.size, 765, cy, 1.0)
    fr = render_bg(img, cam)
    # sag: slight vertical squeeze towards the end + creak shake
    if t > S.dur * 0.6:
        sx, sy = shake(t, 3, 30)
        fr = fr.transform(fr.size, Image.AFFINE, (1, 0, sx, 0, 1, sy), Image.BILINEAR)
    fr = falling_specks(fr, t, n=70, seed=11, color=(150, 90, 50), speed=140, size=(2, 5))
    return finish(fr, t, S, vig=0.55)


def k40(t, S):
    crack = S.dur - 3.6
    if t < crack:
        fr, _ = bg_frame("ins_truss_crack.jpg", t, crack, (1360, 765, 1.1), (1360, 765, 1.6), grade="night_blue")
        fr = falling_specks(fr, t, n=50, seed=13, color=(190, 170, 150), speed=110, size=(1, 4))
        return finish(fr, t, S, fin=0.2, fout=0, vig=0.5) if t < crack - 0.8 else fade(
            vignette(fr, 0.5), clamp((crack - t) / 0.8))
    return end_card(t - crack, S.dur - crack)


SEGS = [
    Seg("K01", 3, ["N1"], k01, lead=0.2),
    Seg("K02", 4, [], k02),
    Seg("K03", 6, ["N2"], k03, lead=0.1),
    Seg("K04", 4, ["M1"], k04),
    Seg("K05", 5, ["N3"], k05),
    Seg("K06", 10, ["G1", "M2"], k06, gap=0.45),
    Seg("K07", 8, ["G2", "M3", "G3"], k07, gap=0.4),
    Seg("K08", 8, ["B1"], k08, tail=1.2),
    Seg("K08A", 10, ["N4", "A1"], k08a, lead=0.6, gap=0.5),
    Seg("K09", 3.5, ["M4"], k09, lead=1.4),
    Seg("K10", 6, ["A2"], k10),
    Seg("K11", 4, ["M5"], k11),
    Seg("K12", 3, [], k12),
    Seg("K13", 5, ["N5", "A3"], k13, gap=0.4),
    Seg("K14", 3, [], k14),
    Seg("K15", 6, ["N6"], k15),
    Seg("K16", 4, ["T1"], k16, lead=0.8),
    Seg("K17", 3, ["M6"], k17),
    Seg("K18", 3.5, [], k18),
    Seg("K19", 6, ["Z1"], k19),
    Seg("K20", 7, ["N7"], k20, lead=0.6),
    Seg("K21", 5, ["M7"], k21, lead=0.5),
    Seg("K22", 6, ["N8"], k22),
    Seg("K23", 4, ["G4"], k23, lead=1.6),
    Seg("K24", 8, ["A4"], k24, lead=1.0),
    Seg("K25", 6, ["N10"], k25),
    Seg("K26", 6, ["M8", "Z2"], k26),
    Seg("K27", 6, ["M9"], k27),
    Seg("K28", 5, ["N11"], k28, lead=0.8),
    Seg("K29", 6, ["A5"], k29),
    Seg("K30", 4, ["A6", "M10"], k30, gap=0.35),
    Seg("K31", 3.5, [], k31),
    Seg("K32", 5.5, ["N12"], k32),
    Seg("K33", 5, ["N13"], k33),
    Seg("K34", 2.5, [], k34),
    Seg("K35", 4, ["M11"], k35),
    Seg("K36", 8, ["G5", "N14"], k36, gap=0.5),
    Seg("K37", 7, ["T2", "M12", "T3"], k37, gap=0.45, at=None),
    Seg("K38", 3, [], k38),
    Seg("K39", 7, ["G6"], k39, lead=2.4),
    Seg("K40", 8.6, ["N16"], k40, lead=0.3),
]
