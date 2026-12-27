"""The four skins of this story. Run from the engine folder. The dad and the zombie share the torn teal shirt, blue trousers and the red scarf."""
import sys;sys.path.insert(0,'/home/user/clawd-dynamic/projects/block-stories/kit')
from skins import skin,D
from PIL import Image
import random
def edit(n,f):
    p=D+f'knock_{n}.png';I=Image.open(p).convert('RGBA');R=random.Random(4)
    def r(x,y,w,h,c,j=6):
        c=tuple(int(c[i:i+2],16) for i in(1,3,5))
        for a in range(w):
            for b in range(h):
                q=R.randint(-j,j);I.putpixel((x+a,y+b),tuple(max(0,min(255,v+q)) for v in c)+(255,))
    f(r,I);I.save(p)
def scarf(r):
    red,dk,cr='#d42a2c','#a81c22','#f3e3c0'
    for x,w in((16,4),(20,8),(28,4),(32,8)):r(x,36,w,2,red);r(x,38,w,1,dk)
    r(20,32,8,4,red);r(25,39,2,5,red);r(25,42,2,1,cr);r(25,44,2,1,dk)
Z,ZD,SH,TR='#5f9a4c','#48793a','#2a9d9f','#4a48a8'
skin(D+'knock_zed.png',Z,Z,SH,'#1f7f82',TR,'#5a5a66','#16210f',seed=7)
def zed(r,I):
    for x in range(32,64):            # bald: no hat layer
        for y in range(0,16):I.putpixel((x,y),(0,0,0,0))
    r(0,8,32,8,Z);r(8,0,16,8,Z);r(8,8,8,1,ZD)
    for x in(9,13):r(x,11,2,1,ZD,2);r(x,12,2,1,'#12190e',0)
    r(10,12,1,1,'#eef7d8',0);r(13,12,1,1,'#eef7d8',0)      # a small light in each eye makes him gentle
    r(11,13,2,1,ZD,2);r(10,14,4,1,'#2f5226',0);r(3,10,2,2,ZD);r(20,11,2,2,ZD);r(27,9,3,2,ZD)
    for bx,by in((40,16),(32,48)):     # bare green forearms, torn sleeves
        for k in range(4):
            r(bx+k*4,by+10,4,6,Z)
            for q in range(4):r(bx+k*4+q,by+10,1,(q*7+k*3)%3,SH)
        r(bx+8,by,4,4,Z)
    r(22,29,3,2,ZD);r(20,31,2,1,Z);r(34,26,2,3,Z);r(18,30,2,2,Z)
    r(5,25,2,2,Z);r(20,58,2,2,Z);scarf(r)
edit('zed',zed)
HU,HD='#a8321f','#8a2617'
skin(D+'knock_dad.png',HU,'#efc09a',SH,'#1f7f82',TR,'#5a5a66','#3b5f3a',seed=8)
def dad(r,I):
    r(8,14,8,2,HU);r(8,13,1,1,HU);r(15,13,1,1,HU);r(11,14,2,1,'#8f4636',0)      # short red beard round a smile
    for x in(0,16):r(x,14,8,2,HU)
    for x in range(32,64):
        for y in range(14,16):I.putpixel((x,y),(0,0,0,0))
    scarf(r)
edit('dad',dad)
for n,tr,pl in(('guard','#7e8894','#3f6fb5'),('captain','#e2b33c','#b03a3a')):
    skin(D+f'knock_{n}.png','#5b4330','#e3b08c','#39537c','#8f98a3','#3c4250','#2b2f38','#3a2f28',seed=9)
    def g(r,I,tr=tr,pl=pl):
        S,SD='#b9c2cc','#8b95a1'
        r(40,0,8,8,S)
        for x in(32,48,56):r(x,8,8,7,S);r(x,8,8,1,SD);r(x,14,8,1,SD)
        r(40,8,8,3,S);r(40,10,8,1,SD);r(40,11,1,4,S);r(47,11,1,4,S);r(43,11,2,2,S,3);r(42,0,4,8,pl);r(59,8,2,6,pl);r(43,8,2,2,pl)
        for x,w in((16,4),(20,8),(28,4),(32,8)):r(x,36,w,7,S);r(x,36,w,1,SD);r(x,43,w,1,tr)
        r(20,32,8,4,S);r(23,38,2,3,tr,3)
        for ox,oy in((40,32),(48,48)):
            r(ox+4,oy,4,4,S)
            for k in range(4):r(ox+k*4,oy+4,4,3,S);r(ox+k*4,oy+7,4,1,SD)
    edit(n,g)
