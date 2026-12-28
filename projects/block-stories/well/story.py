"""The Well That Gives Back Two. Run from the engine folder."""
import sys,math,random;sys.path.insert(0,'/home/user/clawd-dynamic/projects/block-stories/kit')
from kit import *
SLUG='well'
CAST=['pim','a','b','ga','gb','ruby','mom','h1','h2','v1','v2','v3','v4','v5']
HOLE=[(x,z) for x in range(-2,2) for z in range(-2,2) if not(x in(-2,1) and z in(-2,1))]
RING=[(-1,-3),(0,-3),(-1,2),(0,2),(-3,-1),(-3,0),(2,-1),(2,0),(-2,-2),(1,-2),(-2,1),(1,1)]
OLD=['stone_bricks','stone_bricks','mossy_stone_bricks','mossy_stone_bricks','mossy_cobblestone','cracked_stone_bricks','cobblestone']
ITEMS=['carrot','bread','cookie','beetroot_soup','bowl','shears','apple','pumpkin_pie','cooked_chicken','cake','baked_potato']
SW={'north':'south','south':'north','east':'west','west':'east'}
class V(World):
    def _park(s):
        for i,m in enumerate(s.mobs):m['at']=[s.park[0]+2*i,s.park[1],s.park[2]]
def turned(w,cx,z,**k):
    """a kit house with its front door at (cx,0,z), facing +z"""
    t=World('t');t.house(0,0,**k);inv={v:v for v in t.pal.values()}
    for o in t.ops:
        b=re.sub(r'facing=(\w+)',lambda m:'facing='+SW[m[1]],t.pal[o['block']])
        f=lambda p:(cx-p[0],p[1],z-p[2])
        if o['op']=='block':w.block(f(o['at']),b)
        else:
            p,q=f(o['from']),f(o['to']);p,q=tuple(map(min,p,q)),tuple(map(max,p,q));(w.fill if o['op']=='fill' else w.walls)(p,q,b)
def cherry(w,x,z,h=4):
    for y,r in((h,2),(h+1,3),(h+2,3),(h+3,2),(h+4,1)):
        for i in range(-r,r+1):
            c=r if r<2 else r-(1 if abs(i)==r else 0);w.fill((x+i,y,z-c),(x+i,y,z+c),'cherry_leaves')
    w.fill((x,0,z),(x,h+2,z),'cherry_log')
def home(w,back=True):
    """Pim's house: a two-wide front door at x -1..0, z 9; looks straight at the well"""
    x0,x1,z0,z1=-5,4,9,16
    w.fill((x0,-1,z0),(x1,-1,z1),'spruce_planks');w.walls((x0,0,z0),(x1,0,z1),'cobblestone');w.walls((x0,1,z0),(x1,3,z1),'white_terracotta')
    for x in(x0,x1,-2,1):w.fill((x,0,z0),(x,3,z0),'stripped_cherry_log')
    for x in(x0,x1):w.fill((x,0,z1),(x,3,z1),'stripped_cherry_log')
    w.fill((-1,0,z0),(0,1,z0),'air').fill((-1,2,z0),(0,2,z0),'air');w.door(-1,0,z0,wood='cherry',hinge='right').door(0,0,z0,wood='cherry',hinge='left').fill((x0,3,z0),(x1,3,z0),'stripped_cherry_log[axis=x]')
    for x in(-4,3):w.fill((x,1,z0),(x,2,z0),'glass')
    for x in(x0,x1):w.fill((x,1,12),(x,2,13),'glass')
    for k in range(4):
        for x in(x0,x1):w.fill((x,4+k,z0+k),(x,4+k,z1-k),'white_terracotta')
    for k in range(5):
        w.fill((x0-1,4+k,z0-1+k),(x1+1,4+k,z0-1+k),'cherry_stairs[facing=south,half=bottom,shape=straight]');w.fill((x0-1,4+k,z1+1-k),(x1+1,4+k,z1+1-k),'cherry_stairs[facing=north,half=bottom,shape=straight]')
    w.fill((x0+1,3,z0+1),(x1-1,3,z1-1),'cherry_planks')
    for x in(-4,3):w.block((x,2,z0+1),'lantern[hanging=true]')
    w.block((-3,1,8),'wall_torch[facing=north]').block((2,1,8),'wall_torch[facing=north]')
    for x in(-4,-3,2,3):w.block((x,0,8),'flowering_azalea')
    # kitchen
    w.block((3,0,14),'cauldron').fill((3,0,15),(3,2,15),'bricks').block((1,0,15),'barrel').block((2,0,15),'barrel').block((-4,0,15),'bookshelf').block((-4,1,15),'bookshelf').block((-3,0,15),'bookshelf')
def village(id,preset,feast=False,**k):
    w=V(id,preset,**k);r=w.r;w.park=(-20,0,38)
    w.fill((-46,-4,-44),(46,-2,42),'dirt').fill((-46,-1,-44),(46,-1,42),'grass_block');w.fill((-6,-14,-6),(5,-2,5),'dirt')
    # the square
    for x in range(-8,8):
        for z in range(-8,8):
            d=math.hypot(x+.5,z+.5)
            if d<5.2 or (d<8 and r.random()<.45):w.block((x,-1,z),r.choice(['cobblestone','mossy_cobblestone','stone_bricks','andesite','gravel'] if d<5.2 else ['cobblestone','dirt_path','gravel','coarse_dirt']))
    for z in list(range(5,9))+list(range(-11,-5)):
        for x in(-1,0):w.block((x,-1,z),'dirt_path')
    for x in range(-30,30):
        if abs(x)>5:w.block((x,-1,0),'dirt_path');w.block((x,-1,-1),'dirt_path')
    # the well
    for x,z in RING+[(-3,-2),(2,-2),(-3,1),(2,1),(-2,-3),(1,-3),(-2,2),(1,2)]:
        for y in range(-14,0):w.block((x,y,z),r.choice(OLD))
    for x,z in RING:w.block((x,0,z),r.choice(OLD))
    for x,z in((-3,0),(2,-1),(0,2),(-1,-3)):w.block((x,-6,z),'sea_lantern')
    for x,z in HOLE:w.fill((x,-14,z),(x,-1,z),'air').block((x,-10,z),'light_blue_concrete')
    for z in(-4,3):w.fill((-2,0,z),(1,0,z),'stone_brick_slab[type=bottom]')
    for x in(-4,3):w.fill((x,0,1),(x,1,1),'stripped_dark_oak_log').block((x,2,1),'lantern')
    for x,z in((-3,-3),(2,-3),(3,2),(-4,2)):w.block((x,0,z),r.choice(['moss_carpet','fern','pink_tulip','azure_bluet']))
    home(w)
    w.house(-15,10,wall='birch_planks',log='stripped_oak_log',roof='brick').house(14,11,wall='white_terracotta',log='dark_oak_log',roof='spruce')
    turned(w,-10,-12,wall='white_terracotta',log='stripped_spruce_log',roof='dark_oak');turned(w,10,-11,wall='birch_planks',log='stripped_oak_log',roof='brick');turned(w,-22,-14,wall='birch_planks',roof='spruce');turned(w,23,-13,wall='white_terracotta',log='dark_oak_log',roof='dark_oak')
    for x,z,h in((-7,5,4),(8,6,5),(7,-7,4),(-6,-8,5),(-20,4,4),(20,4,5),(4,-13,5),(-4,-17,6),(1,-26,5),(18,-25,5),(-16,-24,5),(-26,18,5),(24,20,5),(-9,22,5),(6,22,6),(-30,-6,5),(31,-4,5),(-32,6,5),(30,8,4)):cherry(w,x,z,h)
    for x,z in((-5,-6),(5,-6),(-6,7),(6,8)):w.lamp(x,z,post='stripped_dark_oak_log')
    flat=lambda x,z:math.hypot(x,z)>8 and not(-7<x<7 and 7<z<18) and abs(z)>1 and abs(x+.5)>1.5
    used={(o['at'][0],o['at'][2]) for o in w.ops if o['op']=='block' and o['at'][1]>=0}
    H=[(-15,10,-1),(14,11,-1),(-10,-18,-1),(10,-17,-1),(-22,-20,-1),(23,-19,-1)]
    for _ in range(420):
        x,z=r.randint(-34,34),r.randint(-34,8)
        if flat(x,z) and (x,z) not in used and not any(abs(x-a)<5 and b-2<z<b+9 for a,b,_ in H):w.block((x,0,z),r.choice(['short_grass','short_grass','short_grass','pink_tulip','allium','pink_tulip','oxeye_daisy','azure_bluet']))
    if feast:
        w.fill((-5,-1,-10),(4,-1,-6),'cobblestone').fill((-4,0,-8),(3,0,-8),'spruce_slab[type=top]')
        for x in(-4,3):w.block((x,0,-8),'spruce_planks')
        for x,b in((-4,'cake'),(-3,'cake'),(2,'melon'),(3,'melon')):w.block((x,1,-8),b)
        for x,z in((-6,-7),(-6,-8),(5,-7),(5,-8)):w.block((x,0,z),'hay_block')
        w.block((-6,1,-8),'pumpkin').block((5,1,-8),'pumpkin')
    w.mob('pim','player','well_pim').mob('a','player','pim').mob('b','player','pim').mob('ga','player','well_grin').mob('gb','player','well_grin').mob('ruby','player','ruby').mob('mom','player','well_mom')
    w.mob('h1','chicken','chicken_temperate').mob('h2','chicken','chicken_temperate')
    w.villager('v1','plains','farmer').villager('v2','plains','butcher').villager('v3','taiga','librarian').villager('v4','savanna','fisherman').villager('v5','plains','none')
    w.items=ITEMS;w.backdrop={'mountains':26,'trees':.5};return w
