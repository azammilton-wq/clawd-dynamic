"""The Last Fire: skins, worlds and small helpers. The shots are in story.py."""
import sys;sys.path.insert(0,'/home/user/clawd-dynamic/projects/block-stories/kit')
from kit import *
import skins
from PIL import Image
SLUG='fire';D=str(SKINS)+'/'
# ------------------------------------------------------------------ skins
def px(I,x,y,w,h,c,j=5,R=random.Random(4)):
    c=tuple(int(c[i:i+2],16) for i in(1,3,5))
    for a in range(w):
        for b in range(h):n=R.randint(-j,j);I.putpixel((x+a,y+b),tuple(max(0,min(255,v+n)) for v in c)+(255,))
def make_skins():
    SK='#f3c9a0'
    # summer: straw hair, thin white shirt with gold, bare arms and feet
    k=D+'fire_kid.png';skins.skin(k,'#f2dc86','#f7cfa4','#fbf7ea','#f0b93a','#f5eedb','#f7cfa4','#2f8fd8',seed=5);I=Image.open(k)
    for bx,by in((40,16),(32,48)):
        for q in range(4):px(I,bx+q*4,by+7,4,8,'#f7cfa4',4);px(I,bx+q*4,by+6,4,1,'#f0b93a',4)
    for bx,by in((0,16),(16,48)):
        for q in range(4):px(I,bx+q*4,by+4,4,5,'#f5eedb');px(I,bx+q*4,by+8,4,1,'#f0b93a',4);px(I,bx+q*4,by+9,4,7,'#f7cfa4',4)
    for y in(22,25,28):px(I,25,y,1,1,'#f0b93a',0)
    I.save(k)
    # Ruby with the scarf (over her coat), and Ruby without a coat for the last scenes
    I=Image.open(D+'ruby.png').convert('RGBA')
    for x,w in((16,4),(20,8),(28,4),(32,8)):
        for r,c in((0,'#2f6fd0'),(1,'#f4f1e6'),(2,'#2f6fd0')):px(I,x,36+r,w,1,c,6)
    for r in range(3,10):px(I,21,36+r,2,1,'#2f6fd0' if r%3 else '#f4f1e6',6)
    I.save(D+'fire_ruby.png')
    k=D+'fire_rubys.png';I=Image.open(D+'ruby.png').convert('RGBA')
    for x,w in((20,8),(16,4),(28,4),(32,8)):px(I,x,20,w,12,'#3fa7a0');px(I,x,30,w,1,'#f4d35e',3)
    for bx,by in((40,16),(32,48)):
        px(I,bx+4,by,4,4,'#3fa7a0')
        for q in range(4):px(I,bx+q*4,by+4,4,3,'#3fa7a0');px(I,bx+q*4,by+7,4,9,SK,4)
    I.save(k)
make_skins()
CAST=['ruby','ruby0','rubys','kid']+[f'v{i}' for i in range(6)]+[f'p{i}' for i in range(6)]+['trav','cow','sheep','hen']
JOBS=['farmer','weaponsmith','librarian','fisherman','butcher','mason']
def cast(w):
    w.mob('ruby','player','fire_ruby').mob('ruby0','player','ruby').mob('rubys','player','fire_rubys').mob('kid','player','fire_kid')
    for i,j in enumerate(JOBS):w.villager(f'v{i}','snow',j)
    for i,j in enumerate(JOBS):w.villager(f'p{i}','plains',j)
    w.villager('trav','desert','cartographer').mob('cow','cow').mob('sheep','sheep').mob('hen','chicken','chicken_temperate')
    w.items=['filled_map','wooden_sword','oak_log','flint_and_steel','dandelion','poppy','spruce_log','coal','string','red_tulip'];return w
# ------------------------------------------------------------------ town and hall
def disc(w,y,r,b,r0=-1,cx=0,cz=0):
    for z in range(-int(r)-1,int(r)+2):
        run=None
        for x in range(-int(r)-1,int(r)+3):
            q=r0<math.hypot(x,z)<=r
            if q and run is None:run=x
            if not q and run is not None:w.fill((cx+run,y,cz+z),(cx+x-1,y,cz+z),b);run=None
