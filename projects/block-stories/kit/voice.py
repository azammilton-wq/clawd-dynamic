"""Voice for every part of SCRIPTS.md, with the time of every word. Finished parts are kept, so credits are spent once.
usage (from the engine folder): python3 voice.py <SCRIPTS.md> [story:part ...]"""
import re,json,base64,sys,subprocess,requests
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
MAX=28.55;VOICE='TX3LPaxmHKxFdv7VOQHJ';env=Path('.env');key=env.read_text().split('=')[1].strip() if env.exists() else 'unset'
J=[]
for s in open(sys.argv[1]).read().split('\n## ')[1:]:
    for l in s.split('\n'):
        if m:=re.match(r'P(\d) \|(.*)',l):J.append((s.split(' | ')[0],m[1],[x.strip() for x in m[2].split('|')]))
want=sys.argv[2:]
def one(j):
    slug,p,B=j;D=Path(f'projects/{slug}/audio');D.mkdir(parents=True,exist_ok=True);raw=D/f'raw{p}.mp3'
    if not raw.exists() or f'{slug}:{p}' in want:
        r=requests.post(f'https://api.elevenlabs.io/v1/text-to-speech/{VOICE}/with-timestamps?output_format=mp3_44100_128',headers={'xi-api-key':key},json={'text':' '.join(B),'model_id':'eleven_multilingual_v2','seed':11,'voice_settings':{'stability':.42,'similarity_boost':.75,'style':.25,'speed':1.13}},timeout=110)
        if r.status_code!=200:return f'{slug} {p} FAILED {r.status_code} {r.text[:160]}'
        d=r.json();raw.write_bytes(base64.b64decode(d['audio_base64']));(D/f'align{p}.json').write_text(json.dumps(d['alignment']))
    a=json.loads((D/f'align{p}.json').read_text());W=[];w='';s=e=0
    for c,x,y in zip(a['characters']+[' '],a['character_start_times_seconds']+[0],a['character_end_times_seconds']+[0]):
        if c.isspace():
            if w:W.append([w,s,e]);w=''
        else:
            if not w:s=x
            w+=c;e=y
    # cut the silence at both ends, then speed up a touch only if the part is too long
    t0=max(0,W[0][1]-.04);dur=W[-1][2]+.22-t0;k=max(1,dur/MAX);n=round(dur/k*30);W=[{'w':w,'s':round((s-t0)/k,3),'e':round((e-t0)/k,3)} for w,s,e in W]
    subprocess.run(['ffmpeg','-y','-v','error','-ss',f'{t0:.3f}','-t',f'{dur:.3f}','-i',str(raw),'-af',f'atempo={k:.4f},apad','-t',f'{n/30:.4f}','-ar','48000','-ac','1',str(D/f'voice{p}.wav')],check=True)
    L=[];i=0
    for b in B:c=len(b.split());L.append({'text':b,'s':W[i]['s'],'e':W[i+c-1]['e']});i+=c
    (D/f'words{p}.json').write_text(json.dumps({'frames':n,'seconds':round(n/30,3),'words':W,'lines':L}));return f'{slug} {p} {n/30:.2f}s speed x{k:.3f}'
if __name__=='__main__':
    for r in ThreadPoolExecutor(2).map(one,[j for j in J if not want or f'{j[0]}:{j[1]}' in want]):print(r,flush=True)
