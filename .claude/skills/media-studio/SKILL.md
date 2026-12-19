---
name: media-studio
description: Autonomous video and voiceover production with Google Veo (video) and ElevenLabs (voice). Use whenever the user asks for a video, clip, ad, reel, animation, voiceover, narration, "озвучка", "ролик", "видео", or asks to change one made earlier ("переделай сцену 2", "голос пониже", "сделай динамичнее").
---

# Media studio: Veo + ElevenLabs

The user describes the result they want, in their own words (usually Russian).
You do everything else: write the script, the prompt for each model, run the
models, assemble, show the result, and apply their corrections. Don't ask
questions you can answer with a sensible default; state the defaults you chose
in one line instead.

## Main route: the ElevenLabs connector (Elevenlabs_MCP)

Both video (Veo 3.1) and voice run through the connected ElevenLabs connector,
paid from the user's ElevenLabs credits. No separate Google key is needed.
- One project = one flow: call `creative_create_flow` first and pass its `flow_id`
  to every generation of the project.
- Video: `creative_generate_video` with `model_id` `veo-3.1-generate-001`
  (`veo-3.1-fast-generate-001` for cheap drafts). Read `creative_get_model_guide`
  for it once per session. Before generating, call with `estimate_only: true`
  for all scenes, tell the user the total credit cost in one line and wait for "да".
- Voice: `creative_list_voices` to pick a voice, then `creative_generate_speech`.
- Poll `creative_get_flow_run_status` (wait `poll_after_seconds`) until done; never
  repeat a generation call to retry, that charges again.
- Download the `generation_links` into `work/scene_NN.mp4` / `work/vo_NN.mp3`
  with curl, then assemble with `assemble.py`. If the download host is blocked,
  give the user the links and propose allowing that host.

## Hybrid route for long animated episodes (the default for "Матвей строит")

Veo costs ~2.4k–19k credits per 8 s, so a 2–4 min episode is too expensive.
The user chose the hybrid route instead; it costs ~9k credits per episode.
The reference implementation is `media/projects/2026-12-19-matvey-s01e01/`
(read its `brief.md`).
- **Art**: images come from `gemini-nano-banana-3` at 2K, ~153 credits each,
  ~229 with a reference wired. Make:
  - backgrounds and inserts at 16:9;
  - characters with `background: transparent`, full body plus chest-up (`mcu_*`);
  - a `mcu_*_open` edit of each chest-up ("Edit the provided image. Change: mouth
    open mid-speech… Keep everything else pixel-identical"), with the base
    generation wired via `creative_add_flow_asset_node`.
  - Reuse the series' character nodes as references so faces stay consistent.
- **Voices**: one `eleven_v4` call per speaker, lines separated by blank lines.
  Split per line with `episode/split_lines.py`, which uses the returned word timings.
- **Music and SFX**: generate with `creative_generate_in_flow`:
  - music: `eleven_music_v2_5`, `duration_seconds`, `instrumental`, ~7.5 credits/s;
  - sfx: `eleven_text_to_sound_v3`, ~8 credits each.
- **Animation**: copy the project's `episode/` folder (`lib.py`, `shots.py`,
  `render.py`) and rewrite `shots.py` for the new script. Work in this order:
  1. `render.py preview` to check frames;
  2. `video`, `audio`, `final`.
- Download every result with `media/tools/el_download.py <saved status json> <dir> name=session_id …`.
- Keep raw PNGs out of git (`assets/raw/`); commit WebP copies in `assets/web/`.
  Commit a re-encoded `final_web.mp4` under 100 MB.

## Fallback: direct API scripts

Tools (run from the repo root):
- `media/tools/veo_generate.py`: one Veo clip per call (`--help` for options)
- `media/tools/tts_elevenlabs.py`: voiceover; `--list-voices` to pick a voice
- `media/tools/assemble.py <project>`: joins clips + voiceovers into `final.mp4`

API keys are injected by the network proxy. Never ask the user to paste a key in chat.
If a call returns 401/403 or "no rule allows host", use `request_credential`
(ElevenLabs: host `api.elevenlabs.io`, header `xi-api-key`;
Gemini/Veo: host `generativelanguage.googleapis.com`, header `x-goog-api-key`).

## Workflow

1. **Project folder.** Create `media/projects/<YYYY-MM-DD>-<short-slug>/` with:
   - `brief.md`: the user's request verbatim, plus every later correction appended with its date.
   - `plan.json`: the plan (format below). This is the single source of truth.
   - `work/`: generated clips and audio (not committed, see .gitignore).