W=[village('day','day'),village('night','night'),village('feast','day',True)]
K={'scale':.75};LV=-7      # a child's size; the water level
def kid(at,f,**k):return (at,f,{**K,**k})
def hang(s,id,t,at,f=0,**k):s.mob(id,(t,at,f,{**K,**k}));return s
BLUE=['#9fe8ff','#59c8ff','#ffffff','#2f8fe0']
def splash(s,t,at=(0,-6.8,0),n=36,speed=8,size=.13):s.d.setdefault('bursts',[]).append({'f':s.f(t),'at':list(at),'colors':BLUE,'n':n,'speed':speed,'size':size});return s
def well(s,glow=5,keys=None):s.water((s.t0,LV)).light((0,-3.2,0),glow,9,'#59d8ff',keys=keys);return s
def doors(s,k):s.set(doors=[{'at':[-1,0,9],'hinge':'-x','opens':'+z','open':[[s.f(t),v] for t,v in k]},{'at':[0,0,9],'hinge':'+x','opens':'+z','open':[[s.f(t),v] for t,v in k]}]);return s
SUN=[.45,.64,-.62]      # one fixed sun for the shots that join at the loop
INT=dict(exposure=1.5,sat=1.12,haze=.0004,hemi=3.0,fogNear=70,fogFar=240)
DAY=dict(exposure=1.22,sat=1.14,haze=.0006,fogNear=70,fogFar=240)
NIGHT=dict(exposure=1.25,sat=1.1)
# ================================================================== PART 1
p=P1=Part(SLUG,1);w=p.w;T=p.T
def twins1(s,t,hold=True):
    for i,x in(('a',-.6),('b',.6)):s.mob(i,(t,(x,0,8.1),0,{**K,'look':[x*.3,1.6,13]}))
    if hold:
        for i,x,d in(('a',-.6,'l'),('b',.6,'r')):s.act(i,'reach',t-1,len=round((min(s.t1,t+99)-t+3)*30),target=[x*.12,.95,8.75],side=d)
    doors(s,[(t,1)]).light((0,2.0,11),2.2,6,'#ffe2b8').light((0,1.7,9.7),2.6,3.5,'#fff0d8').light((0,1.6,0),5,3.4,'#6fdcff');return well(s,5).look(**DAY,sunDir=SUN)
C0=((0,2.05,11.9),(0,1.28,8),56);HANDS=(0,.86,8.72)
s=twins1(p.shot('1a',0,1.7,'day'),0,False).cam((0,*C0),(.3,(0,2.1,10.8),(0,1.3,6),58),(.62,(0,2.35,8.6),(0,1.0,1),62),(.8,(0,2.7,7),(0,.6,0),62),(1.1,(0,4.2,3.4),(0,0,-.2),62),(1.7,(0,6.4,.8),(0,-4,0),56),ease='linear')
for i,x,d in(('a',-.6,'l'),('b',.6,'r')):s.act(i,'reach',-1,len=36,target=[x*.12,.95,8.75],side=d,eout=4)
s.item('carrot',[(0,HANDS),(.16,(0,.8,8.7)),(.4,(0,2.75,6.4)),(.8,(0,3.4,2.6)),(1.1,(0,2.2,.5)),(1.7,(0,-6.5,0))],ease='linear',size=.62,spin=0)
s=well(p.shot('1b',1.7,2.55,'day'),6,[(1.7,.6),(2.55,1.6)]).look(**DAY).cam((1.7,(0,6.4,.8),(0,-4,0),56),(2.55,(0,4.6,.7),(0,-4,0),56))
s.item('carrot',[(1.7,(0,-6.5,0)),(1.8,(0,-9,0))],size=.7);splash(s,1.78,n=40,speed=7)
s=well(p.shot('1c',2.55,4.14,'day')).look(**DAY).cam((2.55,(1.0,1.9,-6.6),(0,1.5,-.5),48),(4.14,(-.4,2.1,-5.6),(0,1.75,-.7),46))
for x in(-.55,.55):s.item('carrot',[(2.55,(x*.4,-2,-.5)),(2.95,(x*.9,2.7,-.6)),(3.3,(x,1.75,-.8)),(4.14,(x,1.8,-.8))],size=1.05,spin=0)
splash(s,2.7,(0,.4,-.4),46,9);splash(s,2.95,(0,.8,-.4),30,7)
s=well(p.shot('1d',4.14,6.2,'day')).look(**DAY).cam((4.14,(1.9,2.1,-6.4),(-.3,1.75,-2.4),44),(6.2,(1.1,2.0,-5.6),(.15,1.8,-2.4),42))
s.mob('pim',(4.14,(-1.1,1,-2.5),-90,{**K,'look':[1,1.6,-5]}),(5.1,(.05,1,-2.5),-90,{**K,'look':[1,1.6,-5]}),(5.3,(.1,1,-2.5),-120,{**K,'look':[.4,1.4,-4]})).act('pim','balance',4.2,len=60).item('carrot',[(4.14,(-1.1,1.95,-3.1)),(5.1,(.05,1.95,-3.1)),(5.35,(.1,3.0,-2.7)),(5.7,(.1,1.3,-1.6)),(6.0,(.2,-.4,-1.2))],ease='linear',size=.45,spin=0).light((1.2,2.2,-4.6),2.2,5,'#fff0d8')
def low(id,t0,t1,env='day'):return well(p.shot(id,t0,t1,env),6).look(**DAY)
s=low('1e',6.2,7.61).cam((6.2,(0,-1.0,1.4),(0,1.45,-2.0),58),(7.61,(0,-1.4,1.4),(0,1.4,-2.0),58)).light((0,-.6,-1.0),5,4,'#e8f8ff').mob('pim',(6.2,(0,1.0,-2.6),0,{**K,'tilt':[52,0],'look':[0,-3,1]}),(6.8,(0,1.0,-2.45),0,{**K,'tilt':[66,0],'look':[0,-3,1]})).act('pim','headGrab',7.0,len=40)
s.item('carrot',[(6.2,(.1,1.1,-1.1)),(6.45,(.1,1.05,-1.1)),(7.3,(.05,-.9,.4)),(7.6,(0,-3.5,.5))],ease='linear',size=.55,spin=.5)
CR=((0,2.45,.9),(0,1.55,-3),58)      # over the hole, looking at the rim: the "two of them" picture
s=well(p.shot('1f',7.61,9.3,'day',8)).look(**DAY,).cam((7.61,(0,2.3,1.1),(0,1.4,-3),58),(9.3,*CR)).mob('pim',(7.61,(0,0,-10),0,K),(8.55,(0,0,-4.6),0,{**K,'gait':'run'}),(8.75,(0,.5,-3.5),0,{**K,'look':[0,1.3,-2]})).act('pim','doubleTake',9.0)
def pair(s,it,t=None,x=.38,z=-2.45,size=.62,y=1.32):
    for k in(-x,x):s.item(it,[(s.t0,(k,y,z))] if t is None else [(t-.32,(k*.5,-3,-1)),(t,(k*1.1,2.5,-1.9)),(t+.22,(k,y,z))],size=size,spin=0)
    return s
