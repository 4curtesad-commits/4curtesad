#!/usr/bin/env python3
"""Vertical parts for TikTok / Shorts. Needs final.mp4 (its audio mix is reused).

  render_v.py preview [S01 ...] | video [S01 ...] | parts
"""
import os
import subprocess
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shots_v as V  # noqa: E402
from shots_v import FPS, H, ROOT, SEGS, W, WORK, Image, ImageDraw  # noqa: E402

SEGDIR = os.path.join(WORK, "seg_v")
OUT = os.path.join(ROOT, "shorts")
SCR = "/tmp/claude-0/s/179987829786/scratchpad"
END_DUR = 2.5


def encode(path, frames):
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                          f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "fast", "-crf", "20",
                          "-threads", "1", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(f.tobytes())
    p.stdin.close()
    if p.wait():
        raise SystemExit(path)


def job(sid):
    path = os.path.join(SEGDIR, sid + ".mp4")
    if sid.startswith("END"):
        sub = V.PARTS[int(sid[3:]) - 1]["end"]
        encode(path, (V.card(i / FPS, sub, 0.62) for i in range(int(END_DUR * FPS))))
    else:
        s = next(x for x in SEGS if x.id == sid)
        encode(path, (V.frame(s, i / FPS) for i in range(int(round(s.dur * FPS)))))
    return sid


def tiles(sid):
    s = next(x for x in SEGS if x.id == sid)
    return [(sid, V.frame(s, s.dur * f).resize((270, 480))) for f in (0.25, 0.8)]


def main():
    cmd, ids = sys.argv[1], sys.argv[2:]
    ends = [f"END{p['n']}" for p in V.PARTS if p["end"]]
    os.makedirs(SEGDIR, exist_ok=True)
    with Pool(4) as pool:
        if cmd == "preview":
            ts = [x for r in pool.map(tiles, ids or [s.id for s in SEGS]) for x in r]
            for k in range(0, len(ts), 36):
                sh = Image.new("RGB", (270 * 12, 480 * 3))
                for i, (sid, im) in enumerate(ts[k:k + 36]):
                    ImageDraw.Draw(im).text((6, 4), sid, fill=(255, 0, 255))
                    sh.paste(im, (i % 12 * 270, i // 12 * 480))
                sh.save(f"{SCR}/v{k // 36}.jpg")
        elif cmd == "video":
            todo = ids or [s.id for s in SEGS] + ends
            dur = {s.id: s.dur for s in SEGS}
            for sid in pool.imap_unordered(job, sorted(todo, key=lambda i: -dur.get(i, 2)), chunksize=1):
                print("done", sid, flush=True)
        elif cmd == "parts":
            os.makedirs(OUT, exist_ok=True)
            t, start = 0.0, {}
            for s in SEGS:
                start[s.id] = t
                t += round(s.dur * FPS) / FPS
            for p in V.PARTS:
                a = start[p["ids"][0]]
                d = sum(round(s.dur * FPS) / FPS for s in p["segs"])
                names = [s.id for s in p["segs"]] + ([f"END{p['n']}"] if p["end"] else [])
                lst = os.path.join(WORK, f"part{p['n']}.txt")
                open(lst, "w").write("".join(f"file '{SEGDIR}/{x}.mp4'\n" for x in names))
                fl = f"[1:a]atrim={a}:{a + d},asetpts=PTS-STARTPTS,afade=t=in:d=0.05,afade=t=out:st={d - .12}:d=0.12[m]"
                if p["end"]:
                    ms = int(d * 1000)
                    fl += (f";[2:a]aresample=48000,adelay={ms}:all=1[h];[m]apad=pad_dur={END_DUR}[mm];"
                           "[mm][h]amix=inputs=2:normalize=0:duration=first[m2]")
                fl += f";[{'m2' if p['end'] else 'm'}]loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000[a]"
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i",
                                f"{ROOT}/final.mp4", "-i", f"{ROOT}/assets/audio/sfx_hit.mp3", "-filter_complex", fl,
                                "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                                "-movflags", "+faststart", f"{OUT}/matvey_s01e01_part{p['n']}.mp4"], check=True)
                print(p["n"], round(d, 2))


if __name__ == "__main__":
    main()
