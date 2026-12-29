"""Script v3: cut the comedy lines into work/lines/3*.wav (slightly sped up) and add them to work/lines.json."""
import json, os, subprocess
TEMPO = {'NARR': 1.1, 'GRIG': 1.12, 'MATVEY': 1.06, 'AZIZ': 1.06, 'ZHORA': 1.05, 'BORUZDIN': 1.08, 'MERT': 1.05}
WHO = {'Xenia': ('NARR', 'N'), 'Vishnevski': ('MATVEY', 'M'), 'Alexei': ('GRIG', 'G'), 'Miron': ('AZIZ', 'A'),
       'Joker': ('ZHORA', 'Z'), 'Anton': ('BORUZDIN', 'B'), 'Amin': ('MERT', 'T')}
d = json.load(open('assets/audio/tts_status_v3.json'))
os.makedirs('work/lines', exist_ok=True)
p = 'work/lines.json'
out = json.load(open(p)) if os.path.exists(p) else {}
script = []
for m in d['media']:
    S, c = [v for k, v in WHO.items() if m['voice']['name'].startswith(k)][0]
    w = m['words']; i = 0
    for n, txt in enumerate([x for x in m['prompt'].split('\n\n') if x.strip()], 1):
        lid = f'3{c}{n}'; k = len(txt.split()); ws = w[i:i + k]; i += k
        real, depth = [], 0
        for x in ws:
            if x['text'].startswith('['): depth = 1
            if not depth: real.append(x)
            if x['text'].endswith(']'): depth = 0
        nxt = w[i]['start'] if i < len(w) else 1e9
        st = max(0, real[0]['start'] - 0.05); en = min(real[-1]['end'] + 0.12, nxt + 0.02)
        q = TEMPO[S]
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', f'{st:.3f}', '-to', f'{en:.3f}', '-i',
                        f'assets/audio/v3_{S.lower()}.mp3', '-af',
                        f'atempo={q},silenceremove=stop_periods=-1:stop_duration=0.45:stop_threshold=-42dB:stop_silence=0.3',
                        '-ac', '1', '-ar', '48000', f'work/lines/{lid}.wav'], check=True)
        dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of',
                                             'csv=p=0', f'work/lines/{lid}.wav']))
        out[lid] = {'speaker': S, 'dur': round(dur, 3)}
        script.append({'id': lid, 'speaker': S, 'text_v3': txt})
        print(lid, round(dur, 2), round(st, 2), txt[:60])
json.dump(out, open(p, 'w'), ensure_ascii=False, indent=0)
json.dump(script, open('work/script3_lines.json', 'w'), ensure_ascii=False, indent=1)
