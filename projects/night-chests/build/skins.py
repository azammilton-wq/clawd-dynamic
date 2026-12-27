"""Original 64x64 skins for the two children."""
from PIL import Image
import random
def skin(out,hair,skin_,coat,trim,trousers,boots,eye,hood=None,seed=1):
    I=Image.new('RGBA',(64,64),(0,0,0,0));R=random.Random(seed)
    def h(c):return tuple(int(c[i:i+2],16) for i in(1,3,5))
    def fill(x,y,w,H,c,j=7):
        c=h(c)
        for a in range(w):
            for b in range(H):
                n=R.randint(-j,j);I.putpixel((x+a,y+b),tuple(max(0,min(255,v+n)) for v in c)+(255,))
    # head
    fill(8,0,8,8,hair);fill(16,0,8,8,skin_)
    for x in(0,16,24):fill(x,8,8,8,hair)
    fill(8,8,8,8,skin_,4);fill(8,8,8,2,hair);fill(8,10,1,2,hair);fill(15,10,1,2,hair)
    for x in(0,16):fill(x+(5 if x==0 else 0),12,3,4,skin_,4)
    for x,p in((9,10),(13,12)):
        fill(x,12,2,1,'#ffffff',0);fill(10 if x==9 else 13,12,1,1,eye,0)
    fill(11,13,2,1,'#e0a07c',2);fill(11,14,2,1,'#a8553f',0);fill(9,13,1,1,'#eda088',0);fill(14,13,1,1,'#eda088',0)
    # hat layer: fringe and back hair (or hood)
    c=hood or hair;fill(40,0,8,8,c)
    fill(56,8,8,8,c);fill(32,8,8,6 if not hood else 8,c);fill(48,8,8,6 if not hood else 8,c)
    for i in range(8):fill(40+i,8,1,2 if i in(0,7) else 1,c)
    # body
    for x,w in((20,8),(16,4),(28,4),(32,8)):fill(x,20,w,12,coat);fill(x,30,w,1,trim,3)
    fill(20,16,8,4,coat);fill(28,16,8,4,coat)
    fill(23,20,2,11,trim,3)
    for y in(22,25,28):fill(25,y,1,1,'#fff4c8',0)
    # arms
    for bx,by in((40,16),(32,48)):
        fill(bx+4,by,4,4,coat);fill(bx+8,by,4,4,skin_)
        for k in range(4):fill(bx+k*4,by+4,4,9,coat);fill(bx+k*4,by+12,4,1,trim,3);fill(bx+k*4,by+13,4,3,skin_,4)
    # legs
    for bx,by in((0,16),(16,48)):
        fill(bx+4,by,4,4,trousers);fill(bx+8,by,4,4,boots)
        for k in range(4):fill(bx+k*4,by+4,4,8,trousers);fill(bx+k*4,by+12,4,4,boots)
    I.save(out)
D='mc-assets/custom/skins/wide/'
skin(D+'ruby.png','#b5381f','#f2c39b','#f4bf2a','#d99412','#2f6f73','#7a3b22','#2f6f4a',seed=3)
skin(D+'pim.png','#3a2a1e','#c98f66','#3f7f4f','#dfe7d0','#4a4f6a','#2e2622','#3b2417',seed=5)
