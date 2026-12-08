#!/usr/bin/env python3
"""ElevenLabs text-to-speech.

Examples:
  python3 media/tools/tts_elevenlabs.py --list-voices
  python3 media/tools/tts_elevenlabs.py --text "Привет!" --voice <voice_id> --out out.mp3
  python3 media/tools/tts_elevenlabs.py --text-file vo.txt --voice <voice_id> --out out.mp3

The API key is injected by the session's network proxy (or taken from
ELEVENLABS_API_KEY when run elsewhere), so no key lives in this repo.
"""
import argparse
import json
import os
import sys

import requests

API = "https://api.elevenlabs.io/v1"
KEY = os.environ.get("ELEVENLABS_API_KEY", "proxy-injected")
HEADERS = {"xi-api-key": KEY}


def fail(resp):
    sys.exit(f"ElevenLabs error {resp.status_code}: {resp.text[:1000]}")


def list_voices():
    r = requests.get(f"{API}/voices", headers=HEADERS, timeout=60)
    if not r.ok:
        fail(r)
    for v in r.json().get("voices", []):
        labels = ", ".join(f"{k}={val}" for k, val in (v.get("labels") or {}).items())
        print(f"{v['voice_id']}\t{v['name']}\t{v.get('category', '')}\t{labels}")


def list_models():
    r = requests.get(f"{API}/models", headers=HEADERS, timeout=60)
    if not r.ok:
        fail(r)
    for m in r.json():
        langs = ",".join(l["language_id"] for l in m.get("languages", [])[:12])
        print(f"{m['model_id']}\t{m.get('name', '')}\t{langs}")


def synthesize(args):
    text = args.text
    if args.text_file:
        with open(args.text_file, encoding="utf-8") as f:
            text = f.read().strip()
    if not text:
        sys.exit("No text given (--text or --text-file).")

    body = {
        "text": text,
        "model_id": args.model,
        "voice_settings": {
            "stability": args.stability,
            "similarity_boost": args.similarity,
            "style": args.style,
            "use_speaker_boost": True,
            "speed": args.speed,
        },
    }
    if args.language:
        body["language_code"] = args.language

    r = requests.post(
        f"{API}/text-to-speech/{args.voice}",
        params={"output_format": args.format},
        headers={**HEADERS, "Content-Type": "application/json"},
        data=json.dumps(body),
        timeout=600,
    )
    if not r.ok:
        fail(r)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "wb") as f:
        f.write(r.content)
    print(f"saved {args.out} ({len(r.content) // 1024} KB)")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--list-voices", action="store_true")
    p.add_argument("--list-models", action="store_true")
    p.add_argument("--text")
    p.add_argument("--text-file")
    p.add_argument("--voice", help="voice_id from --list-voices")
    p.add_argument("--model", default="eleven_multilingual_v2",
                   help="eleven_multilingual_v2 (stable), eleven_v3 (most expressive, audio tags)")
    p.add_argument("--language", help="ISO 639-1 code, e.g. ru, en (optional)")
    p.add_argument("--stability", type=float, default=0.5)
    p.add_argument("--similarity", type=float, default=0.75)
    p.add_argument("--style", type=float, default=0.0)
    p.add_argument("--speed", type=float, default=1.0, help="0.7–1.2")
    p.add_argument("--format", default="mp3_44100_128")
    p.add_argument("--out", default="voiceover.mp3")
    args = p.parse_args()

    if args.list_voices:
        return list_voices()
    if args.list_models:
        return list_models()
    if not args.voice:
        sys.exit("--voice is required (see --list-voices).")
    synthesize(args)


if __name__ == "__main__":
    main()
