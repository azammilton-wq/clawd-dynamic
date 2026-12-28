"""The Eleventh Sheep. Run from the engine folder. +z is the forest, -z falls away to the village; screen right is -x when we look at the forest."""
import sys;sys.path.insert(0,'/home/user/clawd-dynamic/projects/block-stories/kit')
from kit import *
import skins
SLUG='sheep';SK='mc-assets/custom/skins/wide/'
skins.skin(SK+'sheep_kid.png','#7a4a22','#f0c39b','#3f7fc4','#e8d9a8','#5b4a3a','#3a2c22','#4a7a3a',seed=5)
FL=[f's{i}' for i in range(10)];E='s10';ALL=FL+[E]
CAST=['ruby','kid','shep','v1','v2']+ALL
R3=random.Random(7)
FX,FZ0,FZ1=6,-4,10          # the fence
class Hill(World):
    def _park(s):
        for i,m in enumerate(s.mobs):m['at']=[-25+i,-6 if 0 else 0,25]
def base(id,preset,ground='grass_block',plants=('short_grass','short_grass','short_grass','poppy','oxeye_daisy','dandelion'),n=150,snow=False,hide=True):
    w=Hill(id,preset,seed=3);r=random.Random(11)
    w.fill((-26,-8,-46),(26,-6,30),'dirt').fill((-26,-5,-9),(26,-2,30),'dirt').fill((-26,-1,-9),(26,-1,30),ground).fill((-26,-6,-46),(26,-6,-16),ground)
    for i in range(1,6):w.fill((-26,-8,-9-i),(26,-2-i,-9-i),'dirt').fill((-26,-1-i,-9-i),(26,-1-i,-9-i),ground)
    # the path from the gate down to the village
    P='dirt_path' if not snow else 'gravel'
    for i in range(0,6):w.fill((0,-1-i,-9-i),(1,-1-i,-9-i),P)
    w.fill((0,-1,-8),(1,-1,-4),P).fill((0,-6,-40),(1,-6,-15),P).fill((-14,-6,-31),(15,-6,-30),P)
    # fence, with the gate in the near side
    fz=lambda x,z,a:w.block((x,0,z),'stripped_oak_log' if a=='P' else f'oak_fence_gate[facing={a},in_wall=false,open=false]')
    for z in(FZ0,FZ1):
        for x in range(-FX+1,FX):
            if z==FZ0 and x in(0,1):continue
            fz(x,z,'south')
    for x in(-FX,FX):
        for z in range(FZ0+1,FZ1):fz(x,z,'east')
        fz(x,FZ0,'P');fz(x,FZ1,'P')
    for x in(-1,2):fz(x,FZ0,'P');w.block((x,1,FZ0),'lantern')
    # the forest: a black wall
    for x in range(-26,27):
        for z in range(12,19):
            if z==12 and x%4 not in(3,) or z in(13,15,17):continue
            if (x*5+z*3)%7 in(0,3) or z==12:w.fill((x,0,z),(x,6,z),'dark_oak_log')
    w.fill((-26,0,19),(26,9,19),'black_concrete').fill((-26,-1,12),(26,-1,29),'podzol' if not snow else ground)
    for x in range(-26,27,2):
        a=r.randint(0,1);h=r.randint(8,11);w.fill((x,5+a,12-r.randint(0,1)),(x+1,h,20),'dark_oak_leaves')
        if snow:w.fill((x,h+1,12),(x+1,h+1,20),'snow_block')
    for x in range(-24,26,5):w.fill((x,9,14+r.randint(0,3)),(x+2,12+r.randint(0,2),18),'spruce_leaves')
    # village
    for cx,z0,kw in((-8,-28,{}),(9,-28,dict(wall='white_terracotta',log='dark_oak_log',roof='brick')),(-10,-42,dict(wall='white_terracotta',log='dark_oak_log')),(8,-41,{}),(-19,-29,dict(roof='brick'))):w.house(cx,z0,-5,**kw)
    for x,z in((-3,-30),(4,-33),(-3,-20),(4,-21)):w.lamp(x,z,-5)
    w.tree(18,-24,-5).tree(-17,-18,-5).tree(17,-3)
    for _ in range(n):
        x,z=r.randint(-24,24),r.randint(-8,11)
        if x in(-1,0,1,2) and z<-3 or abs(x) in(FX,) or z in(FZ0,FZ1) or(abs(x)<FX and FZ0<z<FZ1 and r.random()<.72):continue
        w.block((x,0,z),r.choice(plants))
    for _ in range(50):
        x,z=r.randint(-24,24),r.randint(-44,-16)
        if (x in(-1,0,1,2)) or -32<z<-29 or any(abs(x-c)<6 and a-2<z<a+8 for c,a in((-8,-28),(9,-28),(-10,-42),(8,-41),(-19,-29))):continue
        w.block((x,-5,z),r.choice(plants))
    w.block((1,-1,8),'coarse_dirt')
    if hide:                     # the tall grass Ruby hides in, by the side fence
        for x,z in((5,6),(5,7),(5,9),(4,9),(4,6),(3,9)):w.block((x,0,z),'fern' if (x+z)%2 else 'short_grass')
    w.mob('ruby','player','ruby').mob('kid','player','sheep_kid').villager('shep','plains','shepherd').villager('v1','plains','farmer').villager('v2','plains','librarian')
    for s in ALL:w.mob(s,'sheep')
    w.items=['red_dye','brush','wheat'];w.backdrop={'mountains':26,'trees':.5};return w
