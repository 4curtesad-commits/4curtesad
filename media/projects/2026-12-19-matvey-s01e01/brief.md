# Матвей строит — серия 1 «Почти такой же бетон»

Сценарий: `script.json` (40 кадров, 43 реплики, 5 титров).
ElevenLabs flow: i4YJ1LnMYqf6C2rmyfKv

## Подход: гибрид
- Арт: фоны, вставки и персонажи сгенерированы в gemini-nano-banana-3 (2K),
  персонажи на прозрачном фоне: в полный рост (`<имя>.png`) и по грудь
  (`mcu_<имя>.png`), плюс вариант с открытым ртом (`mcu_<имя>_open.png`)
  для синхронизации губ.
- Анимация: `episode/` (Python + Pillow + ffmpeg): камера по фону, движение
  персонажей, синхронизация рта по громкости реплики, дым, частицы,
  цветокоррекция, титры.
- Голоса: eleven_v4, один вызов на персонажа; реплики нарезаются по таймингам
  слов (`episode/split_lines.py`).

  | Персонаж | Голос |
  |---|---|
  | Рассказчик | Xenia |
  | Матвей | Vishnevski |
  | Григорьич | Alexei |
  | Азиз | Miron |
  | Мерт | Amin |
  | Жора | Joker |

- Музыка: eleven_music_v2_5 (тема 90 с и финал 30 с). Звуковые эффекты: eleven_text_to_sound_v3.

## Сборка
```
cd media/projects/2026-12-19-matvey-s01e01
python3 episode/split_lines.py        # work/lines/*.wav + work/lines.json
cd episode
python3 render.py preview K01 K02     # контактный лист кадров
python3 render.py video [K..]         # work/seg/Kxx.mp4
python3 render.py audio               # диалоги + атмосфера + музыка/звуки
python3 render.py final               # ../final.mp4
```
Оригиналы PNG лежат в `assets/raw/` (не в git); в git хранятся WebP-копии
в `assets/web/`, рендерер берёт их автоматически.

## Где что править
- Длительность и порядок кадров, привязка реплик: `SEGS` в `episode/shots.py`.
- Кадр по отдельности: функция `kNN` в `episode/shots.py`.
- Громкость звуков и их места: `SFX` в `episode/render.py`.

## Расход кредитов (≈)
| Статья | Кредиты |
|---|---|
| Картинки: 31 шт. + 5 «рот открыт» | ≈ 6 500 |
| Озвучка | ≈ 1 360 |
| Музыка | 900 |
| Звуковые эффекты | ≈ 100 |
| **Итого за серию** | **≈ 8 900** |

## 2026-12-21 — правка сюжета (сценарий v2, ещё не отрендерен)
- Азиз больше не начальник участка, а «бай» — старший над рабочими-мигрантами;
  дань требует за то, чтобы «его ребята» работали у Матвея.
- Новый персонаж: Боруздин, начальник участка (лысый, глаза навыкате, борода).
  Новый кадр K08 — Боруздин знакомит Матвея с Азизом и убегает на звонок;
  K08A — рассказчица объясняет, кто такой бай (N4), Азиз начинает разговор (A1).
- Изменены реплики G3, A1, A2, A4, N13 (рабочие Азиза показаны с хорошей стороны).
- Для рендера нужны: арт Боруздина (в полный рост, по грудь, рот открыт),
  его голос, переозвучка изменённых реплик.

### 2026-12-21 — v2 rendered (cheap, current style)
- Boruzdin: `boruzdin.png` (full body), `mcu_boruzdin.png` (MCU); voice **Anton** `QCiPiWANTsij5BJhlGio`.
- Re-voiced B1, G3, A1, A2, A4, N4, N13 → `assets/audio/v2_*.mp3`, cut by `episode/split_lines_v2.py`
  (run after `split_lines.py`; it overrides those ids in `work/lines.json`).
- New shots K08 (Boruzdin introduces Aziz, rushes out right) and K08A (Aziz rises from the chair). Phone label: «Азиз — бай».
- Mouth-open image for Boruzdin was still pending at delivery; when `mcu_boruzdin_open.png` appears, re-render K08 and `final`.
- Spent ≈ 1,150 credits (3 images × 229, TTS ≈ 440). Episode now 4:24.

### 2026-12-29: v3, comedy cut (user: v2 was boring; wants a hook, trade jokes, energy, no Americanisms)
- Script: `script_v3.json` (v2 stays in `script.json`, still loaded by `episode/shots.py` for its helpers). Shots: `episode/shots3.py` (S01..S52), used by `render.py`.
- Cold open on the bubbling concrete → freeze frame → title → «Четырьмя часами раньше». Flashbacks and explanatory narration removed.
- Style rules: hard cuts, 1–5 s shots, punch-in on punchlines, music drops out for the joke, joke name plates, «Отставание от графика: 21 день» counter (20 at the end).
- Wording: never «красный график»; say «отставание», «срыв сроков», «сроки горят».
- Rebuild: `split_lines.py`, `split_lines_v2.py`, `split_lines_v3.py`, then `render.py video | audio | final`.
- New art: emotion variants `mcu_{zhora_panic,aziz_angry,grig_moved,matvey_skept}`, `mcu_boruzdin_open`; font Russo One (OFL).

### 2026-12-30: vertical parts
- `episode/shots_v.py` + `episode/render_v.py`: 1080x1920 re-staging of the v3 cut in 3 parts (S01–S13, S14–S32, S33–S52), word-by-word captions, audio taken from `final.mp4`.
- Rebuild: `render_v.py video`, then `render_v.py parts` → `shorts/`. Posting texts: `shorts/README.md`.
