"""Places of The Zombie Who Knocks: the lonely house, the dark wood with its bridge, the stone house (whole and ruined)."""
import sys;sys.path.insert(0,'/home/user/clawd-dynamic/projects/block-stories/kit')
from kit import *
import kit
CAST=['ruby','tot','zed','dad','biter','pim','g1','g2','g3','g4','g5','g6','v1','v2','v3','hen']
HOLD=[('zed','poppy',1.5),('ruby','poppy',1.35),('g1','poppy',1.35),('dad','poppy',1.35),('tot','poppy',1.5),('ruby','golden_apple',1.25),('zed','golden_apple',1.25),('g1','iron_sword',1),('g2','iron_sword',1),('g4','iron_sword',1),('ruby','lantern',1)]
class W2(World):
    """World whose actors can hold things (props with heldBy); ids are <who>-<item>"""
    def stage(s,slug):
        real=kit.json.dumps
        def dumps(o,*a,**k):
            if isinstance(o,dict) and o.get('kind')=='VoxelSet':o={**o,'props':o['props']+[{'id':f'{w}-{i}'.replace('_','-'),'item':i,'at':None,'heldBy':w,'facing':0,'scale':sc} for w,i,sc in HOLD]}
            return real(o,*a,**k)
        kit.json.dumps=dumps
        try:super().stage(slug)
        finally:kit.json.dumps=real
def held(who,item):return f'{who}-{item}'.replace('_','-')
def cast(w):
    P=lambda i,s:w.mob(i,'player',s)
    P('ruby','ruby');P('tot','ruby');P('zed','knock_zed');P('dad','knock_dad');w.mob('biter','zombie');P('pim','pim');P('g1','knock_captain')
    for i in range(2,7):P(f'g{i}','knock_guard')
    w.villager('v1','plains','farmer').villager('v2','taiga','butcher').villager('v3','plains','librarian').mob('hen','chicken','chicken_temperate');w.items=['poppy','golden_apple'];return w
def disc(w,x,y,z,r,b):
    if r==0:w.block((x,y,z),b);return
    for d in range(-r,r+1):k=r if abs(d)<r else r-1;w.fill((x-k,y,z+d),(x+k,y,z+d),b)
def spruce(w,x,z,h=9,y=0,snow=False):
    w.fill((x,y,z),(x,y+h,z),'spruce_log');R=[1,2,1,2,3,2,3,2]
    if h>11:R=[1,2,1,2,1,3,2,3,2,3]
    L=[0,1]+R
    for i,r in enumerate(L):
        yy=y+h+1-i
        if yy<y+2:break
        disc(w,x,yy,z,r,'spruce_leaves')
        if snow and (i<2 or r>L[i-1]):disc(w,x,yy+1,z,r,'snow[layers=1]') if i==0 else [w.block((x+a,yy+1,z+b),'snow[layers=1]') for a in range(-r,r+1) for b in range(-r,r+1) if max(abs(a),abs(b))==r and abs(a)+abs(b)<2*r]
    w.fill((x,y,z),(x,y+h-1,z),'spruce_log')
def wood(w,cells,seed,keep,snow=False,h=(8,13)):
    """spruces on a loose grid where keep(x,z) says no path or house is in the way"""
    R=random.Random(seed)
    for x,z in cells:
        a,b=x+R.randint(-1,1),z+R.randint(-1,1)
        if keep(a,b) and not(abs(a-14)<5 and abs(b+22)<5):spruce(w,a,b,R.randint(*h),snow=snow)
def plants(w,n,box,keep,seed,kinds):
    R=random.Random(seed)
    for _ in range(n):
        x,z=R.randint(box[0],box[2]),R.randint(box[1],box[3])
        if keep(x,z):w.block((x,0,z),R.choice(kinds))
