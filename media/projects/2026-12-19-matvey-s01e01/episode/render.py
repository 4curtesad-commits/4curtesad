#!/usr/bin/env python3
"""Render episode 1.

  python3 render.py preview [K01 K05 ...]   -> contact sheets of key frames (scratch dir)
  python3 render.py video [K01 ...]         -> work/seg/Kxx.mp4 for the given (or all) shots
  python3 render.py audio                   -> work/mix.wav (dialogue + phone filter + ambience)
  python3 render.py final                   -> final.mp4 (concat + mix)
"""
import json
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import FPS, H, W, WORK, ROOT, Image  # noqa: E402
from shots import LINES, PHONE, SEGS  # noqa: E402

SEGDIR = os.path.join(WORK, "seg")
SR = 48000


def frame(seg, t):
    return seg.fn(t, seg).convert("RGB")


def nframes(seg):
    return int(round(seg.dur * FPS))


def render_seg(sid):
    seg = next(s for s in SEGS if s.id == sid)
    os.makedirs(SEGDIR, exist_ok=True)
    out = os.path.join(SEGDIR, f"{sid}.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                          "-crf", "18", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for i in range(nframes(seg)):
        p.stdin.write(frame(seg, i / FPS).tobytes())
    p.stdin.close()
    p.wait()
    return sid


def preview(ids, out):
    segs = [s for s in SEGS if not ids or s.id in ids]
    tiles = []
    for s in segs:
        for f in (0.15, 0.55, 0.92):
            im = frame(s, s.dur * f).resize((480, 270))
            tiles.append((s.id, im))
    cols = 6
    rows = (len(tiles) + cols - 1) // cols
    from PIL import ImageDraw
    sheet = Image.new("RGB", (cols * 480, rows * 270))
    d = ImageDraw.Draw(sheet)
    for i, (sid, im) in enumerate(tiles):
        x, y = (i % cols) * 480, (i // cols) * 270
        sheet.paste(im, (x, y))
        d.text((x + 6, y + 4), sid, fill=(255, 255, 0))
    sheet.save(out, quality=88)
    print(out)


def timeline():
    t = 0.0
    res = []
    for s in SEGS:
        res.append((s, t))
        t += nframes(s) / FPS
    return res, t


def read_wav(path):
    out = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR),
                          "-"], capture_output=True, check=True).stdout
    return np.frombuffer(out, np.float32).copy()


def phone_fx(a):
    tmp_in = os.path.join(WORK, "_ph_in.wav")
    tmp_out = os.path.join(WORK, "_ph_out.wav")
    write_wav(tmp_in, a)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp_in, "-af",
                    "highpass=f=350,lowpass=f=3200,acompressor=threshold=0.1:ratio=6,volume=1.6,"
                    "aecho=0.8:0.5:12:0.15", tmp_out], check=True)
    return read_wav(tmp_out)


def write_wav(path, a):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-i", "-",
                    path], input=np.asarray(a, np.float32).tobytes(), check=True)


def ambience(n, seed, kind):
    rng = np.random.default_rng(seed)
    w = rng.standard_normal(n).astype(np.float32)
    # cheap 1-pole low-pass for wind / room tone
    alpha = {"out": 0.02, "room": 0.01, "yard": 0.035}[kind]
    y = np.empty_like(w)
    acc = 0.0
    for i in range(0, n, 4800):
        chunk = w[i:i + 4800]
        out = np.empty_like(chunk)
        for j, v in enumerate(chunk):
            acc += alpha * (v - acc)
            out[j] = acc
        y[i:i + 4800] = out
    y /= np.abs(y).max() + 1e-6
    lfo = 0.7 + 0.3 * np.sin(np.arange(n) / SR * 0.6 + seed)
    return y * lfo


AMB = {  # shot -> ambience kind and level
    "out": {"K01", "K03", "K04", "K14", "K15", "K16", "K17", "K37", "K38"},
    "room": {"K05", "K06", "K07", "K08", "K08A", "K09", "K10", "K11", "K12", "K13", "K33", "K35", "K36", "K39", "K40"},
}