pair(s,'carrot')
s=pair(well(p.shot('1g',9.3,10.65,'day')).look(**DAY),'carrot').cam((9.3,(0,1.5,-.9),(0,1.45,-3),52),(10.65,(0,1.55,-1.15),(0,1.5,-3),50)).mob('pim',(9.3,(0,.5,-3.7),0,{**K,'look':[-.5,1.3,-2.4]}),(9.8,(0,.5,-3.6),0,{**K,'look':[-.5,1.3,-2.4]}),(10.05,(0,.5,-3.6),0,{**K,'look':[.5,1.3,-2.4]}),(10.65,(0,.5,-3.6),0,{**K,'look':[0,1.9,1]}))
s=well(p.shot('1h',10.65,12.1,'day')).look(**DAY).cam((10.65,(2.7,2.5,1.6),(-.1,1.6,-2.8),50),(12.1,(2.3,2.7,1.3),(0,1.3,-2.3),52)).mob('pim',(10.65,(0,.5,-3.5),0,{**K,'look':[-1,1.3,-1]})).act('pim','throw' if 0 else 'armsUp',10.9,len=8)
s.item('bread',[(10.65,(0,2.0,-3.2)),(11.1,(0,2.15,-3.3)),(11.4,(0,2.7,-1.9)),(11.85,(0,.2,-.4)),(11.95,(0,-1,-.3))],ease='linear',size=.7,spin=1,yaw=-20);splash(s,11.95,(0,.2,-.3),36,7)
s=pair(well(p.shot('1i',12.1,13.46,'day')).look(**DAY),'bread',12.5,size=.72).cam((12.1,(0,2.4,1.0),(0,1.5,-3),58),(13.46,*CR)).mob('pim',(12.1,(0,.5,-3.5),0,{**K,'look':[0,1,-1]})).act('pim','armsUp',12.75,len=16);splash(s,12.25,(0,.3,-1),30,8)
s=low('1j',13.46,14.6).cam((13.46,(0,-3.1,.3),(0,1.2,-1.0),66),(14.6,(0,-3.5,.3),(0,1.2,-1.0),66)).light((0,-.6,-1.0),5,4,'#e8f8ff').mob('pim',(13.46,(0,1.0,-2.5),0,{**K,'tilt':[60,0],'look':[0,-3,1]})).mob('h1',(13.46,(0,.8,-1.2),150),(13.75,(0,.7,-1.1),140),(14.5,(0,-2.4,.3),40),(14.6,(0,-4,.6),20)).act('h1','flap',13.5,len=40).act('pim','reach',13.4,len=8,target=[0,.6,-1.5])
s=well(p.shot('1k',14.6,16.4,'day')).look(**DAY).cam((14.6,(0,2.4,1.0),(0,1.5,-3),58),(16.4,(0,2.3,.5),(0,1.5,-3.2),56))
for i,(h,x) in enumerate((('h1',-.5),('h2',.5))):s.mob(h,(14.6,(x*.5,-2,-1),180),(14.85,(x,2.2,-1.9),180),(15.0,(x,1,-2.5),180),(15.4,(x,1,-2.5),180),(15.65,(x,1.0,-3.2),180,{'arc':.5}),(16.4,(x*.8,0,-7),180,{'gait':'run'})).act(h,'flap',14.6,len=14).act(h,'peck',15.1,len=8).act(h,'flap',15.4,len=30)
s.set(eyes=[{'mob':h,'open':s.f(15.0),'color':'#ff3a20'} for h in('h1','h2')]);splash(s,14.7,(0,.3,-1),36,8)
s.mob('pim',(14.6,(0,.5,-3.5),0,{**K,'look':[0,1,-1]}),(15.2,(0,.5,-3.5),0,{**K,'look':[0,1,-1]}),(15.35,(0,0,-4.4),0,K),(15.45,(0,0,-4.6),180,{**K,'gait':'run'}),(16.4,(0,0,-10.5),180,{**K,'gait':'run'})).act('pim','panicJump',15.0,len=8)
s=p.shot('1l',16.4,18.75,'feast').look(**DAY).cam((16.4,(-3.4,2.5,-3.6),(-1.2,1.0,-8.4),52),(18.75,(2.6,3.0,-3.2),(.4,1.1,-8.4),54))
for i,(m,x) in enumerate((('v1',-3.6),('v2',-2.1),('mom',-.6),('ruby',.9),('v3',2.3),('v4',3.7))):s.mob(m,(16.4,(x,0,-9.5),(0,0,-3))).act(m,'bounce',16.6+.13*i,len=60)
s.mob('pim',(16.4,(.1,1,-7.9),-20,{**K,'look':[1,3,-3]})).act('pim','armsUp',17.2,len=30).mob('h1',(16.4,(1.7,0,-6.3),60),(18.75,(-.9+2.2,0,-5.9),90)).mob('h2',(16.4,(2.3,0,-6.6),60),(18.75,(1.9,0,-6.2),90)).act('pim','bounce',16.5,len=70)
for i,it in enumerate(('bread','apple','carrot','pumpkin_pie','baked_potato','cooked_chicken')):
    for d in(-.16,.16):s.item(it,[(16.4,(-1.75+i*.72+d,1.25,-7.3+d*.3))],size=.5,spin=0,yaw=20*d)