SNOWP=('fern',)
mark=World('mark');mark.fill((-4,0,-2),(3,3,1),'red_wool')
pelt=World('pelt')                 # a sheepskin: hood over the head, cape down the back, the red mark between the shoulders
pelt.fill((-4,6,-5),(3,6,3),'white_wool').fill((-4,1,-4),(-4,6,2),'white_wool').fill((3,1,-4),(3,6,2),'white_wool').fill((-4,-5,-5),(3,6,-5),'white_wool').fill((-5,-5,-5),(-5,1,-3),'white_wool').fill((4,-5,-5),(4,1,-3),'white_wool')
pelt.fill((-6,4,-2),(-5,5,-1),'white_wool').fill((4,4,-2),(5,5,-1),'white_wool').fill((-2,-3,-6),(1,0,-6),'red_wool')
cape=World('cape');cape.fill((-4,-5,-5),(3,0,-5),'white_wool').fill((-5,-5,-5),(-5,0,-2),'white_wool').fill((4,-5,-5),(4,0,-2),'white_wool').fill((-5,1,-5),(4,1,-2),'white_wool').fill((-2,-3,-6),(1,0,-6),'red_wool')
def pair(id,b):w=World(id);return w.fill((-4,0,0),(-3,1,0),b).fill((2,0,0),(3,1,0),b)
eyes=pair('eyes','ochre_froglight')
spark=World('spark');spark.block((-3,0,-1),'ochre_froglight').block((2,0,-1),'ochre_froglight')
beast=World('beast');beast.fill((-5,0,1),(4,15,9),'gray_concrete').fill((-3,16,2),(2,18,7),'gray_concrete').fill((-6,10,3),(5,14,8),'gray_concrete').fill((-4,12,0),(-3,13,0),'ochre_froglight').fill((2,12,0),(3,13,0),'ochre_froglight').fill((-4,17,2),(-3,20,3),'gray_concrete').fill((2,17,2),(3,20,3),'gray_concrete')
W=[base('day','day'),base('dusk','sunset'),base('night','night'),base('snowday','day','snow_block',SNOWP,20,True),base('snownight','night','snow_block',SNOWP,20,True),
   base('flowernight','night',plants=('poppy','oxeye_daisy','dandelion','cornflower','red_tulip','pink_tulip'),n=420),mark,pelt,eyes,beast,spark,cape]
# ---------------------------------------------------------------- the picture everyone counts in
HOOK=((0,11.2,-12.4),(0,0,2.6),42.5)
SPOT=[(2.8,6.6,60),(.1,6.9,-110),(-2.9,6.4,100),(1.75,4.3,-70),(-1.4,4.2,75),(2.5,2.3,105),(.1,2.25,-80),(-2.3,2.2,-100),(1.5,.45,80),(-1.25,.25,-65)]
EDGE=(1.7,8.8)                        # where the eleventh stands (on the worn patch)
def ahead(at,fc,h=.9,d=6,dy=0):a=math.radians(fc);return [at[0]-math.sin(a)*d,at[1]+h+dy,at[2]+math.cos(a)*d]
def sheep(s,id,*keys,red=False,still=False,glow=None,pop=None):
    """keys (t,(x,z)|(x,y,z),facing[,extra]); red = the painted mark rides along; still = the head never moves"""
    K=[]
    for k in keys:
        t,a,fc=k[:3];e=dict(k[3]) if len(k)>3 else {};a=(a[0],0,a[1]) if len(a)==2 else tuple(a)
        if isinstance(fc,(tuple,list)):fc=yaw(a,(fc[0],0,fc[-1]))
        if still and 'look' not in e:e['look']=ahead(a,fc)
        K.append((t,a,fc,e))
    s.mob(id,*K)
    if red:
        o=dict(ease='linear')
        s.n['movers'].append({'set':'mark','path':[{'f':s.f(t),'at':[a[0],a[1]+.86,a[2]],'facing':fc,'ease':'linear',**({'arc':e['arc']} if 'arc' in e else {})} for t,a,fc,e in K],'scale':[[0,.1]] if pop is None else [[s.f(pop),0],[s.f(pop)+3,.125],[s.f(pop)+7,.1]]})
    return s
def flock(s,red=False,still=False,ids=FL,spots=SPOT,skip=()):
    for id,(x,z,f) in zip(ids,spots):
        if id not in skip:sheep(s,id,(s.t0,(x,z),f),red=red,still=still)
    return s
def nl(s,**k):return s.look(**{**dict(exposure=1.4,hemi=2.5,lamp=9),**k})
def turn(s,id,at,t0,t1,f0,f1,red=True):
    """a slow turn on the spot: the head leads, the body follows"""
    K=[];n=round((t1-t0)*10);e=lambda u:max(0,min(1,u))**2*(3-2*max(0,min(1,u)))
    for i in range(n+1):
        u=i/n;b=f0+(f1-f0)*e(u*1.25-.25);h=f0+(f1-f0)*e(u*1.45);h=b+max(-65,min(65,h-b));K.append((t0+i*.1,at,b,{'look':ahead((at[0],0,at[1]),h,1.1)}))
    return sheep(s,id,*K,red=red)
def glint(s,at,fc,*k):a=math.radians(fc);s.mover('spark',[(s.t0,(at[0]-math.sin(a)*.9,1.27,at[1]+math.cos(a)*.9),fc)],scale=[(t,v*.0625) for t,v in k],ease='linear');return s
def skin_on(s,*keys,dy=1.38):s.mover('pelt',[(t,(a[0],a[1]+dy,a[2]),f) for t,a,f in keys],scale=[(s.t0,.1)],ease='linear');return s
exec(open('/home/user/clawd-dynamic/projects/block-stories/sheep/parts.py').read())
run(SLUG,W,PARTS,CAST)