HOMES=[(-17,-6),(17,-7),(-19,8),(19,8),(-14,-22),(21,-24),(-27,-24),(33,-27),(0,17),(-30,-4),(31,-5)]
def town(id,preset,green=False,hallonly=False):
    w=World(id,preset,seed=3);R=w.r;G='grass_block' if green else 'snow_block'
    w.fill((-46,-4,-46),(46,-2,32),'dirt').fill((-46,-1,-46),(46,-1,32),G)
    # hall: floor, sunken hearth, round wall, windows, door, cone roof
    disc(w,-1,7.4,'spruce_planks');disc(w,-1,3.3,'stone_bricks');disc(w,-1,2.2,'polished_andesite')
    w.fill((-1,-1,-1),(1,-1,1),'coal_block')
    for a in((-1,-1,0),(1,-1,0),(0,-1,-1),(0,-1,1)):w.block(a,'stripped_dark_oak_log[axis=x]')
    for x in range(-2,3):
        for z in range(-2,3):
            if max(abs(x),abs(z))==2:w.block((x,0,z),'stone_brick_slab[type=bottom]' if abs(x)+abs(z)<4 else 'cobblestone')
    for y in range(0,6):disc(w,y,7.6,['cobblestone','stone_bricks','stone_bricks','stone_bricks','stone_bricks','stripped_dark_oak_log'][y],6.6)
    for _ in range(70):
        a=R.random()*6.283;x,z=round(math.cos(a)*7.2),round(math.sin(a)*7.2);y=R.randint(1,4)
        if 6.6<math.hypot(x,z)<=7.6:w.block((x,y,z),R.choice(['cracked_stone_bricks','cobblestone','mossy_stone_bricks' if green else 'cracked_stone_bricks']))
    for x,z in((-5,-5),(5,-5),(-5,5),(5,5)):w.fill((x,0,z),(x,5,z),'dark_oak_log')
    for k in range(8):disc(w,6+k,8.6-k*1.12,'dark_oak_planks',7.0-k*1.12)
    w.fill((-6,5,0),(6,5,0),'stripped_dark_oak_log[axis=x]').fill((0,5,-6),(0,5,6),'stripped_dark_oak_log[axis=z]')
    if not green:
        for k in range(8):disc(w,7+k,8.6-k*1.12,'snow_block',7.4-k*1.12)
    for s in((-1,1,7),(1,3,7)),:w.fill(*s,'glass')
    w.fill((0,1,7),(0,3,7),'glass').fill((-1,2,7),(1,2,7),'glass')
    for sx in(-7,7):w.fill((sx,1,-1),(sx,2,1),'glass')
    for sx in(-4,4):w.fill((sx,1,-6),(sx,2,-6),'glass')
    w.fill((-1,0,-8),(1,3,-7),'dark_oak_log').fill((0,0,-8),(0,1,-8),'air');w.door(0,0,-7,'south','spruce')
    if not hallonly:
        for i,(x,z) in enumerate(HOMES):
            w.house(x,z,wall=['birch_planks','spruce_planks','white_terracotta','stripped_spruce_log'][i%4],log='dark_oak_log' if i%2 else 'spruce_log',roof=['dark_oak','spruce','deepslate_tile'][i%3],wood='spruce',lit=False)
            w.block((x-1,2,z-1),'air')
            if green:
                w.fill((x-3,0,z-1),(x-2,0,z-1),R.choice(['azure_bluet','poppy','oxeye_daisy'])).fill((x+2,0,z-1),(x+3,0,z-1),R.choice(['dandelion','red_tulip','cornflower']))
            else:
                for k in range(4):w.fill((x-4,5+k,z-1+k),(x+4,5+k,z-1+k),'snow_block').fill((x-4,5+k,z+7-k),(x+4,5+k,z+7-k),'snow_block')
                w.fill((x-4,9,z+3),(x+4,9,z+3),'snow_block')
                w.fill((x-4,0,z-1),(x-1,0,z-1),'snow_block').fill((x+1,0,z-1),(x+4,0,z-1),'snow_block').fill((x-4,0,z),(x-4,0,z+7),'snow_block').fill((x+4,0,z),(x+4,0,z+7),'snow_block')
        for x,z,h in((-9,-14,6),(9,-15,7),(-24,-13,7),(25,-14,8),(-10,12,8),(10,13,7),(-36,-18,8),(37,-16,9),(-34,10,9),(36,12,8),(-8,-30,6),(12,-34,8),(-22,-36,7)):
            w.fill((x,0,z),(x,h,z),'spruce_log')
            for k,rr in enumerate((2,3,2,2,1,1)):
                y=h-3+k-(1 if k==0 else 0);y=h-4+k;disc(w,y,rr+.3,'spruce_leaves',0 if y<=h else -1,x,z)
                if not green and rr>1:disc(w,y+1,rr+.3,'snow[layers=3]',rr-.9,x,z)
            if not green:w.block((x,h+2,z),'snow[layers=4]')
        if green:
            for _ in range(420):
                x,z=R.randint(-44,44),R.randint(-44,30)
                if math.hypot(x,z)>9 and not(-2<x<2 and z<-8) and all(not(-5<x-a<5 and -2<z-b<8) for a,b in HOMES):w.block((x,0,z),R.choice(['short_grass']*4+['poppy','dandelion','oxeye_daisy','cornflower','red_tulip']))
            for z in range(-45,-8):w.fill((-1,-1,z),(1,-1,z),'dirt_path')
        else:
            for _ in range(300):
                x,z=R.randint(-44,44),R.randint(-44,30)
                if math.hypot(x,z)>10 and not(-4<x<5 and z<-8) and all(not(-6<x-a<6 and -3<z-b<9) for a,b in HOMES):w.block((x,0,z),'snow[layers=%d]'%R.choice((1,2,3,5)))
    if not green:
        # drifts against the hall, up to the sills, but not in front of the door
        for a in range(0,360,4):
            for r,p in((8.3,1),(9.2,.6),(10,.3)):
                x,z=round(math.cos(math.radians(a))*r),round(math.sin(math.radians(a))*r)
                if math.hypot(x,z)>7.7 and not(-3<x<3 and z<0) and R.random()<p:w.block((x,0,z),'snow_block')
        w.block((0,4,-8),'snow_block').block((-1,4,-8),'snow_block').block((1,4,-8),'snow_block')
    else:
        for x in(-3,-2,2,3):w.block((x,0,-9),'red_tulip' if x%2 else 'oxeye_daisy')
    if not hallonly:w.backdrop={'mountains':30,'trees':.35 if green else 0}
    return cast(w)
