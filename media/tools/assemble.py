#!/usr/bin/env python3
"""Assemble scene clips and voiceovers into one video with ffmpeg.

Reads a project's plan.json and, for each scene in order, takes
work/scene_XX.mp4 and (if present) work/vo_XX.mp3. Each scene lasts as long
as the longer of the two: a short clip holds its last frame, a short
voiceover is padded with silence. The clip's own sound (Veo generates
audio) is kept under the voiceover at --native-volume.

  python3 media/tools/assemble.py media/projects/<slug>
  python3 media/tools/assemble.py media/projects/<slug> --native-volume 0 --music track.mp3
"""
import argparse
import json
import os
import subprocess
import sys


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", path], capture_output=True, text=True)
    return float(out.stdout.strip())


def has_audio(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a",
                          "-show_entries", "stream=index", "-of", "csv=p=0", path],
                         capture_output=True, text=True)
    return bool(out.stdout.strip())


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit("ffmpeg failed:\n" + " ".join(cmd) + "\n" + r.stderr[-3000:])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("project")
    p.add_argument("--native-volume", type=float, default=0.25,
                   help="volume of Veo's own sound under voiceover (0 mutes it)")
    p.add_argument("--music", help="optional background music file")
    p.add_argument("--music-volume", type=float, default=0.15)
    p.add_argument("--out", help="default: <project>/final.mp4")
    args = p.parse_args()

    proj = args.project
    work = os.path.join(proj, "work")
    with open(os.path.join(proj, "plan.json"), encoding="utf-8") as f:
        plan = json.load(f)
    w, h = (1080, 1920) if plan.get("aspect") == "9:16" else (1920, 1080)

    parts = []
    for i, _ in enumerate(plan["scenes"], 1):
        clip = os.path.join(work, f"scene_{i:02d}.mp4")
        vo = os.path.join(work, f"vo_{i:02d}.mp3")
        if not os.path.exists(clip):
            sys.exit(f"missing {clip}")
        vdur = duration(clip)
        adur = duration(vo) + 0.3 if os.path.exists(vo) else 0
        total = max(vdur, adur)

        cmd = ["ffmpeg", "-y", "-i", clip]
        if os.path.exists(vo):
            cmd += ["-i", vo]
        vf = (f"[0:v]scale={w}:{h}:force_original_aspect_ratio=decrease,"
              f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,fps=24,"
              f"tpad=stop_mode=clone:stop_duration={max(0, total - vdur):.2f}[v]")
        native = (f"[0:a]volume={args.native_volume if os.path.exists(vo) else 1.0},"
                  f"apad,atrim=0:{total:.2f}[na]") if has_audio(clip) else \
                 f"anullsrc=r=44100:cl=stereo,atrim=0:{total:.2f}[na]"
        if os.path.exists(vo):
            af = f"{native};[1:a]apad,atrim=0:{total:.2f}[vo];[na][vo]amix=inputs=2:normalize=0[a]"
        else:
            af = native.replace("[na]", "[a]")
        part = os.path.join(work, f"part_{i:02d}.mp4")
        cmd += ["-filter_complex", f"{vf};{af}", "-map", "[v]", "-map", "[a]",
                "-t", f"{total:.2f}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                "-c:a", "aac", "-ar", "44100", "-ac", "2", part]
        run(cmd)
        parts.append(part)
        print(f"scene {i}: {total:.1f}s")

    listfile = os.path.join(work, "concat.txt")
    with open(listfile, "w") as f:
        f.writelines(f"file '{os.path.abspath(x)}'\n" for x in parts)
    out = args.out or os.path.join(proj, "final.mp4")
    joined = os.path.join(work, "joined.mp4") if args.music else out
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listfile, "-c", "copy", joined])

    if args.music:
        run(["ffmpeg", "-y", "-i", joined, "-stream_loop", "-1", "-i", args.music,
             "-filter_complex", f"[1:a]volume={args.music_volume}[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
             "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", out])
    print(f"final: {out} ({duration(out):.1f}s)")


if __name__ == "__main__":
    main()