def home(id,preset,snow=False):
    """the lonely house: door cell (0,0,4) facing -z, a lantern over it, the path running to the woods at -z"""
    w=W2(id,preset,30,90);T='snow_block' if snow else 'grass_block'
    w.fill((-32,-3,-34),(32,-2,26),'dirt').fill((-32,-1,-34),(32,-1,26),T)
    if not snow:
        for x in(-1,0,1):w.fill((x if x else 0,-1,-8 if x else -34),(x if x else 0,-1,2),'dirt_path')
        for z in range(-34,-8):w.block(((z//6)%2,-1,z),'dirt_path')
    w.house(0,4,wall='white_terracotta',log='dark_oak_log',roof='dark_oak',wood='spruce')
    w.block((-1,2,3),'air').block((0,3,3),'lantern[hanging=true]')                  # one warm lamp over the door
    w.fill((-1,-1,2),(1,-1,3),'spruce_planks')
    w.fill((-1,1,4),(-1,2,4),'white_terracotta').fill((-2,1,4),(-2,2,4),'glass')
    # indoors
    w.fill((-1,0,6),(1,0,8),'red_carpet').block((-2,0,9),'bookshelf').block((-2,1,9),'bookshelf').block((-2,2,9),'potted_poppy').block((2,0,9),'white_bed[facing=south,part=head]').block((2,0,8),'white_bed[facing=south,part=foot]').block((-2,0,7),'crafting_table')
    w.block((2,0,3),'flower_pot').block((3,0,2),'barrel[facing=up,open=false]')
    ok=lambda x,z:not(-7<x<8 and -9<z<14) and not(-3<x<4 and z<=-8)
    C=[(x,z) for x in range(-30,31,5) for z in(-32,-27,-22,-17,-12)]+[(x,z) for x in range(-30,31,6) for z in(16,21)]+[(x,z) for x in(-29,-24,-19,-13,13,19,24,29) for z in(-6,0,6,11)]
    if preset=='day':
        ok2=lambda x,z:ok(x,z) and not(x<-7 and -8<z<18);wood(w,C,3,ok2,snow)
        w.house(-14,6,wall='birch_planks',roof='brick').house(-24,8,wall='oak_planks',roof='spruce').lamp(-9,2)
        w.fill((-24,-1,1),(0,-1,1),'dirt_path')
    else:wood(w,C,3,ok,snow)
    if snow:plants(w,60,(-12,-12,12,2),lambda x,z:abs(x)>2,5,['snow[layers=1]','snow[layers=2]'])
    else:plants(w,150,(-14,-30,14,3),lambda x,z:abs(x)>1 and not(z>1 and abs(x)<4) ,5,['short_grass','short_grass','fern','fern','short_grass','oxeye_daisy'])
    w.backdrop={'mountains':20,'trees':.7};return cast(w)
def woods(id):
    """a path along +x: the last lamp at x=0, then a ravine x 13..25 under a plank bridge"""
    w=W2(id,'night',26,80);G=[(-26,12),(26,48)]
    for a,b in G:w.fill((a,-3,-10),(b,-2,24),'dirt').fill((a,-1,-10),(b,-1,24),'grass_block').fill((a,-1,-1),(b,-1,0),'dirt_path')
    w.fill((12,-14,-10),(12,-2,24),'stone').fill((26,-14,-10),(26,-2,24),'stone').fill((11,-14,-10),(27,-14,24),'stone')
    w.fill((13,-1,-1),(25,-1,0),'spruce_planks')
    for x in range(13,26,2):
        for z in(-2,1):w.block((x,-1,z),'spruce_planks').block((x,0,z),'spruce_fence')
    for x in range(13,26):
        for z in(-2,1):
            if x not in(17,18,22):w.block((x,1,z),'spruce_slab[type=bottom]')
    for z in(-2,1):
        for x in(12,26):w.fill((x,0,z),(x,1,z),'spruce_log')
    w.fill((0,0,2),(0,3,2),'dark_oak_fence').block((0,3,1),'dark_oak_fence').block((0,2,1),'lantern[hanging=true]')
    ok=lambda x,z:not(-3<z<4) and not(8<x<30) and not(-5<x<6 and z<9)
    wood(w,[(x,z) for x in range(-24,48,5) for z in(6,10,15,20)],8,ok,h=(9,14))
    for x in(-22,-16,34,40):spruce(w,x,-6,11)
    plants(w,140,(-26,-8,48,10),lambda x,z:not(-2<z<1) and not 11<x<27,4,['fern','short_grass','short_grass'])
    w.backdrop={'mountains':24,'trees':.8};return cast(w)
def stone(id,preset,whole=False,snow=False):
    """the stone house, door gap x -1..1 at z=0 facing -z, inside x -3..3, z 1..7. whole=True: as it was, with a roof"""
    w=W2(id,preset,28,85);T='snow_block' if snow else 'grass_block';R=random.Random(11)
    w.fill((-28,-3,-30),(28,-2,26),'dirt').fill((-28,-1,-30),(28,-1,26),T)
    w.fill((-3,-1,1),(3,-1,7),'spruce_planks')
    top=lambda x,z:4 if whole else {(-4,0):3,(-3,0):2,(-2,0):3,(2,0):3,(3,0):1,(4,0):2}.get((x,z),[4,3,4,2,3,3,4,3,2,4,3][(x*3+z*5)%11] if z<8 else [3,4,4,3,2,3,4,4,3][x+4])
    MIX=['cobblestone','cobblestone','stone_bricks','mossy_cobblestone','mossy_stone_bricks','cracked_stone_bricks'] if not whole else ['cobblestone','cobblestone','stone_bricks','stone_bricks']
    for x in range(-4,5):
        for z in range(0,9):
            if not(x in(-4,4) or z in(0,8)):continue
            if z==0 and abs(x)<2 and not whole:continue
            for y in range(0,top(x,z)+1):
                if whole and z==0 and x==0 and y<2:continue
                if (x in(-4,4) and z in(3,4) or x in(-3,3) and z==0 and whole) and y in(1,2):
                    if whole:w.block((x,y,z),'glass')
                    continue
                w.block((x,y,z),R.choice(MIX))
    if whole:
        w.door(0,0,0,wood='spruce')
        for k in range(6):
            z0,z1=-1+k,9-k
            if z0>z1:break
            for z,f in((z0,'south'),(z1,'north')):w.fill((-5,5+k,z),(5,5+k,z),f'spruce_stairs[facing={f},half=bottom,shape=straight]' if z0!=z1 else 'spruce_planks')
            if z1-z0>2:
                for x in(-4,4):w.fill((x,5+k,z0+1),(x,5+k,z1-1),'cobblestone')
        w.block((0,3,-1),'lantern[hanging=true]').block((0,4,-1),'spruce_planks')
        w.block((-2,3,2),'glowstone').block((2,3,6),'glowstone')
    else:
        for c in((3,4,2),(3,4,3),(2,4,3)):w.block(c,'spruce_log[axis=x]')
        for c in((-3,0,7),(-3,0,6),(3,0,1)):w.block(c,'mossy_cobblestone')
        for c in((-3,1,7),(-1,0,7),(1,0,6)):w.block(c,'fern')
        for c in((-5,0,2),(5,0,1),(5,0,6),(-5,0,-1)):w.block(c,'mossy_cobblestone')
        for c in((-1,-1,2),(0,-1,5),(-2,-1,5),(2,-1,3),(1,-1,7)):w.block(c,'moss_block')
        for c in((-2,0,-2),(3,0,-2),(4,0,-3),(-4,0,-2),(2,0,-1),(-3,0,-3),(-5,0,-4)):w.block(c,'poppy')
    w.block((-3,0,4),'oak_stairs[facing=west,half=bottom,shape=straight]').block((-1,0,4),'oak_stairs[facing=east,half=bottom,shape=straight]').block((-2,0,4),'spruce_fence').block((-2,1,4),'spruce_pressure_plate[powered=false]')
    ok=lambda x,z:not(-8<x<9 and -13<z<13) and not(abs(x)<3 and z<0)
    C=[(x,z) for x in range(-26,27,5) for z in range(-28,25,5)];wood(w,C,6,ok,snow,h=(9,14))
    if not snow:plants(w,120,(-13,-20,13,-1),lambda x,z:abs(x)>1,4,['fern','short_grass','short_grass','short_grass','poppy'])
    w.backdrop={'mountains':22,'trees':.8};return cast(w)
def crib():
    """Ruby's tiny bed: half size blocks, drawn small as a mover"""
    w=W2('crib','day');w.fill((0,0,0),(1,0,2),'oak_planks').fill((0,1,0),(1,1,0),'white_wool').fill((0,1,1),(1,1,2),'red_wool')
    for x in(-1,2):
        for z in(-1,3):w.fill((x,0,z),(x,2 if z==3 else 3,z),'oak_log')
    w.fill((-1,1,0),(-1,1,2),'oak_planks').fill((2,1,0),(2,1,2),'oak_planks').fill((0,1,-1),(1,2,-1),'oak_planks').fill((0,1,3),(1,1,3),'oak_planks');return w