# ------------------------------------------------------------------ the lake and the mountain
def noise(x,z,s,sd=0):
    def h(a,b):v=math.sin(a*127.1+b*311.7+sd*17.3)*43758.5453;return v-math.floor(v)
    x/=s;z/=s;i,j=math.floor(x),math.floor(z);u,v=x-i,z-j;u,v=u*u*(3-2*u),v*v*(3-2*v)
    return (h(i,j)*(1-u)+h(i+1,j)*u)*(1-v)+(h(i,j+1)*(1-u)+h(i+1,j+1)*u)*v
FACE=24                          # z of the cliff foot
def height(x,z):
    """ground top (y of the highest block); None = lake"""
    edge=17+2.5*noise(x,0,9,3)
    if z<edge and abs(x)<34+4*noise(0,z,8,5) and z>-46:return None
    side=max(0,(abs(x)-36)*.35)+2.2*noise(x,z,10,2)*(abs(x)>37)
    if z<FACE:return int(side-.5)-(0 if side>1 else 0) if side>1 else -1
    d=math.hypot(x*.92,(z-FACE)-26);m=46*max(0,1-d/38)**1.25+ (5 if abs(x)<30 else 2)+5*(noise(x,z,7)-.4)+2.5*(noise(x,z,3,7)-.5)
    if abs(x)<7 and z<FACE+2:m=max(m,8)
    return int(max(side,m)) if d<40 else int(max(side,3*noise(x,z,8)))
