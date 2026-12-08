#!/usr/bin/env python3
"""Google Veo video generation through the Gemini API.

Examples:
  python3 media/tools/veo_generate.py --list-models
  python3 media/tools/veo_generate.py --prompt "..." --out scene1.mp4
  python3 media/tools/veo_generate.py --prompt-file p.txt --image first_frame.png --aspect 9:16 --out s1.mp4

The request is long-running: the script submits it, polls until it is done,
then downloads the video. The API key is injected by the session's network
proxy (or taken from GEMINI_API_KEY when run elsewhere).
"""
import argparse
import base64
import json
import mimetypes
import os
import sys
import time

import requests

BASE = "https://generativelanguage.googleapis.com/v1beta"
KEY = os.environ.get("GEMINI_API_KEY", "proxy-injected")
HEADERS = {"x-goog-api-key": KEY}
DEFAULT_MODEL = "veo-3.1-generate-preview"


def fail(resp):
    sys.exit(f"Gemini API error {resp.status_code}: {resp.text[:1500]}")


def list_models():
    token = None
    while True:
        params = {"pageSize": 1000}
        if token:
            params["pageToken"] = token
        r = requests.get(f"{BASE}/models", headers=HEADERS, params=params, timeout=60)
        if not r.ok:
            fail(r)
        data = r.json()
        for m in data.get("models", []):
            if "veo" in m["name"]:
                print(f"{m['name'].removeprefix('models/')}\t{','.join(m.get('supportedGenerationMethods', []))}")
        token = data.get("nextPageToken")
        if not token:
            break


def image_part(path):
    mime = mimetypes.guess_type(path)[0] or "image/png"
    with open(path, "rb") as f:
        return {"bytesBase64Encoded": base64.b64encode(f.read()).decode(), "mimeType": mime}


def generate(args):
    prompt = args.prompt
    if args.prompt_file:
        with open(args.prompt_file, encoding="utf-8") as f:
            prompt = f.read().strip()
    if not prompt:
        sys.exit("No prompt given (--prompt or --prompt-file).")

    instance = {"prompt": prompt}
    if args.image:
        instance["image"] = image_part(args.image)
    if args.last_frame:
        instance["lastFrame"] = image_part(args.last_frame)

    params = {"aspectRatio": args.aspect}
    if args.negative:
        params["negativePrompt"] = args.negative
    if args.resolution:
        params["resolution"] = args.resolution
    if args.duration:
        params["durationSeconds"] = args.duration
    if args.seed is not None:
        params["seed"] = args.seed
    if args.person_generation:
        params["personGeneration"] = args.person_generation

    body = {"instances": [instance], "parameters": params}
    r = requests.post(f"{BASE}/models/{args.model}:predictLongRunning",
                      headers={**HEADERS, "Content-Type": "application/json"},
                      data=json.dumps(body), timeout=120)
    if not r.ok:
        fail(r)
    op_name = r.json()["name"]
    print(f"submitted: {op_name}", flush=True)

    started = time.time()
    while True:
        time.sleep(10)
        r = requests.get(f"{BASE}/{op_name}", headers=HEADERS, timeout=60)
        if not r.ok:
            fail(r)
        op = r.json()
        if op.get("done"):
            break
        if time.time() - started > args.timeout:
            sys.exit(f"timed out after {args.timeout}s; operation {op_name} still running")
        print(f"  …waiting ({int(time.time() - started)}s)", flush=True)

    if "error" in op:
        sys.exit(f"Veo failed: {json.dumps(op['error'], ensure_ascii=False)}")

    resp = op.get("response", {}).get("generateVideoResponse", {})
    samples = resp.get("generatedSamples") or []
    if not samples:
        reasons = resp.get("raiFilteredReasons") or resp
        sys.exit(f"No video returned (likely filtered): {json.dumps(reasons, ensure_ascii=False)[:1500]}")

    uri = samples[0]["video"]["uri"]
    v = requests.get(uri, headers=HEADERS, timeout=600, allow_redirects=True)
    if not v.ok:
        fail(v)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "wb") as f:
        f.write(v.content)
    print(f"saved {args.out} ({len(v.content) // 1024} KB) in {int(time.time() - started)}s")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--list-models", action="store_true")
    p.add_argument("--prompt")
    p.add_argument("--prompt-file")
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--image", help="first frame / reference image (image-to-video)")
    p.add_argument("--last-frame", help="last frame image (interpolation, if the model supports it)")
    p.add_argument("--aspect", default="16:9", choices=["16:9", "9:16"])
    p.add_argument("--resolution", choices=["720p", "1080p"])
    p.add_argument("--duration", type=int, help="seconds, e.g. 4, 6 or 8 (model-dependent)")
    p.add_argument("--negative", help="negative prompt: what must not appear")
    p.add_argument("--seed", type=int)
    p.add_argument("--person-generation", help="e.g. allow_all, allow_adult")
    p.add_argument("--timeout", type=int, default=900)
    p.add_argument("--out", default="video.mp4")
    args = p.parse_args()

    if args.list_models:
        return list_models()
    generate(args)


if __name__ == "__main__":
    main()
