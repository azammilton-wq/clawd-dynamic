"""Skins for the well story (run from the engine folder): Pim with a plaster on his brow (his copies do not have it!), the grinning copy, mom."""
import sys;sys.path.insert(0,'/home/user/clawd-dynamic/projects/block-stories/kit')
from skins import skin,D
from PIL import Image
P=Image.open(D+'pim.png').convert('RGBA')
def px(I,x,y,c):I.putpixel((x,y),tuple(int(c[i:i+2],16) for i in(1,3,5))+(255,))
a=P.copy()
for x in(12,13,14):
    for y in(10,11):px(a,x,y,'#fff6ea' if x!=13 else '#ff9d8a')
a.save(D+'well_pim.png')
b=P.copy()
for x in range(9,15):px(b,x,14,'#ffffff')
px(b,9,13,'#7a2f28');px(b,14,13,'#7a2f28')
for x in range(10,14):px(b,x,15,'#7a2f28')
b.save(D+'well_grin.png')
skin(D+'well_mom.png','#4a2c1c','#f0c8a0','#c9573a','#f6ead0','#a8432c','#5a3a26','#3f8f4a',seed=5)
m=Image.open(D+'well_mom.png').convert('RGBA')
for x in range(21,27):
    for y in range(23,32):px(m,x,y,'#f6ead0' if (x+y)%7 else '#e6d5b2')
for x in range(4,8):
    for y in range(20,26):px(m,x,y,'#f2e4c6')          # apron on the front of the legs
for x in range(20,24):
    for y in range(52,58):px(m,x,y,'#f2e4c6')
for x in range(32,40):
    for y in range(36,41):px(m,x,y,'#4a2c1c')            # long hair down the back (jacket layer)
px(m,11,14,'#b8463c');px(m,12,14,'#b8463c')
m.save(D+'well_mom.png')