def cave(x,y,z):return abs(x)<=1 and 0<=y<=3-(abs(x)==1) and z<FACE+16
def lake(id,preset,green=False,lit=False):
    w=World(id,preset,seed=8);R=w.r;X0,X1,Z0,Z1=-56,56,-50,72;H={(x,z):height(x,z) for x in range(X0,X1+1) for z in range(Z0,Z1+1)}
    w.fill((X0,-7,Z0),(X1,-6,FACE+1),'stone')
    if not green:
        # one flat sheet, with veins of packed and blue ice
        w.fill((X0,-1,Z0),(X1,-1,FACE-1),'packed_ice')
        for x in range(X0,X1+1):
            for z in range(Z0,20):
                n=noise(x,z,6,9)
                if H[x,z] is None and(abs(noise(x,z,11,4)-.5)<.035 or n>.8):w.block((x,-1,z),'blue_ice' if n<.8 else 'snow_block')
    for z in range(Z0,Z1+1):
        x=X0
        while x<=X1:
            h=H[x,z]
            if h is None:
                x+=1;continue
            low=min([h]+[H.get((x+a,z+b),h) if H.get((x+a,z+b),h) is not None else -6 for a,b in((1,0),(-1,0),(0,1),(0,-1))]);cl=h-low
            for y in range(max(low,-6),h+1):
                pass
            deep=max(-6,low-1)
            if green:
                rock=cl>=4 or h>34+4*noise(x,z,5)
                top='stone' if rock else 'grass_block'
                w.fill((x,deep,z),(x,h,z),'stone' if h>0 else 'dirt');w.block((x,h,z),top)
                if not rock and R.random()<.22:w.block((x,h+1,z),R.choice(['short_grass']*4+['poppy','dandelion','oxeye_daisy','cornflower']))
                if rock and R.random()<.15:w.block((x,h,z),'mossy_cobblestone')
            else:
                w.fill((x,deep,z),(x,h,z),'stone');w.fill((x,max(deep,h-2),z),(x,h,z),'snow_block')
            x+=1
    # the cliff by the kid's hand: flat wall 8 high, a cave behind it
    for x in range(-7,8):
        for y in range(0,8):w.block((x,y,FACE),('stone' if R.random()<.7 else R.choice(['mossy_cobblestone','andesite','cobblestone'])) if green else ('snow_block' if R.random()<.86 else 'packed_ice'))
    w.fill((-2,0,FACE+1),(2,4,FACE+17),'stone').fill((-3,-1,FACE),(3,-1,FACE+17),'grass_block' if green else 'stone')
    for z in range(FACE if green else FACE+1,FACE+17):w.fill((-1,0,z),(1,2,z),'air').block((0,3,z),'air')
    if green:
        for x in(-2,2):w.block((x,4,FACE-1),'air')
    # spruce on the shore
    for i in range(40):
        x=R.choice([-1,1])*R.randint(38,54);z=R.randint(-46,30);h=H[x,z]
        if h is None:continue
        t=R.randint(5,8);w.fill((x,h+1,z),(x,h+t,z),'spruce_log')
        for k,rr in enumerate((3,2,2,1,1)):
            disc(w,h+t-3+k,rr+.3,'spruce_leaves',0 if k<4 else -1,x,z)
            if not green and rr>1:disc(w,h+t-2+k,rr+.3,'snow[layers=3]',rr-.9,x,z)
    if lit:                     # light inside the mountain: glowing cracks
        for s in range(9):
            a=-1.25+s*.31;x,z=0.,FACE+4.
            for q in range(34):
                x+=math.sin(a)*.95+R.uniform(-.6,.6);z+=math.cos(a)*.95+R.uniform(-.3,.3);k=(round(x),round(z))
                if H.get(k):w.fill((k[0],H[k]-1,k[1]),(k[0],H[k],k[1]),'shroomlight')
        for x in range(-4,5):
            for z in range(FACE+22,FACE+31):
                if math.hypot(x,z-FACE-26)<4 and H.get((x,z)):w.fill((x,H[x,z]-1,z),(x,H[x,z]+1,z),'glowstone')
        w.fill((-1,0,FACE+8),(1,3,FACE+8),'shroomlight')
    w.backdrop={'mountains':34,'trees':.35 if green else 0};return cast(w),H
