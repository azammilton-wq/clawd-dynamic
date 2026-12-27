"""Storyboard for the user: one picture per shot with the words spoken over it, one sheet per part."""
import json,textwrap
from PIL import Image,ImageDraw,ImageFont
W=json.load(open('projects/night-chests/audio/words.json'));OFF={1:0,2:29.62,3:59.72};B={**{k:0 for k in('01','07','11','14','15','17','19x','26','28','29','32','34x','36x')}}
F=lambda n,w='Bold':ImageFont.truetype(f'/usr/share/fonts/opentype/inter/Inter-{w}.otf',n)
for p in(1,2,3):
    sh=json.load(open(f'public/mc-preview/night/part{p}/plan.json'))['shots'];sh=[s for s in sh if s['shotId']!='13'];c=4;w,h,g,t=270,480,18,92;r=-(-len(sh)//c)
    S=Image.new('RGB',(c*(w+g)+g,84+r*(h+t+g)),'#15171c');d=ImageDraw.Draw(S);d.text((g,22),f'The Night Chests   Part {p} of 3',font=F(30),fill='white')
    for i,s in enumerate(sh):
        x,y=g+(i%c)*(w+g),84+(i//c)*(h+t+g);a,b=s['startSec']+OFF[p],s['endSec']+OFF[p]
        S.paste(Image.open(f"out/board/{s['shotId']}_{B.get(s['shotId'],1)}.png").convert('RGB').resize((w,h)),(x,y))
        q=' '.join(k['w'] for k in W if a-.12<=k['s']<b-.12);d.text((x,y+h+8),s['shotId'],font=F(17),fill='#ffd53b')
        for j,l in enumerate(textwrap.wrap(q,24)[:4]):d.text((x+32,y+h+8+j*20),l,font=F(16,'Medium'),fill='#e6e8ee')
    S.save(f'out/storyboard_part{p}.png')