s=well(p.shot('1m',18.75,20.35,'night'),9).look(**NIGHT).light((-.4,.9,-1.7),4,4,'#8fe6ff').light((-.9,2.0,-2.0),1.8,2,'#b8f0ff').cam((18.75,(-2.0,2.7,.9),(-.1,1.25,-2.9),48),(20.35,(-1.4,2.4,.3),(0,1.2,-2.7),46)).mob('pim',(18.75,(0,.5,-3.6),0,{**K,'look':[0,-6,0]}),(19.6,(0,.5,-3.4),0,{**K,'look':[0,-6,0]}),(20.35,(0,.6,-3.05),0,{**K,'tilt':[28,0],'look':[0,-6,0]}))
s=well(p.shot('1n',20.35,21.45,'night'),9).look(**NIGHT).light((0,.7,-.7),4,3.2,'#a8ecff').cam((20.35,(0,-1.9,1.0),(0,1.35,-1.7),62),(21.45,(0,-2.9,.9),(0,1.2,-1.2),64)).mob('pim',(20.35,(0,1.0,-2.7),0,{**K,'tilt':[46,0],'look':[0,-3,1]}),(20.8,(0,1.0,-2.45),0,{**K,'tilt':[70,0],'look':[0,-3,1]}),(20.95,(0,1.1,-2.1),0,{**K,'tilt':[95,0]}),(21.42,(0,-1.9,.1),0,{**K,'tilt':[150,20]})).act('pim','windmill' if 0 else 'armsUp',20.75,len=30)
s=well(p.shot('1o',21.45,22.05,'night'),12,[(21.45,1),(21.6,2),(22.05,.8)]).look(**NIGHT).cam((21.45,(3.4,3.2,-8.4),(0,1.0,0),50),(22.05,(3.2,3.1,-8.0),(0,1.0,0),50));splash(s,21.48,(0,.6,0),60,10,.16)
D0=((-.55,1.75,14.6),(.1,1.25,8),54)
s=doors(p.shot('1p',22.05,24.02,'day'),[(22.05,0),(22.93,0),(23.35,1)]).look(**{**DAY,'exposure':1.15}).cam((22.05,(-.8,1.8,14.9),(.2,1.4,9),54),(24.02,*D0)).mob('mom',(22.05,(.5,0,12.6),180),(22.85,(.25,0,10.7),180),(23.1,(.25,0,10.75),180),(23.5,(.75,0,11.7),180)).act('mom','reach',22.9,len=10,target=[0,1,9.9])
for i,x in(('a',-.6),('b',.6)):s.mob(i,(22.05,(x,0,8.1),0,{**K,'look':[x*.3,1.6,13]}))
s.light((0,2.4,12.6),2,7,'#ffd9a0').light((0,1.6,9.6),2.4,4,'#fff0d8',keys=[(23.0,0),(23.35,1)])
s=doors(p.shot('1q',24.02,25.6,'day'),[(24.02,1)]).look(**DAY).cam((24.02,(0,1.55,5.3),(0,1.45,10),46),(25.6,(0,1.5,6.0),(0,1.5,10),42)).mob('mom',(24.02,(0,0,9.8),180)).act('mom','doubleTake',24.45).act('mom','headGrab',25.05,len=40).light((0,2.0,8.2),2.4,4,'#fff0d8')
for i,x in(('a',-.62),('b',.62)):s.mob(i,(24.02,(x,0,8.1),0,{**K,'look':[0,1.6,10]}))
s=twins1(p.shot('1r',25.6,T,'day'),25.6).cam((25.6,*D0),(26.2,(-.42,1.82,14.0),(.08,1.25,8),54),(T-1/30,*C0),ease='linear').mob('mom',(25.6,(.75,0,12.3),180)).act('a','talk',25.76,len=48,side='r').act('b','talk',25.76,len=48,side='l').item('carrot',[(25.6,HANDS),(27,HANDS),(T,(HANDS[0],HANDS[1]-.034,HANDS[2]))],size=.62,spin=0)      # -.034 undoes the float at the loop point
# ================================================================== PART 2   (a = the boy on the left of the picture, b = the one on the right)
p=P2=Part(SLUG,2);w=p.w;T=p.T
C2=((0,1.62,2.9),(0,1.12,7),50)
def two(s,t,ruby=True,a='a',b='b',look=(0,1.5,2.5)):
    s.mob(a,(t,(.54,0,6.9),180,{**K,'look':list(look)})).mob(b,(t,(-.54,0,6.9),180,{**K,'look':list(look)}))
    if ruby:s.mob('ruby',(t,(0,0,8.25),180,{'look':list(look)}))
    return s.look(**DAY,sunDir=SUN).light((0,2.2,4.6),2,5,'#fff0d8')
s=two(p.shot('2a',0,1.89,'day'),0).cam((0,*C2),(1.89,(0,1.5,3.15),(0,1.1,7),47)).act('a','wave',.35,len=26,side='r').act('b','wave',.35,len=26,side='l').act('ruby','shrug',1.0)
s=well(p.shot('2b',1.89,3.99,'night'),11,[(1.89,.6),(2.5,1.5),(3.99,.8)]).look(**NIGHT).cam((1.89,(1.7,1.7,-6.4),(0,1.15,-1.6),46),(3.99,(1.1,1.5,-5.5),(0,1.5,-2.2),44)).light((.6,1.8,-4.6),2.5,5,'#9fd8ff')
s.mob('b',(1.89,(0,-1.6,-1.3),180,{**K,'look':[.8,1.4,-6]}),(2.6,(0,-.1,-1.5),180,{**K,'look':[.8,1.4,-6]}),(2.95,(0,.1,-1.6),180,{**K,'look':[.8,1.4,-6]}),(3.4,(0,1,-2.4),180,{**K,'arc':.15,'look':[.8,1.6,-6]}),(3.99,(0,1,-2.45),180,{**K,'look':[.8,1.6,-6]})).act('b','reach',2.55,len=16,target=[0,1.05,-2.6]);splash(s,2.1,(0,.4,-1),44,8);splash(s,3.42,(0,1.2,-2.4),24,3,.09)
s.set(drips=[{'at':[x,1.95,-2.7],'face':'-z','f':s.f(3.3)+k*3,'grow':3,'slide':.05,'slideLen':3,'fall':.9,'every':9,'size':.028,'streak':False} for k,x in enumerate((-.25,.02,.24))])
def cu(id,t0,t1,m,env='day'):
    s=p.shot(id,t0,t1,env).look(**DAY).light((0,1.9,5.0),2.2,4,'#fff0d8');s.mob(m,(t0,(0,0,6.9),180,{**K,'look':[0,1.3,3]}));return s.cam((t0,(0,1.3,4.95),(0,1.14,7),40),(t1,(0,1.28,4.8),(0,1.14,7),39))
