"""Script v2: cut the re-voiced lines (separate TTS calls) and override them in work/lines.json."""
import json, subprocess
d = json.load(open('work/v2_status.json'))
CALLS = {  # generation prompt prefix -> (audio file, speaker, line ids in order)
    '[hurried': ('v2_boruzdin', 'BORUZDIN', ['B1']),
    '[grudgingly': ('v2_grig', 'GRIG', ['G3']),
    '[cheerfully': ('v2_aziz', 'AZIZ', ['A1', 'A2', 'A4']),
    'Бай': ('v2_narr', 'NARR', ['N4', 'N13']),
}
out = json.load(open('work/lines.json'))
for m in d['media']:
    if m.get('kind') != 'audio':
        continue
    key = [k for k in CALLS if m['prompt'].startswith(k)][0]
    fn, S, ids = CALLS[key]
    parts = [p for p in m['prompt'].split('\n\n') if p.strip()]
    w = m['words']; i = 0
    for lid, txt in zip(ids, parts):
        n = len(txt.split()); ws = w[i:i + n]; i += n
        real = []; depth = 0
        for x in ws:
            t = x['text']
            if t.startswith('['): depth = 1
            if depth == 0: real.append(x)
            if t.endswith(']'): depth = 0
        st = max(0, real[0]['start'] - 0.06); en = real[-1]['end'] + 0.12
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', f'{st:.3f}', '-to', f'{en:.3f}', '-i',
                        f'assets/audio/{fn}.mp3', '-ac', '1', '-ar', '48000', f'work/lines/{lid}.wav'], check=True)
        out[lid] = {'speaker': S, 'dur': round(en - st, 3),
                    'words': [{'t': x['text'], 's': round(x['start'] - st, 3), 'e': round(x['end'] - st, 3)} for x in real]}
        print(lid, out[lid]['dur'], ' '.join(x['t'] for x in out[lid]['words'])[:70])
json.dump(out, open('work/lines.json', 'w'), ensure_ascii=False, indent=0)
