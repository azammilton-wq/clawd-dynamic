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
    w.fill((-1,0,z0),(0,1,z0),'air').fill((-1,2,z0),(0,2,z0),'glass').fill((x0,3,z0),(x1,3,z0),'stripped_cherry_log[axis=x]')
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
    for x,z in HOLE:w.fill((x,-14,z),(x,-1,z),'air').block((x,-10,z),'sea_lantern' if x in(-1,0) and z in(-1,0) else 'light_blue_concrete')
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
DAY=dict(exposure=1.22,sat=1.14,haze=.0006,fogNear=70,fogFar=240)
NIGHT=dict(exposure=1.25,sat=1.1)
# ================================================================== PART 1
p=P1=Part(SLUG,1);w=p.w;T=p.T
def twins1(s,t,hold=True):
    for i,x in(('a',-.6),('b',.6)):s.mob(i,(t,(x,0,8.1),0,{**K,'look':[x*.3,1.6,13]}))
    if hold:
        for i,x,d in(('a',-.6,'l'),('b',.6,'r')):s.act(i,'reach',t-1,len=round((min(s.t1,t+99)-t+3)*30),target=[x*.12,.95,8.75],side=d)
    doors(s,[(t,1)]).light((0,2.0,11),2.2,6,'#ffd9a0').light((0,1.6,9.6),1.6,3.5,'#fff0d8');return well(s,5).look(**DAY)
C0=((0,1.62,12.3),(0,1.18,8),56);HANDS=(0,.86,8.72)
s=twins1(p.shot('1a',0,1.7,'day'),0,False).cam((0,*C0),(.3,(0,1.62,11.5),(0,1.25,6),58),(.62,(0,1.85,8.9),(0,1.15,1),62),(.8,(0,2.5,7),(0,.8,0),62),(1.1,(0,4.2,3.4),(0,0,-.2),62),(1.7,(0,6.4,.8),(0,-4,0),56),ease='linear')
for i,x,d in(('a',-.6,'l'),('b',.6,'r')):s.act(i,'reach',-1,len=36,target=[x*.12,.95,8.75],side=d,eout=4)
s.item('carrot',[(0,HANDS),(.16,(0,.8,8.7)),(.4,(0,2.6,6.6)),(.8,(0,3.4,2.6)),(1.1,(0,2.2,.5)),(1.7,(0,-6.5,0))],ease='linear',size=.62,spin=0)
s=well(p.shot('1b',1.7,2.55,'day'),6,[(1.7,.6),(2.55,1.6)]).look(**DAY).cam((1.7,(0,6.4,.8),(0,-4,0),56),(2.55,(0,4.6,.7),(0,-4,0),56))
s.item('carrot',[(1.7,(0,-6.5,0)),(1.8,(0,-9,0))],size=.7);splash(s,1.78,n=40,speed=7)
s=well(p.shot('1c',2.55,4.14,'day')).look(**DAY).cam((2.55,(.9,1.9,-6.6),(0,1.5,0),48),(4.14,(-.3,2.1,-5.6),(0,1.75,0),46))
for x in(-.55,.55):s.item('carrot',[(2.55,(x*.4,-2,-.5)),(2.95,(x*.9,2.7,-.6)),(3.3,(x,1.75,-.8)),(4.14,(x,1.8,-.8))],size=1.05,spin=0)
splash(s,2.7,(0,.4,-.4),46,9);splash(s,2.95,(0,.8,-.4),30,7)
s=well(p.shot('1d',4.14,6.2,'day')).look(**DAY).cam((4.14,(1.9,2.1,-6.4),(-.3,1.75,-2.4),44),(6.2,(1.1,2.0,-5.6),(.15,1.8,-2.4),42))
s.mob('pim',(4.14,(-1.1,1,-2.5),-90,{**K,'look':[1,1.6,-5]}),(5.1,(.05,1,-2.5),-90,{**K,'look':[1,1.6,-5]}),(5.3,(.1,1,-2.5),-120,{**K,'look':[.4,1.4,-4]})).act('pim','balance',4.2,len=60).item('carrot',[(4.14,(-.75,1.75,-2.85)),(5.1,(.4,1.75,-2.85)),(5.35,(.45,2.3,-2.4)),(5.65,(.25,1.5,-1.8)),(6.0,(.2,-.4,-1.2))],ease='linear',size=.45,spin=2)
def low(id,t0,t1,env='day'):return well(p.shot(id,t0,t1,env),6).look(**DAY)
s=low('1e',6.2,7.61).cam((6.2,(0,-6.1,.5),(0,1,-1.7),62),(7.61,(0,-5.7,.5),(0,1,-1.7),60)).mob('pim',(6.2,(0,.6,-3.0),0,{**K,'tilt':[30,0],'look':[0,-5,0]}),(6.7,(0,.6,-2.9),0,{**K,'tilt':[42,0],'look':[0,-5,0]})).act('pim','headGrab',7.0,len=40)
s.item('carrot',[(6.2,(.1,1.6,-1.6)),(6.45,(.1,1.5,-1.5)),(7.45,(0,-5.3,-.1)),(7.6,(0,-7.5,0))],ease='linear',size=.6,spin=5)
CR=((0,2.45,.9),(0,1.55,-3),58)      # over the hole, looking at the rim: the "two of them" picture
s=well(p.shot('1f',7.61,9.3,'day',8)).look(**DAY,).cam((7.61,(0,2.3,1.1),(0,1.4,-3),58),(9.3,*CR)).mob('pim',(7.61,(0,0,-10),0,K),(8.55,(0,0,-4.6),0,{**K,'gait':'run'}),(8.75,(0,.5,-3.5),0,{**K,'look':[0,1.3,-2]})).act('pim','doubleTake',9.0)
def pair(s,it,t=None,x=.38,z=-2.45,size=.62,y=1.32):
    for k in(-x,x):s.item(it,[(s.t0,(k,y,z))] if t is None else [(t-.32,(k*.5,-3,-1)),(t,(k*1.1,2.5,-1.9)),(t+.22,(k,y,z))],size=size,spin=0)
    return s