cu('2c',3.99,4.62,'a').act('a','nod',4.3)
cu('2d',4.62,5.13,'b').act('b','nod',4.9)
s=two(p.shot('2e',5.13,6.11,'day'),5.13,False).cam((5.13,(0,1.3,3.6),(0,1.2,7),46),(6.11,(0,1.25,3.45),(0,1.25,7),46))
for m,x in(('a',.54),('b',-.54)):s.mob(m,*[(5.13+.12*i,(x,0,6.9),180,{**K,'tilt':[(-15,-4)[i%2] if 0<i<8 else 0,(4 if x>0 else -4)*(0<i<8)],'look':[x*.6,1.7,3]}) for i in range(9)]).act(m,'bounce',5.2,len=26)
s=doors(p.shot('2f',6.11,8.2,'day'),[(6.11,1)]).look(**INT).cam((6.11,(0,2.05,9.9),(0,.95,13.4),56),(8.2,(0,1.9,10.3),(0,.95,13.4),55)).light((0,2.4,11.4),3,6,'#ffe2b8').chest('c',[(6.11,(0,0,13.2),180)],open=[(7.2,0),(7.45,95)])
for m,x,d in(('a',.92,'r'),('b',-.92,'l')):s.mob(m,(6.11,(x,0,13.5),180,{**K,'look':[0,1.3,10]}),(6.4,(x,0,13.5),180,{**K,'look':[0,1.0,12]})).act(m,'point',6.5,len=30,target=[0,.6,13.2],side=d).act(m,'bounce',7.6,len=16)
for i in range(7):
    q=(i-3)*.27;s.item('cookie',[(7.3,(0,.4,13.1)),(7.62+.03*i,(q*.7,1.5+.25*(i%2),12.8)),(8.0+.03*i,(q*1.1,.75+.4*((i*2)%3)/2,12.4))],show=[(7.3,0),(7.36,1)],size=.36,spin=.4)
def kitchen(id,t0,t1):return p.shot(id,t0,t1,'kitchen').look(**INT).light((0,2.3,11.3),3.2,6,'#ffe2b8')
s=kitchen('2g',8.2,9.35).cam((8.2,(2.7,2.1,11.0),(2.85,1.2,14.3),52),(9.35,(2.6,2.0,11.3),(2.85,1.25,14.3),49)).mob('mom',(8.2,(2.2,0,14.3),-110,{'look':[2.7,1.5,11.5]})).act('mom','place',8.45,target=[3.4,1.0,14.3],n=3,every=10).item('beetroot_soup',[(8.2,(3.5,.7,14.4)),(8.75,(3.5,.8,14.4)),(9.1,(3.2,1.55,13.8))],size=.6,spin=0).light((3.2,1.9,13.2),2.5,3,'#ffd0a0')
SOUP=(1.42,13.35)
def table(s,t,a='a',b='b'):
    s.mob(a,(t,(.72,.55,14.35),180,{**K,'look':[.4,1.8,10]})).mob(b,(t,(-.72,.55,14.35),180,{**K,'look':[-.4,1.8,10]}));return s
s=table(kitchen('2h',9.35,10.5),9.35).cam((9.35,(0,2.35,10.0),(0,1.3,14),50),(10.5,(0,2.25,10.25),(0,1.3,14),50)).mob('mom',(9.35,(0,0,15.1),180)).act('mom','reach',9.4,len=8,target=[0,1.1,13.6])
for x in(.8,-.8):s.item('beetroot_soup',[(9.35,(x*.4,1.9,13.7)),(9.6,(x*.9,1.02,13.45)),(10.5,(x*.9,1.02,13.45))],size=.42,spin=0)
s.act('a','headShake',9.75,len=16).act('b','headShake',9.75,len=16)
s=table(kitchen('2i',10.5,12.12),10.5).cam((10.5,(.72,2.0,11.5),(.72,1.52,14.3),42),(12.12,(.72,1.95,11.7),(.72,1.52,14.3),41)).item('beetroot_soup',[(10.5,(.72,1.02,13.6)),(11.4,(.72,1.02,13.6)),(11.65,(1.05,1.02,13.15)),(12.12,(1.05,1.02,13.15))],size=.42,spin=0).act('a','headShake',11.1,len=20).act('a','reach',11.45,len=5,target=[.8,1.2,13.5]).act('a','armsCrossed',11.95,len=30).light((.72,2.1,12.6),2.4,3,'#fff0d8')
s=table(kitchen('2j',12.12,14.56),12.12).cam((12.12,(-.72,2.0,11.5),(-.72,1.52,14.3),42),(14.56,(-.72,1.95,11.7),(-.72,1.52,14.3),40)).light((-.72,2.1,12.6),2.4,3,'#fff0d8').act('b','reach',12.45,len=14,target=[-.72,1.55,13.8],side='r').act('b','nod',13.25).act('b','bounce',13.6,len=20)
s.item('beetroot_soup',[(12.12,(-.72,1.02,13.6)),(12.45,(-.72,1.36,13.85)),(12.85,(-.72,1.42,13.88))],show=[(12.84,1),(12.86,0)],size=.42,spin=0).item('bowl',[(12.86,(-.72,1.42,13.88)),(13.1,(-.72,1.02,13.4)),(13.2,(-.72,1.02,13.4))],show=[(12.84,0),(12.86,1)],size=.42,spin=0)
s=kitchen('2k',14.56,16.41);table(s,14.56).cam((14.56,(0,2.35,10.0),(0,1.45,14),50),(15.5,(-.25,2.2,10.9),(-.3,1.5,14.2),47),(15.75,(-.62,2.0,12.0),(-.66,1.62,14.3),42),(16.41,(-.62,2.0,12.15),(-.66,1.62,14.3),41)).mob('mom',(14.56,(0,0,15.1),180,{'look':[-.8,1.2,14]})).act('mom','point',14.95,len=40,target=[-.72,1.9,14.35],side='l').item('beetroot_soup',[(14.56,(1.05,1.02,13.15))],size=.42,spin=0).item('bowl',[(14.56,(-.72,1.02,13.4))],size=.42,spin=0)
q=s.d['mobs']['b'][0];s.d['mobs']['b']=[q,{**q,'f':s.f(15.15),'look':[0,1.9,15]},{**q,'f':s.f(15.45),'look':[-.4,1.8,10]},{**q,'f':s.f(15.7),'look':[-.4,1.8,10],'hidden':True}]
s.d['mobs']['gb']=[{**q,'hidden':True},{**q,'f':s.f(15.7),'look':[-.4,1.8,10]}]
WB=(0,.5,-3.25)         # the boy at the well by night
def night(id,t0,t1,g=10,keys=None):return well(p.shot(id,t0,t1,'night'),g,keys).look(**NIGHT)
def whisper(s,t,m='a',**k):return s.mob(m,(t,WB,0,{**K,'tilt':[24,0],'look':[0,-5,0]})).act(m,'talk',s.t0+.1,len=90,amt=.5)
s=whisper(night('2l',16.41,17.43),16.41).cam((16.41,(2.6,3.5,-10.4),(-.1,1.5,-1.6),44),(17.43,(2.1,3.1,-9.2),(-.1,1.4,-1.8),42)).light((0,1.6,-1.6),6,5,'#8fe6ff')
s=night('2m',17.43,18.12).cam((17.43,(-5.0,1.8,-8.2),(-7.3,1.6,-9.5),42),(18.12,(-5.3,1.75,-8.35),(-7.2,1.6,-9.5),40)).mob('ruby',(17.43,(-8.1,0,-9.6),-60,{'look':[0,1,-3]}),(17.75,(-7.35,0,-9.5),-60,{'look':[0,1,-3]})).light((-5.6,2.2,-8.2),3,4,'#bcd4ff').act('ruby','lean',17.8,len=30,target=[-5,1,-8])
s=whisper(night('2n',18.12,19.43),18.12).cam((18.12,(-4.6,2.3,-6.8),(.2,1.3,-2.6),40),(19.43,(-3.6,2.1,-5.8),(.1,1.4,-2.8),36)).light((-.3,1.4,-1.8),6,4.5,'#8fe6ff').light((-2,2.4,-4.6),2,5,'#bcd4ff').act('a','doubleTake' if 0 else 'nod',18.9)
s=night('2o',19.43,21.48,10,[(19.43,.7),(21.48,1)]).cam((19.43,(0,-2.4,.0),(0,1.3,-1.5),58),(21.48,(0,-1.5,-.3),(0,1.4,-1.8),54)).light((0,.7,-.7),4,3.2,'#a8ecff').mob('a',(19.43,(0,1.0,-2.5),0,{**K,'tilt':[60,0],'look':[0,-3,1]})).act('a','talk',19.5,len=60)
P=[(21.48,.5),(21.95,.4),(22.08,2.2),(22.25,.6),(22.38,.5),(22.52,2.4),(22.72,.7),(22.82,.6),(22.95,3),(23.3,.8)]
s=night('2p',21.48,23.25,12,P).cam((21.48,(.7,4.0,-2.3),(-.05,-4,-.3),56),(23.25,(.5,3.2,-1.9),(-.05,-6,-.2),52)).mob('a',(21.48,(-.75,.9,-2.75),0,{**K,'tilt':[40,0],'look':[0,-5,0]})).light((0,-6.6,0),10,6,'#c8f6ff',keys=P)
for t in(22.05,22.5,22.92):splash(s,t,(0,-6.9,0),16,4.5,.16)
s=night('2q',23.25,23.98).cam((23.25,(-5.0,1.8,-8.15),(-7.35,1.62,-9.5),36),(23.98,(-5.3,1.75,-8.3),(-7.35,1.65,-9.5),34)).mob('ruby',(23.25,(-7.35,0,-9.5),-60,{'look':[-3,1.7,-7]})).light((-5.6,2.2,-8.2),3.4,4,'#a8e4ff').act('ruby','doubleTake',23.4)
s=two(p.shot('2r',23.98,T,'day'),23.98).cam((23.98,(0,1.72,5.9),(0,1.62,8.3),44),(24.5,(0,1.72,5.75),(0,1.6,8.3),44),(T,*C2)).act('ruby','headGrab',24.6,len=14,eout=8)
s.d['mobs']['ruby']=[{'f':s.f(t),'at':[0,0,8.25],'facing':180,'ease':'inOut','look':l} for t,l in((23.98,[1.6,1.2,6.5]),(24.3,[1.6,1.2,6.5]),(24.45,[-1.6,1.2,6.5]),(24.8,[-1.6,1.2,6.5]),(25.1,[0,1.5,2.5]))]
# ================================================================== PART 3
p=P3=Part(SLUG,3);w=p.w;T=p.T
def sign(s,**k):s.set(signs=[{'at':[0,.5,3.35],'facing':180,'text':'CAREFUL','w':1.75,'h':.72,'post':.85,'lean':2,'ink':'#fff3cf',**k}]);return s
C3=((0,4.3,-3.9),(0,-.32,4.1),58);TH=(-1.4,1.2,2.95);HI=-1.6      # the water stands high in the closing picture, so its glow is in frame
def end3(s,t):
    s.mob('pim',(t,(-1.4,.5,3.4),180,{**K,'look':[0,1.5,-3]})).mob('ruby',(t,(1.45,.5,3.45),180,{'look':[0,1.5,-3]})).mob('h1',(t,(2.5,1,.2),150))
    return sign(well(s,8)).look(**DAY,sunDir=SUN).water((s.t0,HI)).light((0,1.8,0),4,3.4,'#6fdcff').light((0,2.6,1.3),3.5,4.5,'#fff0d8')
