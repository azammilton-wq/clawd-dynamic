"""The Tower of Lies: skins, worlds and helpers. story.py stages the shots."""
import sys,random,math,json
sys.path.insert(0,'/home/user/clawd-dynamic/projects/block-stories/kit')
from kit import *
import skins
from PIL import Image
SLUG='tower'
def _key(s,b):
    M=s.__dict__.setdefault('_keys',{})      # short unique palette names (the kit's own run past 24 letters with many blocks)
    if b not in M:M[b]='p%d_'%len(M)+''.join(c if c.isalnum() else '_' for c in b)[:16];s.pal[M[b]]=b
    return M[b]
World._p=_key
# ---------------------------------------------------------------- people
def make_skins():
    D='mc-assets/custom/skins/wide/tower_'
    def px(n,cells):
        I=Image.open(D+n+'.png')
        for (x,y,w,h),c in cells:
            for a in range(w):
                for b in range(h):I.putpixel((x+a,y+b),tuple(int(c[i:i+2],16) for i in(1,3,5))+(255,))
        I.save(D+n+'.png')
    S=lambda n,*a,**k:skins.skin(D+n+'.png',*a,**k)
    S('baker','#7a4a2a','#f0c09a','#e98fa6','#ffffff','#8a5a3c','#5a3a28','#4a7a3a',hood='#fbfbf6',seed=4)
    px('baker',[((21,21,6,11),'#fbfbf6'),((4,20,4,5),'#fbfbf6'),((20,52,4,5),'#fbfbf6'),((24,20,1,1),'#fbfbf6')])
    S('fisher','#d8d8d4','#e2ab82','#2f6f9e','#f2c14b','#3c4654','#26303a','#2a6aa8',hood='#f2c14b',seed=5)
    px('fisher',[((9,13,6,3),'#eeeeea'),((11,14,2,1),'#a8553f'),((8,13,1,3),'#d8d8d4'),((15,13,1,3),'#d8d8d4'),((21,20,1,8),'#f2c14b'),((26,20,1,8),'#f2c14b')])
    for n,coat,sash in(('mayor','#4b2a6e','#d8342c'),('mayor2','#1f6b4a','#f2c14b')):
        S(n,'#5c5c62','#eebc98',coat,'#e8b93a','#2a2632','#17151c','#3a2a1a',seed=6)
        px(n,[((9,13,6,1),'#4a4a50'),((8,14,1,1),'#4a4a50'),((15,14,1,1),'#4a4a50'),((11,14,2,1),'#8f4636'),((9,11,2,1),'#4a4a50'),((13,11,2,1),'#4a4a50')]+[((20+i,20+i,2 if i<7 else 1,2),sash) for i in range(8)]+[((23,29,2,2),'#ffd75a')])
        I=Image.open(D+n+'.png');I.paste((0,0,0,0),(32,0,64,16));I.save(D+n+'.png')
# ---------------------------------------------------------------- tower
FLOORS=[('stone_bricks','stripped_oak_log','cobblestone_stairs','mossy_stone_bricks'),('white_terracotta','dark_oak_log','dark_oak_stairs','white_terracotta'),('bricks','stone_bricks','brick_stairs','bricks'),('oak_planks','oak_log','oak_stairs','oak_planks'),
 ('light_blue_terracotta','birch_log','birch_stairs','light_blue_terracotta'),('cobblestone','spruce_log','spruce_stairs','mossy_cobblestone'),('yellow_terracotta','stripped_spruce_log','spruce_stairs','yellow_terracotta'),('cherry_planks','cherry_log','cherry_stairs','cherry_planks'),
 ('deepslate_bricks','polished_deepslate','deepslate_brick_stairs','cracked_deepslate_bricks'),('sandstone','stripped_birch_log','sandstone_stairs','cut_sandstone'),('green_terracotta','stripped_oak_log','oak_stairs','green_terracotta'),('birch_planks','stripped_dark_oak_log','dark_oak_stairs','birch_planks')]
