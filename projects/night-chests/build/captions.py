"""Word-synced captions (2 to 3 words, key words yellow) and the part label, as one .ass file per part."""
import json
from pathlib import Path
D=Path('projects/night-chests/audio');W=json.load(open(D/'words.json'));PARTS={1:(0,29.62),2:(29.62,59.72),3:(59.72,87.0)}
HOT='TOMORROW EMPTY FIRE NOTHING AROUND SEVEN SEA ROPE SAME'.split()
T=lambda t:f'{int(t//3600)}:{int(t//60%60):02d}:{t%60:05.2f}'
for p,(a,b) in PARTS.items():
    w=[x for x in W if a<=x['s']<b];G=[];g=[]
    for i,x in enumerate(w):
        g.append(x);n=w[i+1] if i+1<len(w) else None
        if not n or len(g)==3 or x['w'][-1] in '.,' or n['s']-x['e']>.35 or len(' '.join(y['w'] for y in g))+len(n['w'])>15:G.append(g);g=[]
    L=[]
    for i,g in enumerate(G):
        s=g[0]['s']-a;e=min(g[-1]['e']-a+.25,G[i+1][0]['s']-a if i+1<len(G) else b-a)
        t=' '.join(('{\\c&H3BD5FF&}'+c+'{\\c&HFFFFFF&}' if c.strip('.,') in HOT else c) for c in(y['w'].upper().rstrip('.,') for y in g))
        L.append(f"Dialogue: 1,{T(s)},{T(e)},Cap,,0,0,0,,{{\\pos(480,1310)\\fscx88\\fscy88\\t(0,70,\\fscx100\\fscy100)}}{t}")
    L.append(f"Dialogue: 2,{T(0)},{T(2.4)},Part,,0,0,0,,{{\\pos(480,250)\\fad(0,250)}}PART {p} OF 3")
    (D/f'cap{p}.ass').write_text("""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Cap,Inter ExtraBold,88,&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,0,0,0,0,100,100,0,0,1,8,5,5,40,40,40,1
Style: Part,Inter ExtraBold,54,&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,0,0,0,0,100,100,3,0,1,6,3,5,40,40,40,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""+'\n'.join(L)+'\n');print(p,len(G),'captions, longest',max(len(' '.join(y['w'] for y in g)) for g in G))