s=end3(p.shot('3a',0,1.95,'day'),0).cam((0,*C3),(.35,(0,4.4,-3.7),(0,-.5,3.6),58),(.95,(0,4.9,-2.2),(0,-1.5,.2),58),(1.95,(0,3.3,-.8),(0,-6,0),58),ease='inOut').act('pim','armsUp',.12,len=8).item('carrot',[(0,TH),(.12,(-1.35,1.5,2.8)),(.5,(-.7,2.7,1.4)),(.95,(0,1.2,.1)),(1.35,(0,-1.7,0)),(1.95,(0,-3.4,0))],ease='linear',size=.75,spin=.6);splash(s,1.33,(0,-1.5,0),44,7)
def cave(id,t0,t1):return p.shot(id,t0,t1,'cave').look(exposure=1.55,sat=1.12,haze=.001,stars=0,shafts=.004,hemi=3.0).light((0,8.2,0),8,9,'#7fe4ff').light((0,5.5,-7),4,9,'#ffd9a8')
def pile(s,seed=3,top=True):
    r=random.Random(seed);Q=(4.9,3.8,2.7,1.6)
    for y,q in enumerate(Q):
        for x in range(-6,6):
            for z in range(-6,3):
                d=math.hypot(x+.5,z+.5)
                if (top or y<3) and d<q and (y==3 or d>=Q[y+1]) and not(y==3 and z>-2):
                    for k in(0,1):s.item('carrot',[(s.t0,(x+.1+.8*r.random(),y+.93+.12*r.random(),z+.02+.36*k+.3*r.random()))],size=.7+.25*r.random(),spin=0,yaw=r.randint(-50,50)+180*r.randint(0,1))
    for i in range(40):
        a=r.uniform(3.3,6.1);q=r.uniform(5.0,6.6);s.item('carrot',[(s.t0,(q*math.cos(a),-.05,q*math.sin(a)))],size=.6+.25*r.random(),spin=0,yaw=r.randint(-60,60))
    return s