FLOORS_B=[('red_sandstone','stripped_acacia_log','red_sandstone_stairs','red_sandstone'),('white_terracotta','acacia_log','acacia_stairs','white_terracotta'),('orange_terracotta','stripped_acacia_log','acacia_stairs','orange_terracotta'),('smooth_sandstone','stripped_jungle_log','jungle_stairs','cut_sandstone'),('cyan_terracotta','stripped_birch_log','birch_stairs','cyan_terracotta'),('warped_planks','stripped_warped_stem','warped_stairs','warped_planks'),('mangrove_planks','mangrove_log','mangrove_stairs','mangrove_planks')]
H=4
def tower(id,n,styles=FLOORS,seed=7,top=0,flag=True):
    """origin = top of the walls; floor k (0 = highest) fills y -4(k+1)..-4k-1. Front face z=-3, ladder at x=0,z=-4 all the way."""
    w=World(id,'day');r=random.Random(seed);last=None;dx=0
    for k in range(n):
        y=-H*(k+1);L=styles[k%len(styles)] if k<len(styles) else r.choice([s for s in styles if s is not last and 'deepslate' not in s[0] and s[0]!='cobblestone']);last=L;wall,log,led,alt=L
        rr=random.Random(seed*100+k);a,b=-3+dx,3+dx
        w.walls((a,y,-3),(b,y+3,3),wall)
        for _ in range(7):
            x=rr.randint(a,b);w.block((x,y+rr.randint(0,3),-3),alt)
        for x in(a,b):
            for z in(-3,3):w.fill((x,y,z),(x,y+3,z),log)
        # ledge between floors
        for x in range(a-1,b+2):
            if x!=0:w.block((x,y+3,-4),f'{led}[facing=south,half=top,shape=straight]')
            w.block((x,y+3,4),f'{led}[facing=north,half=top,shape=straight]')
        for z in range(-3,4):w.block((a-1,y+3,z),f'{led}[facing=east,half=top,shape=straight]');w.block((b+1,y+3,z),f'{led}[facing=west,half=top,shape=straight]')
        # windows, a silly door now and then
        for x in(-2,2):
            if x+dx*0 in(a,b):x+=1 if x<0 else -1
            if rr.random()<.16:w.door(x,y,-3,facing='south',wood=rr.choice(['spruce','oak','birch','cherry']))
            else:w.fill((x,y+1,-3),(x,y+2,-3),'glass');w.fill((x,y+1,-2),(x,y+2,-2),'glowstone');(rr.random()<.45) and w.block((x,y,-4),f'{led}[facing=south,half=top,shape=straight]').block((x,y+1,-4),rr.choice(['poppy','oxeye_daisy','cornflower','red_tulip']) if 0 else 'moss_carpet')
        for q,xx in((-1,a),(1,b)):
            for z in(-1,1):w.fill((xx,y+1,z),(xx,y+2,z),'glass');w.fill((xx-q,y+1,z),(xx-q,y+2,z),'glowstone')
        if rr.random()<.5:w.block((rr.choice([a-1,b+1]),y+2,-4),'lantern[hanging=true]')
        if rr.random()<.25:w.fill((b+1,y,-1),(b+2,y,1),'spruce_planks').fill((b+2,y+1,-1),(b+2,y+1,1),'spruce_slab')
        w.fill((0,y,-4),(0,y+3,-4),'ladder[facing=north]')
        s=r.choice([-1,0,1,1 if k%8<4 else -1]);dx=max(-1,min(1,dx+s))
    if top is not None:
        w.fill((-4,0,-4),(4,0,4),'spruce_planks');w.block((0,0,-4),'ladder[facing=north]')
        for i in range(-4,5):
            for x,z in((i,-4),(i,4),(-4,i),(4,i)):
                if (x,z)==(0,-4):continue
                w.block((x,1,z),'stone_brick_slab' if i%2 else 'stone_bricks')
        for x,z in((-4,-4),(4,-4),(-4,4),(4,4)):w.block((x,2,z),'lantern')
        if flag:w.fill((3,1,3),(3,7,3),'stripped_spruce_log');w.fill((0,5,3),(2,6,3),'blue_wool').block((-1,6,3),'blue_wool')
    return w
