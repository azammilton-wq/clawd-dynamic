"""Word-synced captions (two or three words at a time) and the title, as an .ass file."""
import json
from pathlib import Path
T=lambda t:f'{int(t//3600)}:{int(t//60%60):02d}:{t%60:05.2f}'
OUTRO=2.8  # seconds the subscribe button shows at the end
def button(end,text):
    """a red button that pops in near the top, where the title sat, while the story runs on into its loop"""
    a,b=T(end-OUTRO),T(end);W=len(text)*33+110;h=104;q=h//2;k=29;pop="\\fscx20\\fscy20\\t(0,130,\\fscx110\\fscy110)\\t(130,230,\\fscx100\\fscy100)\\t(1300,1420,\\fscx107\\fscy107)\\t(1420,1560,\\fscx100\\fscy100)"
    pill=f"m {q} 0 l {W-q} 0 b {W-q+k} 0 {W} {q-k} {W} {q} b {W} {q+k} {W-q+k} {h} {W-q} {h} l {q} {h} b {q-k} {h} 0 {q+k} 0 {q} b 0 {q-k} {q-k} 0 {q} 0"
    return [f"Dialogue: 3,{a},{b},Sub,,0,0,0,,{{\\pos(540,250)\\1c&H1E1EE6&\\3c&HFFFFFF&\\bord5\\shad4{pop}\\p1}}{pill}{{\\p0}}",f"Dialogue: 4,{a},{b},Sub,,0,0,0,,{{\\pos(540,250){pop}}}{text}"]
def make(slug,n,title,N):
    D=Path(f'projects/{slug}/audio');w=json.loads((D/f'words{n}.json').read_text())['words'];end=N/30;G=[];g=[]
    for i,x in enumerate(w):
        g.append(x);m=w[i+1] if i+1<len(w) else None
        if not m or len(g)==3 or x['w'][-1] in '.,?' or m['s']-x['e']>.35 or len(' '.join(y['w'] for y in g))+len(m['w'])>15:G.append(g);g=[]
    hot=lambda c:c.strip('.,?').isupper() and len(c.strip('.,?'))>2;L=[]
    for i,g in enumerate(G):
        s=g[0]['s'];e=min(g[-1]['e']+.25,G[i+1][0]['s'] if i+1<len(G) else end)
        t=' '.join('{\\c&H3BD5FF&}'+y['w'].upper().rstrip('.,')+'{\\c&HFFFFFF&}' if hot(y['w']) else y['w'].upper().rstrip('.,') for y in g)
        L.append(f"Dialogue: 1,{T(s)},{T(e)},Cap,,0,0,0,,{{\\pos(480,1310)\\fscx88\\fscy88\\t(0,70,\\fscx100\\fscy100)}}{t}")
    L+=[f"Dialogue: 2,{T(0)},{T(2.6)},Title,,0,0,0,,{{\\pos(540,215)\\fad(0,250)}}{title.upper()}",f"Dialogue: 2,{T(0)},{T(2.6)},Part,,0,0,0,,{{\\pos(540,285)\\fad(0,250)}}PART {n} OF 3"]
    L+=button(end,"SUBSCRIBE FOR MORE STORIES" if int(n)==3 else f"SUBSCRIBE FOR PART {int(n)+1}")
    f=D/f'cap{n}.ass';f.write_text("""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Cap,Inter ExtraBold,88,&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,0,0,0,0,100,100,0,0,1,8,5,5,40,40,40,1
Style: Title,Inter ExtraBold,56,&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,0,0,0,0,100,100,1,0,1,6,3,5,40,40,40,1
Style: Part,Inter ExtraBold,40,&H003BD5FF,&H00FFFFFF,&H00101010,&H80000000,0,0,0,0,100,100,3,0,1,5,3,5,40,40,40,1
Style: Sub,Inter ExtraBold,50,&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,0,0,0,0,100,100,0,0,1,0,0,5,40,40,40,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""+'\n'.join(L)+'\n');return f