def build_audio():
    tl, total = timeline()
    n = int(total * SR) + SR
    dia = np.zeros(n, np.float32)
    amb = np.zeros(n, np.float32)
    pieces = {k: ambience(int(30 * SR), i + 1, k) for i, k in enumerate(["out", "room", "yard"])}
    for s, t0 in tl:
        for lid, st in s.placed:
            a = read_wav(os.path.join(WORK, "lines", f"{lid}.wav"))
            if lid in PHONE:
                a = phone_fx(a)
            i = int((t0 + st) * SR)
            dia[i:i + len(a)] += a[: n - i]
        kind = "out" if s.id in AMB["out"] else "room" if s.id in AMB["room"] else "yard"
        if s.id in ("K02", "K34"):
            continue  # memories: music only
        i0, i1 = int(t0 * SR), int((t0 + s.dur) * SR)
        src = pieces[kind]
        seg = np.resize(src[(i0 % len(src)):], i1 - i0)
        lvl = {"out": 0.015, "room": 0.02, "yard": 0.045}[kind]
        amb[i0:i1] += seg * lvl
    write_wav(os.path.join(WORK, "dialogue.wav"), dia)
    write_wav(os.path.join(WORK, "amb.wav"), amb)
    print("total", round(total, 2), "s")


AUD = os.path.join(ROOT, "assets", "audio")

# (shot, offset in shot, file, start in file, length, gain, fade)
SFX = [
    ("K03", 0.0, "sfx_crane", 0.0, 6.5, 0.55, 0.8),
    ("K15", 0.8, "sfx_click", 0.0, 0.48, 0.9, 0.0),
    ("K18", 0.0, "sfx_truck", 0.0, 4.0, 0.7, 0.4),
    ("K19", 0.0, "sfx_truck", 4.0, 3.0, 0.18, 1.0),
    ("K20", 0.0, "sfx_pour", 0.0, 7.5, 0.6, 0.8),
    ("K24", 0.0, "sfx_vibrate", 0.0, 1.3, 0.8, 0.1),
    ("K29", 1.2, "sfx_truck", 8.0, 6.0, 0.7, 1.2),
    ("K31", 0.0, "sfx_truck", 12.0, 3.8, 0.6, 0.6),
    ("K38", 0.4, "sfx_creak", 0.0, 10.5, 0.85, 1.5),
]