def hat():
    w=World('hat');w.fill((-6,0,-6),(5,0,5),'black_wool').fill((-4,1,-4),(3,2,3),'red_concrete').fill((-4,3,-4),(3,8,3),'black_wool');return w
def cloud(id='cloud',dens=.5):
    w=World(id,'day',seed=5)
    for gx in range(-9,10):
        for gz in range(-9,10):
            if abs(gx)<=1 and abs(gz)<=1:continue
            if w.r.random()<dens:
                x,z=gx*6,gz*6;w.fill((x-3,0,z-3),(x+2,w.r.choice([1,1,2]),z+2),'snow_block')
    return w
# ---------------------------------------------------------------- worlds
CASTV=[('v1','plains','librarian'),('v2','taiga','farmer'),('v3','savanna','shepherd'),('o1','desert','cleric'),('o2','desert','none'),('o3','desert','mason')]
CASTP=['ruby','pim','baker','fisher','mayor','mayor2'];CAST=CASTP+[v[0] for v in CASTV]+['hen','hen2']
ITEMS=['bread','cod','salmon','paper','iron_ingot']
def cast(w):
    for n in CASTP:w.mob(n,'player',n if n in('ruby','pim') else 'tower_'+n)
    for n,t,j in CASTV:w.villager(n,t,j)
    w.mob('hen','chicken','chicken_temperate').mob('hen2','chicken','chicken_temperate');w.items=ITEMS;return w
def stall(w,cx,z,a,b,goods):
    for x in(cx-2,cx+2):
        for zz in(z,z+2):w.fill((x,0,zz),(x,2,zz),'stripped_spruce_log')
    for i,x in enumerate(range(cx-2,cx+3)):w.fill((x,3,z-1),(x,3,z+3),a if i%2 else b)
    w.fill((cx-1,0,z),(cx+1,0,z),'barrel[facing=up,open=false]')
    for x,g in zip((cx-1,cx,cx+1),goods):w.block((x,1,z),g)
def flat(w,x,y,z0,z1):
    for zz in range(z0,z1):
        pass
