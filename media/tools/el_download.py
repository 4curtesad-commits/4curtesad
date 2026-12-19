#!/usr/bin/env python3
"""Download ElevenLabs connector results from a saved creative_get_flow_run_status JSON.

  python3 media/tools/el_download.py status.json out_dir name=generation_or_session_id ...

Each name=ID maps a generation_id (or session_id) to an output file name (the
extension is taken from the URL). Without mappings, every generation is saved
under its generation_id.
"""
import json
import os
import re
import sys
import urllib.request


def main():
    src, out = sys.argv[1], sys.argv[2]
    names = dict(a.split("=", 1)[::-1] for a in sys.argv[3:])  # id -> name
    data = json.load(open(src))
    os.makedirs(out, exist_ok=True)
    session_of = {}
    for m in data.get("media", []):
        u = m.get("master_url") or m.get("url", "")
        s = re.search(r"content_generation/([^/]+)/([^/]+)/", u)
        if s:
            session_of[s.group(2)] = s.group(1)
    for link in data.get("generation_links", []):
        gid = link["generation_id"]
        url = link["download_url"]
        sid = re.search(r"content_generation/([^/]+)/", url).group(1)
        name = names.get(gid) or names.get(sid) or (None if names else gid)
        if not name:
            continue
        ext = re.search(r"/content\.(\w+)\?", url).group(1)
        path = os.path.join(out, f"{name}.{ext}")
        try:
            with urllib.request.urlopen(url, timeout=120) as r, open(path, "wb") as f:
                f.write(r.read())
            print(f"ok   {path}")
        except Exception as e:  # noqa: BLE001
            print(f"FAIL {path}: {e}")


if __name__ == "__main__":
    main()