def ship():
    w=World('ship')
    for z in range(-9,11):
        for y in range(-4,4):
            b=(3.4+.25*y)*min(1,((11-z)/7) if z>4 else 1)*(1 if z>-8 else .85)-(1.6 if y<-2 else 0)
            hw=int(b)
            if hw<0:continue
            m='dark_oak_planks' if y in(-1,3) else 'spruce_planks'
            if y==1:w.fill((-hw,y,z),(hw,y,z),'oak_planks')
            w.block((-hw,y,z),m).block((hw,y,z),m)
            if y==-4:w.fill((-hw,y,z),(hw,y,z),m)
            if z in(-9,10):w.fill((-hw,y,z),(hw,y,z),m)
    w.fill((-3,4,-9),(3,5,-5),'spruce_planks').fill((-3,6,-9),(3,6,-5),'dark_oak_planks').fill((-2,4,-9),(-2,4,-9),'glass').fill((2,4,-9),(2,4,-9),'glass').fill((0,4,-9),(0,4,-9),'glass')
    for z,h in((-2,17),(5,14)):
        w.fill((0,2,z),(0,h,z),'stripped_spruce_log')
        for y0,y1,q in((6,10,4),(12,h-1,3)):
            w.fill((-q,y1,z),(q,y1,z),'dark_oak_log[axis=x]')
            for x in range(-q,q+1):
                for y in range(y0,y1):
                    if w.r.random()<.8:w.block((x,y,z+1),'white_wool')
    for k in range(5):w.block((0,3+k//2,10+k),'dark_oak_log[axis=z]')
    w.fill((-3,4,-1),(3,4,-1),'air')
    for z in range(-4,9):w.block((w.r.randint(-2,2),2,z),'snow[layers=%d]'%w.r.randint(1,4))
    return w
def cage():
    """the lantern, 1/6 size: an open iron cage, so the spark shows"""
    w=World('cage');B='polished_blackstone'
    w.fill((-1,0,-1),(1,0,1),B)
    for x in(-1,1):
        for z in(-1,1):w.fill((x,1,z),(x,3,z),'polished_basalt')
    w.fill((-1,4,-1),(1,4,1),B).block((0,5,0),B).block((0,6,0),B);return w
def icicles():
    w=World('icicles');R=w.r
    for x in range(-26,27,2):
        if R.random()<.8:
            L=R.randint(2,8);w.fill((x,-L,0),(x,-1,0),'packed_ice')
            if L>4:w.fill((x,-L//2,1),(x,-1,1),'packed_ice')
    return w
def one(id,b):return World(id).block((0,0,0),b)
# ------------------------------------------------------------------ helpers for the shots
FIRE='#ff9038';COLD='#7fa8ff'
CELLS=[(x,-1,z) for x in(-1,0,1) for z in(-1,0,1)]
def spark(s,path,size,world='ember'):
    """a small glowing cube: path [(t,centre)], size [(t,blocks)]"""
    m=sum(v for _,v in size)/len(size);s.mover(world,[(t,(p[0]-m/2,p[1]-m/2,p[2]-m/2)) for t,p in path],scale=size,ease='linear');return s
def lantern(s,path,sp,sc=.13,core='ember',i=16,reach=9,color='#ffa040'):
    """the lantern (path = [(t, floor centre, facing)]) with a spark of size sp=[(t,0..1)] and its light"""
    s.mover('cage',[(t,(p[0]-sc/2,p[1],p[2]-sc/2),0) for t,p in path],scale=[(path[0][0],sc)],ease='linear')
    spark(s,[(t,(p[0],p[1]+2.45*sc,p[2])) for t,p in path],[(t,max(.004,2.1*sc*v)) for t,v in sp],core)
    for (t0,a),(t1,b) in zip(path,path[1:] or [(s.t1,path[0][1])]):pass
    n=len(path)
    if n==1:s.light((path[0][1][0],path[0][1][1]+.45,path[0][1][2]),i,reach,color,.12,keys=sp)
    return s
def shiver(s,id,t0,t1,at,fc,a=1.6,step=2,**ex):
    """stand and shake"""
    K=[];n=int((t1-t0)*FPS/step)+2
    for i in range(n):K.append((t0+i*step/FPS,at,fc,{'tilt':[1.5+a*.4*(-1)**(i//2),a*(-1)**i],**ex}))
    return s.mob(id,*K)
HALL=dict(hemi=.42,sunI=1.6,sunDir=[-.35,.55,.75],exposure=1.15,haze=.0008,shafts=.002,vignette=.34)      # inside, moon from behind the back window
NIGHT=dict(hemi=.95,sunI=2.6,sunDir=[-.5,.55,-.67],exposure=1.1,haze=.004)                                  # outside, moon from the front
def blaze(s,t0=None,t1=None,h=2.0,i=34,keys=None,cells=CELLS,reach=16,ig=-9,life=None):
    s.set(fires=[{'cells':[list(c)+[ig+(k%3)] for k,c in enumerate(cells)],'f0':0,'f1':0,'faces':['up'],'light':0,'h':h,**({'life':life} if life else {})}])
    return s.light((.5,1.5,.5),i,reach,FIRE,.22,keys)