def town(id,preset,back=True,alt=False):
    """tower stands at the origin. Fronts of the houses face -z."""
    w=World(id,preset,45,150,seed=3);R=w.r;w.fill((-50,-2,-104),(50,-1,46),'grass_block')
    for x in range(-13,14):
        for z in range(-17,14):
            d=math.hypot(x,(z+2)*.9)
            if d<13+R.random()*1.2:w.block((x,-1,z),R.choice(['sandstone','smooth_sandstone','cut_sandstone','sandstone'] if alt else ['stone_bricks','stone_bricks','andesite','cobblestone','polished_andesite','mossy_stone_bricks']))
    for z in range(-102,-14):
        for x in(-1,0,1):w.block((x,-1,z),'dirt_path')
    for x in range(-40,41):
        for z in(15,14,-22,-23,-42):w.block((x,-1,z),'dirt_path')
    for x in range(-6,7):
        for z in range(-6,7):
            d=max(abs(x),abs(z))
            if d>=4 and not(abs(x)<2 and z<0):w.block((x,-1,z),R.choice(['cobblestone','coarse_dirt','gravel','cracked_stone_bricks']))
            if d==5 and abs(x)>1 and R.random()<.55:w.block((x,0,z),R.choice(['cobblestone_slab','cobblestone','stone_brick_slab','cobblestone_slab']))
    P=[('white_terracotta','dark_oak_log','dark_oak'),('birch_planks','stripped_oak_log','spruce'),('white_terracotta','spruce_log','brick'),('yellow_terracotta','dark_oak_log','dark_oak'),('light_blue_terracotta','stripped_spruce_log','spruce'),('oak_planks','oak_log','brick'),('cherry_planks','cherry_log','dark_oak')]
    if alt:P=[('red_sandstone','stripped_acacia_log','acacia'),('white_terracotta','acacia_log','acacia'),('orange_terracotta','stripped_acacia_log','mangrove'),('smooth_sandstone','stripped_jungle_log','warped'),('cut_sandstone','acacia_log','mangrove')]
    spots=[(-31,17),(-21,17),(-11,18),(0,19),(11,18),(21,17),(31,17),(-20,4),(20,4),(-21,-8),(21,-9),(-30,-4),(31,-3)]+[(-32,-34),(-21,-33),(-10,-34),(10,-34),(21,-33),(32,-34),(-28,-52),(-14,-53),(14,-53),(28,-52),(-38,-70),(-26,-69),(-13,-71),(12,-70),(25,-71),(37,-69),(-32,-87),(-19,-88),(-7,-87),(7,-88),(19,-86),(32,-87),(-33,30),(-20,31),(-7,31),(7,31),(20,31),(33,30)]
    for i,(x,z) in enumerate(spots):a=P[i%len(P)];w.house(x,z,wall=a[0],log=a[1],roof=a[2]);z<-25 and w.fill((x-1,1,z+5),(x+1,2,z+5),'glowstone')
    if not alt:stall(w,-10,-5,'red_wool','white_wool',['hay_block','hay_block','hay_block']);stall(w,10,-5,'light_blue_wool','white_wool',['blue_ice','barrel[facing=up,open=true]','blue_ice'])
    for x,z in((-11,-13),(11,-13),(-13,0),(13,0),(-9,-27),(9,-27),(-5,-40),(5,-40),(-16,-24),(16,-24),(-16,14),(16,14),(-3,-62),(3,-66),(-3,-80),(3,-84),(-20,-63),(18,-63),(-26,-80),(26,-79),(-5,-50),(6,-52)):w.lamp(x,z)
    for x,z in((-15,-14),(16,-15),(-27,-14),(27,-16),(-40,-20),(40,-22),(-40,10),(41,8),(-15,-44),(16,-45),(-40,-42),(40,-42),(-14,26),(14,26),(-44,-60),(43,-58),(-46,-80),(46,-82),(-6,-97),(8,-98)):w.tree(x,z,h=R.choice([4,5]),**(dict(log='acacia_log',leaves='acacia_leaves') if alt else R.choice([{},dict(log='birch_log',leaves='birch_leaves'),dict(log='cherry_log',leaves='cherry_leaves')])))
    for _ in range(420):
        x,z=R.randint(-49,49),R.randint(-60,45)
        if math.hypot(x,z+2)>16 and abs(x)>2 and z not in(15,14,-22,-23,-42) and not any(abs(x-a)<5 and -2<z-b<9 for a,b in spots):w.block((x,0,z),R.choice(['short_grass']*5+['poppy','oxeye_daisy','cornflower','dandelion']))
    w.backdrop={'mountains':26,'trees':.4};return cast(w)
def bed():
    w=World('bed','day');w.fill((-12,-2,-12),(12,-1,14),'grass_block').fill((-4,-1,-4),(4,-1,3),'spruce_planks')
    w.fill((-4,0,3),(4,4,3),'white_terracotta').fill((-4,0,-4),(-4,4,3),'white_terracotta').fill((4,0,-4),(4,4,3),'white_terracotta')
    for x in(-4,0,4):w.fill((x,0,3),(x,4,3),'dark_oak_log')
    w.fill((-4,4,-1),(4,4,3),'spruce_planks');w.fill((-4,0,-4),(-4,4,-4),'dark_oak_log').fill((4,0,-4),(4,4,-4),'dark_oak_log')
    w.fill((-3,1,3),(-1,3,3),'glass').fill((1,1,3),(3,3,3),'glass')
    w.fill((-1,0,-1),(0,0,2),'dark_oak_planks').fill((-1,1,-1),(0,1,0),'red_carpet').fill((-1,1,1),(0,1,2),'white_carpet').fill((-1,1,3),(0,1,3),'spruce_planks')
    w.block((2,0,2),'barrel[facing=up,open=false]').block((2,1,2),'lantern').block((-3,0,2),'bookshelf').block((-3,1,2),'potted_poppy').block((3,0,0),'crafting_table')
    w.fill((-2,0,-3),(1,0,-3),'yellow_carpet');return cast(w)