def build_sfx_music():
    tl, total = timeline()
    start = {s.id: t0 for s, t0 in tl}
    n = int(total * SR) + SR
    out = np.zeros(n, np.float32)

    def place(a, t, gain, fd=0.0):
        a = a * gain
        if fd:
            k = int(fd * SR)
            if len(a) > 2 * k:
                a[:k] *= np.linspace(0, 1, k)
                a[-k:] *= np.linspace(1, 0, k)
        i = int(t * SR)
        out[i:i + len(a)] += a[: max(0, n - i)]

    for sid, off, f, fs, ln, g, fd in SFX:
        a = read_wav(os.path.join(AUD, f + ".mp3"))
        place(a[int(fs * SR):int((fs + ln) * SR)].copy(), start[sid] + off, g, fd)
    # city ambience on exterior shots
    city = read_wav(os.path.join(AUD, "sfx_city.mp3"))
    for s, t0 in tl:
        if s.id in AMB["out"]:
            seg = np.resize(city[int((t0 * SR) % (len(city) - SR)):], int(s.dur * SR)).copy()
            place(seg, t0, 0.35, 0.3)
    # music: main theme looped until K38, ducked under dialogue
    dia = read_wav(os.path.join(WORK, "dialogue.wav"))
    dia = np.resize(dia, n) if len(dia) < n else dia[:n]
    hop = SR // 50
    env = np.sqrt(np.convolve(dia[: n - n % hop].reshape(-1, hop).__pow__(2).mean(1), np.ones(15) / 15, "same"))
    env = np.clip(env / (np.percentile(env[env > 1e-4], 70) + 1e-6), 0, 1)
    duck = np.repeat(1 - 0.62 * env, hop)
    duck = np.resize(duck, n)
    main = read_wav(os.path.join(AUD, "music_main.mp3"))
    t_end = start["K38"]
    mus = np.zeros(n, np.float32)
    xf = int(3 * SR)
    pos = 0
    while pos < int(t_end * SR):
        a = main.copy()
        a[:xf] *= np.linspace(0, 1, xf) if pos else 1
        a[-xf:] *= np.linspace(1, 0, xf)
        mus[pos:pos + len(a)] += a[: max(0, n - pos)]
        pos += len(a) - xf
    k = int(2.0 * SR)
    e = int(t_end * SR)
    mus[e - k:e] *= np.linspace(1, 0, k)
    mus[e:] = 0
    gain = np.full(n, 0.20, np.float32)
    for sid in ("K02", "K34", "K33"):  # memories / time-lapse: music forward
        s = next(x for x in SEGS if x.id == sid)
        a, b = int(start[sid] * SR), int((start[sid] + s.dur) * SR)
        gain[a:b] = 0.42
    gain = np.convolve(gain, np.ones(SR // 2) / (SR // 2), "same").astype(np.float32)
    out += mus * gain * duck
    end = read_wav(os.path.join(AUD, "music_end.mp3"))
    tail = total - start["K38"]
    end = end[: int(tail * SR)].copy()
    k = int(1.5 * SR)
    end[-k:] *= np.linspace(1, 0, k)
    place(end * duck[int(start["K38"] * SR):int(start["K38"] * SR) + len(end)], start["K38"], 0.45)
    write_wav(os.path.join(WORK, "sfx_music.wav"), out)
    print("sfx/music ok")


def final():
    tl, total = timeline()
    lst = os.path.join(WORK, "concat.txt")
    with open(lst, "w") as f:
        for s, _ in tl:
            f.write(f"file '{os.path.join(SEGDIR, s.id + '.mp4')}'\n")
    video = os.path.join(WORK, "video.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
                    video], check=True)
    inputs = ["-i", video, "-i", os.path.join(WORK, "dialogue.wav"), "-i", os.path.join(WORK, "amb.wav")]
    filt = "[1:a]volume=1.0[d];[2:a]volume=1.0[b]"
    mix = "[d][b]"
    nmix = 2
    extra = os.path.join(WORK, "sfx_music.wav")
    if os.path.exists(extra):
        inputs += ["-i", extra]
        filt += ";[3:a]volume=1.0[m]"
        mix += "[m]"
        nmix = 3
    filt += f";{mix}amix=inputs={nmix}:normalize=0:duration=first,loudnorm=I=-16:TP=-1.5:LRA=11[a]"
    out = os.path.join(ROOT, "final.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", filt, "-map", "0:v",
                    "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
                    "-movflags", "+faststart", out], check=True)
    print(out)


if __name__ == "__main__":
    cmd, ids = sys.argv[1], sys.argv[2:]
    if cmd == "preview":
        preview(ids, "/tmp/claude-0/s/179987829786/scratchpad/preview.jpg")
    elif cmd == "video":
        todo = ids or [s.id for s in SEGS]
        todo.sort(key=lambda sid: -next(s.dur for s in SEGS if s.id == sid))
        with Pool(4) as p:
            for sid in p.imap_unordered(render_seg, todo):
                print("done", sid, flush=True)
    elif cmd == "audio":
        build_audio()
        build_sfx_music()
    elif cmd == "final":
        final()
    elif cmd == "times":
        tl, total = timeline()
        for s, t0 in tl:
            print(s.id, round(t0, 2), round(s.dur, 2), [(l, round(st, 2)) for l, st in s.placed])
        print("total", round(total, 2))