pair(s,'carrot')
s=pair(well(p.shot('1g',9.3,10.65,'day')).look(**DAY),'carrot').cam((9.3,(0,1.5,-.9),(0,1.45,-3),52),(10.65,(0,1.55,-1.15),(0,1.5,-3),50)).mob('pim',(9.3,(0,.5,-3.7),0,{**K,'look':[-.5,1.3,-2.4]}),(9.8,(0,.5,-3.6),0,{**K,'look':[-.5,1.3,-2.4]}),(10.05,(0,.5,-3.6),0,{**K,'look':[.5,1.3,-2.4]}),(10.65,(0,.5,-3.6),0,{**K,'look':[0,1.9,1]}))
s=well(p.shot('1h',10.65,12.1,'day')).look(**DAY).cam((10.65,(-5.4,1.9,-3.6),(-.4,1.35,-1.9),42),(12.1,(-4.8,1.9,-2.8),(-.2,1.3,-1.6),42)).mob('pim',(10.65,(0,.5,-3.5),0,{**K,'look':[-1,1.3,-1]})).act('pim','throw' if 0 else 'armsUp',10.9,len=8)
s.item('bread',[(10.65,(0,2.0,-3.2)),(11.1,(0,2.15,-3.3)),(11.4,(0,2.7,-1.9)),(11.85,(0,.2,-.4)),(11.95,(0,-1,-.3))],ease='linear',size=.7,spin=3,yaw=90);splash(s,11.95,(0,.2,-.3),36,7)
s=pair(well(p.shot('1i',12.1,13.46,'day')).look(**DAY),'bread',12.5,size=.72).cam((12.1,(0,2.4,1.0),(0,1.5,-3),58),(13.46,*CR)).mob('pim',(12.1,(0,.5,-3.5),0,{**K,'look':[0,1,-1]})).act('pim','armsUp',12.75,len=16);splash(s,12.25,(0,.3,-1),30,8)
s=low('1j',13.46,14.6).cam((13.46,(0,-6.1,.5),(0,1,-1.7),62),(14.6,(0,-5.8,.5),(0,1,-1.7),60)).mob('pim',(13.46,(0,.6,-3.0),0,{**K,'tilt':[34,0],'look':[0,-5,0]})).mob('h1',(13.46,(0,.9,-1.7),180,{'tilt':[0,0]}),(13.7,(0,.8,-1.5),160),(14.55,(0,-5.6,-.3),-60)).act('h1','flap',13.5,len=40).act('pim','reach',13.4,len=8,target=[0,.6,-1.5])
s=well(p.shot('1k',14.6,16.4,'day')).look(**DAY).cam((14.6,(0,2.4,1.0),(0,1.5,-3),58),(16.4,(0,2.3,.5),(0,1.5,-3.2),56))
for i,(h,x) in enumerate((('h1',-.5),('h2',.5))):s.mob(h,(14.6,(x*.5,-2,-1),180),(14.85,(x,2.2,-1.9),180),(15.0,(x,1,-2.5),180),(15.4,(x,1,-2.5),180),(15.65,(x,1.0,-3.2),180,{'arc':.5}),(16.4,(x*.8,0,-7),180,{'gait':'run'})).act(h,'flap',14.6,len=14).act(h,'peck',15.1,len=8).act(h,'flap',15.4,len=30)
s.set(eyes=[{'mob':h,'open':s.f(15.0),'color':'#ff3a20'} for h in('h1','h2')]);splash(s,14.7,(0,.3,-1),36,8)
s.mob('pim',(14.6,(0,.5,-3.5),0,{**K,'look':[0,1,-1]}),(15.2,(0,.5,-3.5),0,{**K,'look':[0,1,-1]}),(15.35,(0,0,-4.4),0,K),(15.45,(0,0,-4.6),180,{**K,'gait':'run'}),(16.4,(0,0,-10.5),180,{**K,'gait':'run'})).act('pim','panicJump',15.0,len=8)
s=p.shot('1l',16.4,18.75,'feast').look(**DAY).cam((16.4,(-3.4,2.5,-3.6),(-1.2,1.0,-8.4),52),(18.75,(2.6,3.0,-3.2),(.4,1.1,-8.4),54))
for i,(m,x) in enumerate((('v1',-3.6),('v2',-2.1),('mom',-.6),('v3',.9),('v4',2.3),('v5',3.7))):s.mob(m,(16.4,(x,0,-9.5),(0,0,-3))).act(m,'bounce',16.6+.13*i,len=60)
s.mob('pim',(16.4,(-.1,0,-6.6),-50,{**K,'look':[2,2,-3]})).act('pim','armsUp',17.2,len=30).mob('h1',(16.4,(1.7,0,-6.3),60),(18.75,(-.9+2.2,0,-5.9),90)).mob('h2',(16.4,(2.3,0,-6.6),60),(18.75,(1.9,0,-6.2),90)).mob('ruby',(16.4,(-1.9,0,-6.7),(-1.9,0,-9))).act('ruby','wave',17.3,len=20)
for i,it in enumerate(('bread','apple','carrot','pumpkin_pie','baked_potato','cooked_chicken')):
    for d in(-.16,.16):s.item(it,[(16.4,(-1.75+i*.72+d,1.3,-7.55+d*.5))],size=.5,spin=0,yaw=20*d)