def hills(w,x0,x1,z0,z1,hf,top='grass_block',step=2):
    for x in range(x0,x1+1,step):
        for z in range(z0,z1+1,step):
            h=hf(x,z)
            if h>0:w.fill((x,0,z),(x+step-1,h-1,z+step-1),top)
def vista(id='vista',preset='night'):
    """from the top of the tower (at the origin) towards +z: woods, a line of hills, the other town"""
    w=World(id,preset,60,220,seed=9);R=w.r;w.fill((-60,-2,-8),(60,-1,128),'grass_block')
    hf=lambda x,z:round(max(0,(9+3.5*math.sin(x*.09+1)+2*math.sin(x*.21))*math.exp(-((z-46-4*math.sin(x*.07))/9)**2)-.8))
    hills(w,-60,58,26,68,hf)
    for _ in range(34):
        x,z=R.randint(-50,50),R.randint(6,38);w.tree(x,z,y=max(0,hf(x,z)),log='spruce_log',leaves='spruce_leaves',h=5)
    P=[('red_sandstone','stripped_acacia_log','acacia'),('white_terracotta','acacia_log','acacia'),('orange_terracotta','stripped_acacia_log','mangrove'),('smooth_sandstone','stripped_jungle_log','warped')]
    k=0
    for z,xs in((74,(-25,-15,-5,5,15,25)),(86,(-31,-20,-10,10,20,31)),(98,(-26,-15,-5,5,15,26)),(110,(-20,-10,0,10,20))):
        for x in xs:a=P[k%4];k+=1;w.house(x,z,wall=a[0],log=a[1],roof=a[2]);w.lamp(x+5,z-2);w.block((x,1,z-3),'air');w.fill((x-2,1,z+1),(x-2,2,z+1),'glowstone').fill((x+2,1,z+1),(x+2,2,z+1),'glowstone')
    for x,z in((0,82),(-8,94),(9,94),(0,70)):w.fill((x,-1,z),(x+1,-1,z+1),'glowstone')
    w.backdrop={'mountains':24,'trees':.4};return cast(w)
def edge(id='edge',preset='day'):
    """the end of the road: a gate at z=0, hills behind it; a flat ridge at z=20..22, y=9"""
    w=World(id,preset,45,150,seed=11);R=w.r;w.fill((-46,-2,-22),(46,-1,60),'grass_block')
    hf=lambda x,z:round(9*max(0,min(1,(z-8-1.5*math.sin(x*.15))/11))) if z<20 else 9 if z<24 else max(0,round(9-(z-23)*.6))
    hills(w,-46,45,8,44,hf)
    for z in range(-22,20):
        y=max(0,hf(0,z-z%2))-1
        for x in(-1,0,1):w.block((x,y,z),'dirt_path')
    for x in range(-46,47):w.block((x,8,21),'dirt_path')
    for x in range(-30,31):
        if abs(x)>2:w.block((x,0,0),'cobblestone')
    for x in(-3,3):w.fill((x,0,0),(x,4,0),'stripped_spruce_log').block((x,5,0),'lantern')
    w.fill((-3,4,0),(3,4,0),'stripped_spruce_log')
    for x,z in((-12,4),(11,3),(-19,-6),(18,-9),(-9,-12),(26,2),(-28,4)):w.tree(x,z)
    for _ in range(170):
        x,z=R.randint(-44,44),R.randint(-20,7)
        if abs(x)>2:w.block((x,0,z),R.choice(['short_grass','short_grass','short_grass','poppy','oxeye_daisy','cornflower']))
    w.backdrop={'mountains':26,'trees':.4};return cast(w)