s=pile(cave('3b',1.95,3.2)).cam((1.95,(2.9,5.6,-7.8),(0,5.0,0),56),(3.2,(2.2,5.4,-6.4),(0,4.2,-.4),52)).item('carrot',[(1.95,(0,8.6,-.4)),(2.45,(0,4.0,-.5)),(2.6,(.05,4.6,-.7)),(2.78,(.05,3.95,-.8)),(3.2,(.05,3.95,-.8))],ease='linear',size=1.0,spin=0,yaw=-20).light((0,5.4,-2.6),2.5,5,'#ffe2b8');splash(s,2.0,(0,9,0),26,3)
s=well(p.shot('3c',3.2,5.42,'day'),8).look(**DAY).cam((3.2,(0,2.4,1.0),(0,1.5,-3),58),(5.42,(0,2.3,.4),(0,1.5,-3),56)).mob('ruby',(3.2,(0,0,-5.3),0,{'look':[0,1.2,-2]}),(4.5,(0,0,-5.3),0,{'look':[0,1.2,-2]}),(5.0,(0,.5,-3.7),0,{'look':[0,1.3,-2]})).act('ruby','doubleTake',4.0);pair(s,'carrot',3.8);splash(s,3.45,(0,.2,-1),40,9)
s=well(p.shot('3d',5.42,7.42,'day')).look(**DAY).cam((5.42,(1.5,1.9,-.3),(0,1.75,-3.6),46),(7.42,(1.0,1.9,-.6),(-.05,1.8,-3.6),43)).mob('ruby',(5.42,(0,.0,-3.75),(1.3,0,-.3),{'look':[.5,1.4,-2.9]}),(6.5,(0,0,-3.75),(1.3,0,-.3),{'look':[1.4,1.9,0]})).act('ruby','idea',6.1,len=22,side='l').light((1.2,2.3,-1.4),2,4,'#fff0d8').act('ruby','reach',5.3,len=75,target=[-.1,1.45,-2.95],side='r').item('carrot',[(5.42,(-.12,1.62,-2.95)),(7.42,(-.12,1.65,-2.95))],size=.6,spin=0,yaw=20)
s=p.shot('3e',7.42,8.74,'day').look(**DAY).cam((7.42,(.5,2.1,-1.1),(0,1.75,-3),40),(8.74,(.2,2.0,-1.25),(0,1.75,-3),38)).item('carrot',[(7.42,(0,1.18,-2.9)),(8.74,(0,1.18,-2.9))],size=1.15,spin=0).light((0,2.4,-1.4),2,4,'#fff0d8')
s.item('shears',[(7.42,(.75,2.0,-2.6)),(7.72,(.25,1.7,-2.65)),(7.92,(-.12,1.35,-2.65)),(8.02,(.3,1.65,-2.65)),(8.22,(-.1,1.3,-2.65)),(8.45,(.95,2.0,-2.5))],size=.6,spin=0).set(texts=[{'text':'X','at':[-.04,1.7,-2.83],'face':'+z','height':.42,'mode':'painted','color':'#4a1606','appear':s.f(7.85)}])
s.mob('ruby',(7.42,(.1,0,-4.3),0,{'look':[0,1.5,-3]}))
s=well(p.shot('3f',8.74,10.97,'day'),8).look(**DAY).cam((8.74,(0,2.35,.9),(0,1.55,-3),56),(9.3,(0,2.2,.5),(0,1.55,-3),54),(10.97,(0,2.0,-.1),(0,1.55,-3),52));pair(s,'carrot',9.25,x=.5,size=.75,y=1.4);splash(s,8.95,(0,.2,-1),40,9)
s.mob('ruby',*[(t,(0,0,-3.85),0,{'look':l}) for t,l in((8.74,[0,.5,-1]),(9.4,[-.6,1.4,-2.4]),(9.8,[-.6,1.4,-2.4]),(9.95,[.6,1.4,-2.4]),(10.3,[.6,1.4,-2.4]),(10.5,[0,1.9,1]))]).act('ruby','headShake',10.45,len=16)
s=two(p.shot('3g',10.97,12.45,'day'),10.97).cam((10.97,*C2),(12.45,(0,1.5,3.1),(0,1.12,7),47)).storm(.1,.5,0).act('ruby','doubleTake',11.6)
s=two(p.shot('3h',12.45,13.27,'day'),12.45,True,'ga','gb').cam((12.45,(0,1.35,3.2),(0,1.13,7),42),(13.27,(0,1.32,3.35),(0,1.13,7),42)).storm(.5,.5,0).light((0,.7,5.2),3,3.5,'#8fe6ff')
RP=(3.5,1.4,1.5)
s=well(p.shot('3i',13.27,14.34,'day')).look(**DAY).cam((13.27,(.8,2.2,-1.6),(2.75,1.4,2.0),50),(14.34,(1.1,2.1,-1.2),(2.75,1.4,2.0),48)).mob('ruby',(13.27,(2.6,0,2.7),(3.6,0,1.5),{'look':[3.5,1.3,1.5]})).act('ruby','reach',13.4,len=10,target=[3.3,1.5,1.7]).act('ruby','punch',13.75,target=[3.3,1.4,1.7],n=2).rope((3.2,1.45,1.3),(2.6,1.05,2.2),r=.05).rope((3.2,1.6,1.3),(.4,1.1,.6),13.7,sag=.12,r=.05).light((1.8,2.3,.3),2,4,'#fff0d8')
for y in(1.35,1.45,1.55):
    q=[(3.0,1.0),(4.0,1.0),(4.0,2.0),(3.0,2.0),(3.0,1.0)];q=[(3+(x-3)*1.12-.06,1+(z-1)*1.12-.06) for x,z in q]
    for (a,b),(c,d) in zip(q,q[1:]):s.rope((a,y,b),(c,y,d),sag=0,r=.05)
