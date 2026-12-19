import json,subprocess
s=json.load(open('script.json'));d=json.load(open('assets/audio/tts_status.json'))
spk={'NARR':'narr','MATVEY':'matvey','GRIG':'grig','AZIZ':'aziz','MERT':'mert','ZHORA':'zhora'}
voice2spk={'Xenia':'NARR','Vishnevski':'MATVEY','Alexei':'GRIG','Miron':'AZIZ','Amin':'MERT','Joker':'ZHORA'}
out={}
for m in d['media']:
    S=[v for k,v in voice2spk.items() if m['voice']['name'].startswith(k)][0]
    ids=[l['id'] for l in s['lines'] if l['speaker']==S]
    lines=[l for l in m['prompt'].split('\n\n') if l.strip()]
    w=m['words'];i=0
    for lid,txt in zip(ids,lines):
        n=len(txt.split()); ws=w[i:i+n]; i+=n
        real=[];depth=0
        for x in ws:
            t=x['text']
            if t.startswith('['): depth=1
            if depth==0: real.append(x)
            if t.endswith(']'): depth=0
        st=max(0,real[0]['start']-0.06); en=real[-1]['end']+0.12
        f=f'work/lines/{lid}.wav'
        subprocess.run(['ffmpeg','-y','-loglevel','error','-ss',f'{st:.3f}','-to',f'{en:.3f}','-i',f'assets/audio/{spk[S]}.mp3','-ac','1','-ar','48000',f],check=True)
        out[lid]={'speaker':S,'dur':round(en-st,3),'words':[{'t':x['text'],'s':round(x['start']-st,3),'e':round(x['end']-st,3)} for x in real]}
json.dump(out,open('work/lines.json','w'),ensure_ascii=False,indent=0)
for k,v in out.items(): print(k,v['dur'],' '.join(x['t'] for x in v['words'])[:50])