def worlds():
    return [town('day','day'),town('night','night'),town('dusk','sunset'),bed(),vista(),edge(),town('bday','day',alt=True),town('bnight','night',alt=True),tower('tb',44),tower('ts',20),tower('tv',12,flag=False),tower('tc',40,FLOORS_B,seed=12),hat(),cloud(),cloud('wisp',.10)]
# ---------------------------------------------------------------- staging helpers
SFX={1:[],2:[],3:[]}
def fx(p,t,n,g=.4,pan=0):SFX[p.n].append([round(t,2),n,g,pan])
DUST=['#8d8d8d','#6f6a62','#b7b0a2','#a58a62','#c9c2b4']
def tw(s,*ks,set='tb',x=0,z=0,ease='linear',snd=True,dust=True,amp=.09):
    """keys: (t, floors) hold; ('grow', t, from, to, seconds) a shove with overshoot, dust, shake and sound"""
    K=[]
    for k in ks:
        if k[0]=='grow':
            _,t,a,b,d=k;over=.14 if b-a<4 else .25;K+=[(t,a),(t+d*.7,b+over*(1 if b>a else -1)),(t+d,b-.05*(1 if b>a else -1)),(t+d+.12,b)]
            if snd:
                g=.42
                fx(s.part,t,'random/explode1',g*.8);fx(s.part,t+.02,'block/piston/out' if 0 else 'tile/piston/out',.5);fx(s.part,t+d*.7,'dig/stone1',.6);fx(s.part,t+d,'random/anvil_land',.16)
            s.shake(t,amp,max(8,round(d*30+8)))
            if dust:
                L=s.d.setdefault('bursts',[])
                for q in range(max(1,round(d/.25))):
                    for px,pz in((-3.5,-4.2),(-1.5,-4.4),(1.5,-4.4),(3.5,-4.2),(-4.3,0),(4.3,0)):L.append({'f':s.f(t+q*.25),'at':[x+px,.2,z+pz],'colors':DUST,'n':16,'speed':1.5,'size':.34})
                s.d.setdefault('dusts',[]).append({'min':[x-5,.05,z-5.6],'max':[x+5,7.5,z-4.1],'f0':s.f(t),'f1':s.f(t+d+.5),'rate':7,'size':.13,'color':'#b9ae9b','seed':len(L)})
        else:K.append(k)
    s.mover(set,[(t,(x,f*H,z)) for t,f in K],ease=ease);return s
HATY=1.9
def boss(s,*ks,id='mayor',hat=True,**kw):
    s.mob(id,*ks,**kw)
    if hat:s.mover('hat',[(k[0],(k[1][0],k[1][1]+HATY,k[1][2]),0) for k in ks],ease=kw.get('ease','linear'));s.n['movers'][-1]['scale']=[[0,.061]]
    return s

def climb(s,id,k0,k1,x=.5,z=-3.45,phase=None,face=0,every=4,**e):
    """hand over hand up the ladder from (t,feet y) to (t,feet y)"""
    (t0,y0),(t1,y1)=k0,k1;s.mob(id,(t0,(x,y0,z),face,e),(t1,(x,y1,z),face,e))
    f0=s.f(t0)-2*every if phase is None else phase;s.d['acts'].setdefault(id,[]).append({'f':f0,'kind':'climb','len':s.f(t1)-f0+20,'every':every,'height':(y1-y0)*(s.f(t1)-f0+20)/max(1,s.f(t1)-s.f(t0)),'target':[x,y1,-3.08]});return s