s=well(p.shot('3j',14.34,15.05,'day')).look(**DAY).cam((14.34,(0,-4.6,.6),(0,1,-.4),64),(15.05,(0,-5.3,.6),(0,1,-.4),64)).mob('ruby',(14.34,(0,-.4,-.3),0,{'look':[0,-6,.6]}),(15.05,(0,-3.0,-.3),0,{'look':[0,-6,.6]})).act('ruby','climb',14.3,len=40,target=[0,3,0]).rope((0,1.6,-.02),(0,-7,0),sag=0,r=.05).light((0,-3.4,.2),5,4,'#d8f4ff')
def den(s,t):return pile(s,top=False).mob('pim',(t,(.4,4,-.3),180,{**K,'look':[.3,4.8,-6]})).act('pim','sit',t-1,len=200).mob('h1',(t,(-.7,4,-.6),172)).light((.4,6.0,-3.2),3.5,5,'#fff0d8').rope((1.3,14,.6),(1.3,4,.6),sag=0,r=.05)
s=den(cave('3k',15.05,16.95),15.05).cam((15.05,(.8,4.4,-10.6),(0,3.9,0),56),(16.95,(.2,5.0,-5.4),(0,4.3,-.2),48)).act('pim','wave',15.35,len=26)
s=den(cave('3l',16.95,19.27),16.95).cam((16.95,(-.3,4.95,-3.7),(-.15,4.5,-.4),46),(19.27,(-.8,4.85,-3.0),(-.62,4.55,-.6),40)).mob('ruby',(17.0,(2.2,4.0,1.6),90))
s.d['mobs'].pop('ruby');s.d['mobs']['pim'][0]['look']=[-.7,4.5,-.6];s.d['mobs']['pim'].append({**s.d['mobs']['pim'][0],'f':s.f(18.5),'look':[-.5,4.8,-3]})
s=well(p.shot('3m',19.27,21.32,'day'),8).look(**DAY).cam((19.27,(5.3,2.9,-8.4),(0,1.15,-3.9),48),(20.3,(5.1,2.8,-7.8),(0,1.2,-3.5),47),(21.32,(4.8,2.6,-6.6),(0,1.6,-2.5),44))
for m,z,o in(('a',-4.3,0),('b',-5.4,.25)):s.mob(m,*[(19.27+i*.35,(-.1+(.2 if m=='b' else 0),0,z-.12*i),0,{**K,'tilt':[-18 if i%2 else -6,0],'look':[0,1,-1]}) for i in range(7)]).act(m,'reach',19.0,len=80,target=[0,1.05,-3.2],side='r').act(m,'reach',19.0,len=80,target=[0,1.05,-3.2],side='l')
s.rope((0,1.1,-1.8),(0,.95,-6.1),sag=0,r=.05).rope((0,1.1,-1.8),(0,-6,-1.6),sag=0,r=.05)
s.mob('ruby',(19.27,(.55,-3,-1.2),180),(20.3,(.55,-.6,-1.2),180),(20.75,(.55,1,-2.4),180,{'arc':.3}),(21.32,(.55,1,-2.4),180)).mob('pim',(19.27,(-.65,-3,-1.3),180,K),(20.35,(-.65,-.3,-1.3),180,K),(20.85,(-.65,1,-2.4),180,{**K,'arc':.3}),(21.32,(-.65,1,-2.4),180,K)).act('ruby','wipeBrow',20.95,len=12).act('pim','wave',20.95,len=20).mob('h1',(19.27,(-.65,-2,-1.3),180),(20.35,(-.65,1.1,-1.3),180),(20.85,(-.65,2.38,-2.4),180),(21.32,(-.65,2.38,-2.4),180))
C5=((0,1.75,-9.6),(0,1.15,-5.4),46)
def copies(s,t,a,b):return s.mob(a,(t,(.54,0,-5.6),180,{**K,'look':[0,1.5,-9.6]})).mob(b,(t,(-.54,0,-5.6),180,{**K,'look':[0,1.5,-9.6]}))
s=copies(well(p.shot('3n',21.32,21.75,'day')).look(**DAY),21.32,'a','b').cam((21.32,*C5),(21.75,(0,1.7,-9.3),(0,1.15,-5.4),46)).light((0,2,-8),2,5,'#fff0d8')
s=copies(well(p.shot('3o',21.75,22.45,'day')).look(**DAY),21.75,'ga','gb').cam((21.75,(0,1.7,-9.3),(0,1.15,-5.4),46),(22.45,(0,1.55,-9.1),(0,1.13,-5.4),44)).light((0,2,-8),2,5,'#fff0d8')
s=copies(well(p.shot('3p',22.45,23.5,'day'),9).look(**DAY),22.45,'ga','gb').cam((22.45,(0,1.55,-9.1),(0,1.13,-5.4),44),(23.5,(0,1.8,-9.2),(0,1.0,-5.2),48)).light((0,2,-8),2,5,'#c8f0ff')
for m,x in(('ga',.54),('gb',-.54)):
    k=s.d['mobs'][m][0];s.act(m,'ghost',22.62,ein=6,len=60,sat=.1);s.d['mobs'][m]=[k,{**k,'f':s.f(22.8)},{**k,'f':s.f(23.12),'scale':.12},{**k,'f':s.f(23.14),'hidden':True}]
    for i in range(9):splash(s,22.55+.07*i,(x,1.35-.13*i,-5.6),16,2.6+.2*i,.12)
s=well(p.shot('3q',23.5,24.97,'day'),9,[(23.5,1),(24.3,2),(24.97,1)]).look(**DAY).cam((23.5,(2.7,3.3,-7.0),(0,.7,-1.6),52),(24.97,(1.5,4.3,-4.4),(0,-1.5,-.2),54))
s.set(sprays=[{'from':[x,.25,-5.4],'dir':[-x*.13,.95,1],'kind':'spray','keys':[[0,1],[s.f(24.35),1],[s.f(24.6),0]],'speed':9.6,'spread':5,'rate':60,'life':34,'size':.07,'gravity':20,'floor':-7} for x in(.62,-.62)])
for i in range(5):splash(s,23.95+.17*i,(0,-6.8,0),22,6,.13)
s.mob('ruby',(23.5,(-2.9,0,-3.6),-60,{'look':[0,1,-1]})).mob('pim',(23.5,(-3.6,0,-2.7),-70,{**K,'look':[0,1,-1]})).act('ruby','doubleTake',23.8)
s=sign(well(p.shot('3r',24.97,26.37,'day'),8).look(**DAY)).cam((24.97,(-1.5,2.5,-2.2),(.35,1.55,3.3),49),(26.37,(-.8,2.4,-1.9),(.3,1.6,3.3),47)).light((-.4,2.6,1.0),3,4.5,'#fff0d8')
s.d['signs'][0]['hits']=[s.f(25.31),s.f(25.72)]
s.mob('ruby',(24.97,(1.45,.5,3.45),100,{'look':[0,1.8,3.3]})).act('ruby','punch',25.31,target=[.75,1.9,3.3],n=2,every=12).mob('pim',(24.97,(-1.4,.5,3.4),180,{**K,'look':[-.8,1.9,-1]})).act('pim','thumbsUp',25.85,len=16).mob('h1',(24.97,(2.5,1,.2),150)).mob('mom',(24.97,(-2.7,0,4.3),(-1,0,-2))).act('mom','nod',25.6)
s=end3(p.shot('3s',26.37,T,'day'),26.37).cam((26.37,(0,2.1,-.5),(0,1.8,3.35),42),(26.85,(0,2.12,-.65),(0,1.78,3.35),42),(T,*C3)).item('carrot',[(26.37,TH)],size=.75,spin=0)
# ================================================================== the other two places
k=village('kitchen','day');k.fill((-2,0,13),(1,0,13),'cherry_slab[type=top]').block((-2,0,13),'cherry_planks').block((1,0,13),'cherry_planks').fill((-2,0,14),(1,0,14),'air')
W.append(k)
c=World('cave','night');c.fill((-13,-3,-13),(13,14,13),'stone');r=random.Random(9)
for y in range(0,10):
    R0=10.4-(max(0,y-5)**1.6)*.75
    for x in range(-12,12):
        for z in range(-12,12):
            if math.hypot(x+.5,z+.5)<R0+r.random()*.7:c.block((x,y,z),'air')
for _ in range(500):
    x,y,z=r.randint(-12,11),r.randint(-1,9),r.randint(-12,11);d=math.hypot(x+.5,z+.5)
    if y==-1 or d>10.4-(max(0,y-5)**1.6)*.75+.7:c.block((x,y,z),r.choice(['mossy_cobblestone','deepslate','andesite','stone','moss_block','tuff','deepslate']))
c.fill((-2,9,-2),(1,14,1),'air')
for x,z in((-3,-1),(2,0),(0,2),(-1,-3)):c.block((x,10,z),'sea_lantern')
for y,q in((0,4.9),(1,3.8),(2,2.7),(3,1.6)):
    for x in range(-6,6):
        for z in range(-6,6):
            if math.hypot(x+.5,z+.5)<q:c.block((x,y,z),r.choice(['orange_terracotta','orange_concrete_powder','orange_wool','orange_concrete_powder']))
for x,z in((-8,-3),(7,2),(-6,6),(6,-6),(1,9)):c.block((x,0,z),'shroomlight')
for m in W[0].mobs:c.mobs.append(dict(m))
c.items=ITEMS;W.append(c)
c.fill((-20,-3,20),(14,-3,24),'stone');c.__class__=V;c.park=(-18,-2,22)
run(SLUG,W,[P1,P2,P3],CAST)
for x in W:      # the engine tints cherry leaves green like oak; ours are pink
    f=PUB/SLUG/x.id/'world.json';t=f.read_text();d=json.loads(t)
    for b in d['blocks']:
        if b['id']=='cherry_leaves':b['tint']=None
    if json.dumps(d)!=t:f.write_text(json.dumps(d))