2. **Plan.** Turn the brief into scenes. Veo clips are short (about 8 s max),
   so one scene = one clip. Voiceover per scene must fit the clip: roughly
   2–2.5 words per second in Russian, so ~15–18 words for 8 s.
3. **Generate.** For each scene run Veo → `work/scene_NN.mp4` and ElevenLabs →
   `work/vo_NN.mp3`. Run the scenes' Veo calls in parallel (background Bash) —
   each takes 1–5 minutes.
4. **Assemble** with `assemble.py`, then check it yourself: extract a few frames
   with ffmpeg and look at them, and check durations. Regenerate a scene that is
   visibly broken (wrong subject, artifacts, text garbage) once before showing it.
5. **Deliver.** Send `final.mp4` with SendUserFile, and in the reply list each
   scene in one line (what it shows + voiceover text) so the user can say
   "сцена 3: ..." precisely. Mention the main defaults you chose.
6. **Corrections.** Append the correction to `brief.md`, change only the
   affected fields in `plan.json`, regenerate only the affected scenes/voiceovers,
   re-assemble, deliver again. Keep the previous final as `final_vN.mp4`.
7. **Save.** Commit `brief.md`, `plan.json` and the final video(s) and push, so
   nothing is lost when the container is reclaimed.

Cost: Veo is billed per second of video. Always estimate first (see above). For more than ~6 scenes,
or any "сделай 10 вариантов"-type request, show the plan first and get a go-ahead.
Otherwise go straight through.

## plan.json

```json
{
  "title": "…",
  "aspect": "16:9",
  "style": "shared visual style appended to every Veo prompt",
  "voice": {"voice_id": "…", "name": "…", "model": "eleven_multilingual_v2",
            "stability": 0.5, "style": 0.0, "speed": 1.0},
  "veo": {"model": "veo-3.1-generate-preview", "resolution": "1080p",
          "negative": "text, subtitles, watermark, logo, distorted faces"},
  "scenes": [
    {"veo_prompt": "…", "voiceover": "…", "image": null, "notes": "why / what user asked"}
  ]
}
```

## Writing Veo prompts

Write in English (Veo follows English best), concrete and visual, one shot per
prompt. Structure: **subject + action, setting, camera, lighting/mood, style**.
- Camera language: "slow dolly-in", "aerial drone shot", "handheld close-up",
  "static wide shot", "35mm, shallow depth of field".
- Keep characters consistent across scenes: repeat the same detailed description
  (age, clothes, hair, colours) word for word in every prompt, plus `style`.
  For stronger consistency, pass the previous scene's last frame as `--image`
  (`ffmpeg -sseof -0.1 -i scene_01.mp4 -frames:v 1 last.png`).
- Veo generates its own sound. When there is a voiceover, describe only ambient
  sound ("ambient city noise, no dialogue, no music"); the voiceover is mixed on top.
  If the user wants characters to speak on screen, put the line in the prompt in
  quotes ('she says: "…"') and leave that scene's `voiceover` empty.
- Never ask for readable text/logos in frame; add titles later with ffmpeg if needed.
- If Veo refuses (safety filter), rephrase neutrally and retry once; tell the user if it still fails.

## Writing for ElevenLabs

- Default model `eleven_multilingual_v2` (good Russian). Use `eleven_v3` when the
  user wants strong emotion; v3 understands tags like `[whispers]`, `[laughs]`,
  `[excited]` inside the text.
- Pick the voice with `--list-voices` by gender/age/tone matching the brief; record
  the choice in `plan.json` and keep it for the whole project unless asked.
- Write numbers, abbreviations and foreign names the way they should be spoken
  ("2026" → "две тысячи двадцать шестой"). Use punctuation for pauses; "…" for a longer one.
- Voice direction: lower `stability` (0.3) = livelier, higher (0.7) = calmer and
  even; `speed` 0.9 slower, 1.1 faster.

## Common correction vocabulary

- "динамичнее" → faster camera moves, shorter phrases, speed 1.05–1.1, native volume up.
- "спокойнее/премиальнее" → slow camera, soft light, stability 0.65, speed 0.95.
- "голос другой" → offer 2–3 voices from the list as short samples (same sentence), let the user pick.
- "без звука Veo" → `assemble.py --native-volume 0`.
- "музыку" → ask the user for a track file (there is no music model connected); use `--music`.