s=well(p.shot('1m',18.75,20.35,'night'),9).look(**NIGHT).light((0,1.2,-1.9),2.2,3.5,'#7fe0ff').cam((18.75,(-2.6,1.5,.6),(0,1.6,-3),44),(20.35,(-1.9,1.35,.3),(0,1.45,-2.8),42)).mob('pim',(18.75,(0,.5,-3.6),0,{**K,'look':[0,-6,0]}),(19.6,(0,.5,-3.4),0,{**K,'look':[0,-6,0]}),(20.35,(0,.6,-3.05),0,{**K,'tilt':[28,0],'look':[0,-6,0]}))
s=well(p.shot('1n',20.35,21.45,'night'),9).look(**NIGHT).light((0,-1.5,-1.4),2,5,'#7fe0ff').cam((20.35,(0,-6.1,.5),(0,1,-1.7),62),(21.45,(0,-6.0,.5),(0,1,-1.5),62)).mob('pim',(20.35,(0,.6,-3.0),0,{**K,'tilt':[34,0],'look':[0,-5,0]}),(20.75,(0,.8,-2.7),0,{**K,'tilt':[62,0],'look':[0,-5,0]}),(20.9,(0,.8,-2.2),0,{**K,'tilt':[100,0]}),(21.4,(0,-5.4,-.4),0,{**K,'tilt':[165,20]})).act('pim','windmill' if 0 else 'armsUp',20.75,len=30)
s=well(p.shot('1o',21.45,22.05,'night'),12,[(21.45,1),(21.6,2),(22.05,.8)]).look(**NIGHT).cam((21.45,(3.4,3.2,-8.4),(0,1.0,0),50),(22.05,(3.2,3.1,-8.0),(0,1.0,0),50));splash(s,21.48,(0,.6,0),60,10,.16)
D0=((-.55,1.75,14.6),(.1,1.25,8),54)
s=doors(p.shot('1p',22.05,24.02,'day'),[(22.05,0),(22.93,0),(23.35,1)]).look(**{**DAY,'exposure':1.15}).cam((22.05,(-.8,1.8,14.9),(.2,1.4,9),54),(24.02,*D0)).mob('mom',(22.05,(.5,0,12.6),180),(22.85,(.25,0,10.7),180),(23.1,(.25,0,10.75),180),(23.5,(.75,0,11.7),180)).act('mom','reach',22.9,len=10,target=[0,1,9.9])
for i,x in(('a',-.6),('b',.6)):s.mob(i,(22.05,(x,0,8.1),0,{**K,'look':[x*.3,1.6,13]}))
s.light((0,2.4,12.6),2,7,'#ffd9a0').light((0,1.6,9.6),2.4,4,'#fff0d8',keys=[(23.0,0),(23.35,1)])
s=doors(p.shot('1q',24.02,25.6,'day'),[(24.02,1)]).look(**DAY).cam((24.02,(0,1.55,5.3),(0,1.45,10),46),(25.6,(0,1.5,6.0),(0,1.5,10),42)).mob('mom',(24.02,(0,0,9.8),180)).act('mom','doubleTake',24.45).act('mom','headGrab',25.05,len=40).light((0,2.0,8.2),2.4,4,'#fff0d8')
for i,x in(('a',-.62),('b',.62)):s.mob(i,(24.02,(x,0,8.1),0,{**K,'look':[0,1.6,10]}))
s=twins1(p.shot('1r',25.6,T,'day'),25.6).cam((25.6,*D0),(T,*C0)).mob('mom',(25.6,(.75,0,12.3),180)).act('a','talk',25.76,len=48,side='r').act('b','talk',25.76,len=48,side='l').item('carrot',[(25.6,HANDS)],size=.62,spin=0)
run(SLUG,W,[p],CAST)
