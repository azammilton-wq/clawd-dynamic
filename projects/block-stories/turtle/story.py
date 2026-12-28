"""The Town on Her Back: three reels. Run from the engine folder."""
import sys;sys.path.insert(0,'/home/user/clawd-dynamic/projects/block-stories/kit')
from kit import *
import numpy as np
SLUG='turtle'
SEA=-3.0            # water level when the turtle's own origin sits at y=0
NECK=(0,-9,-32)     # neck joint in turtle coordinates
CRAN=(0,1,-15)      # head joint in neck coordinates
# ================================================================== voxels
def h3(*k):
    n=0
    for i,v in enumerate(k):n=(n*374761393+int(v)*(668265263+i*2246822519))&0xffffffff
    n=((n^(n>>13))*1274126177)&0xffffffff;return ((n^(n>>16))&0xffff)/65535
def emit(w,G):
    """dict of cells -> runs along x; cells closed in on all six sides are left out"""
    N=((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1));rows={}
    for (x,y,z),b in G.items():
        if all((x+i,y+j,z+k) in G for i,j,k in N):continue
        rows.setdefault((y,z),{})[x]=b
    for (y,z),r in rows.items():
        xs=sorted(r);a=xs[0];p=a
        for x in xs[1:]+[None]:
            if x is None or x!=p+1 or r[x]!=r[a]:w.fill((a,y,z),(p,y,z),r[a]);a=x
            p=x
SKIN=('moss_block','lime_terracotta','moss_block','green_terracotta');SEAM='end_stone'
class Cells:
    """turtle skin: olive plates with pale seams"""
    def __init__(s,step,seed,w=.5):s.w=w;s.t=step;s.sd=seed;s.c={}
    def pt(s,i,j,k):
        q=(i,j,k)
        if q not in s.c:s.c[q]=tuple((v+.15+.7*h3(i,j,k,s.sd,a))*s.t for a,v in enumerate(q))
        return s.c[q]
    def __call__(s,x,y,z):
        i,j,k=int(x//s.t),int(y//s.t),int(z//s.t);d=[]
        for a in(-1,0,1):
            for b in(-1,0,1):
                for c in(-1,0,1):
                    p=s.pt(i+a,j+b,k+c);d.append(((x-p[0])**2+(y-p[1])**2+(z-p[2])**2,(i+a,j+b,k+c)))
        d.sort(key=lambda q:q[0]);e=d[1][0]**.5-d[0][0]**.5
        return SEAM if e<s.w else SKIN[int(h3(*d[0][1],s.sd,9)*4)%4]
# ================================================================== the turtle's parts
def neck():
    w=World('neck','day');c=Cells(8,3);G={}
    for z in range(-20,4):
        r=7.2 if z<2 else 7.6
        for x in range(-9,10):
            for y in range(-8,9):
                if (x/r)**2+((y)/(r*.86))**2<1:G[x,y,z]=c(x,y,z)
    emit(w,G);return w
EYE=[(6.6,2.6,-12),30,4.4]     # centre (mirrored for the other side), outward angle, radius
def head():
    w=World('head','day');c=Cells(7.5,8,.42);G={}
    def inside(x,y,z):
        a=(x/9.4)**2+((y+.6)/(8.4 if y>-.6 else 7.2))**2+((z+8)/9.6)**2<1
        b=(x/7.6)**2+((y+3.2)/(4.6 if y>-3.2 else 4.6))**2+((z+15.5)/8.2)**2<1
        return a or b
    for x in range(-11,12):
        for y in range(-10,10):
            for z in range(-25,3):
                if not inside(x,y,z):continue
                b=c(x,y,z)
                edge=not inside(x,y,z-1) or not inside(x-1,y,z) or not inside(x+1,y,z)
                m=-5-.0+ (max(0,abs(x)-3)*.75)          # smile
                if z<-7 and edge and abs(y-m)<.51:b='brown_terracotta'
                elif z<-7 and y<m:b='end_stone_bricks' if h3(x,y,z,5)<.12 else 'smooth_sandstone'
                if z<-21 and y in(-2,) and abs(x) in(2,):b='black_concrete'
                G[x,y,z]=b
    # sockets: a dark ring the eyeballs sit in
    for sg in(1,-1):
        ex,ey,ez=EYE[0][0]*sg,EYE[0][1],EYE[0][2]
        for (x,y,z) in list(G):
            d=((x-ex)**2+(y-ey)**2+(z-ez)**2)**.5
            if d<EYE[2]+.6:del G[x,y,z]
            elif d<EYE[2]+1.7 and G[x,y,z]!='brown_terracotta':G[x,y,z]='green_terracotta'
    emit(w,G)
    # moss and weed of a thousand years
    r=random.Random(4);top={}
    for (x,y,z) in G:
        if G.get((x,y+1,z)) is None:top[x,z]=max(y,top.get((x,z),-99))
    for (x,z),y in top.items():
        if y<2 or z<-14 or abs(x+1)<6 and z<-2:continue
        q=r.random()
        if q<.22:w.block((x,y+1,z),'moss_carpet')
        elif q<.32:w.block((x,y+1,z),r.choice(['fern','short_grass','short_grass','azure_bluet']))
    w.top=top;return w
def eye():
    w=World('eye','day');R=EYE[2];G={};n=int(R)+1
    for x in range(-n,n+1):
        for y in range(-n,n+1):
            for z in range(-n,n+1):
                if x*x+y*y+z*z>=R*R:continue
                d=(x*x+y*y)**.5
                b='smooth_quartz' if z<0 else 'green_terracotta'
                if z<0:
                    if d<3.75:b='brown_terracotta'
                    if d<3.2:b='honeycomb_block'
                    if d<2.3:b='black_concrete'
                    if (x,y) in((-1,1),(-1,2),(-2,1)):b='snow_block'
                    if (x,y)==(1,-1):b='brown_terracotta'
                G[x,y,z]=b
    emit(w,G);return w
def lid(name,up):
    """a quarter shell around the eyeball; pitch turns it shut"""
    w=World(name,'day');R0,R1=EYE[2]+.05,EYE[2]+1.35;G={};n=7;c=Cells(4,5)
    for x in range(-n,n+1):
        for y in range(-n,n+1):
            for z in range(-n,n+1):
                r=(x*x+y*y+z*z)**.5
                if R0<=r<R1 and z<=0 and (y>=0 if up else y<0):G[x,y,z]=('green_terracotta' if up else 'brown_terracotta') if y in(0,-1) else ('lime_terracotta' if h3(x,y,z)<.75 else 'moss_block')
    emit(w,G);return w
def flipper(name,L,sweep,chord,sd):
    """root at the origin, reaching +x, swept toward +z (backwards)"""
    w=World(name,'day');c=Cells(6,sd,.55);G={}
    for x in range(-6,L+1):
        u=max(0,x)/L;mid=sweep*u**1.5*L;ch=chord*(1.05-.72*u**1.3)*(.62+.38*min(1,(x+6)/9));th=2.3*(1-.72*u)+.35
        if u>.93:ch*=.7
        for z in range(-20,int(mid+chord)+3):
            q=(z-mid)/(ch/2)
            if abs(q)>1:continue
            for y in range(-4,5):
                if abs(y)<th*(1-q*q*.75)**.5:G[x,y,z]=c(x,y,z) if abs(q)<.9 or u<.1 else SEAM
    emit(w,G);return w
def mirror(src,name):
    w=World(name,'day');w.pal=src.pal
    for o in src.ops:
        a=o.get('from',o.get('at'));b=o.get('to',o.get('at'))
        w.ops.append({'op':'fill','from':[-b[0],a[1],a[2]],'to':[-a[0],b[1],b[2]],'block':o['block']})
    return w
# ================================================================== the shell and the town
AX,AZ=31.0,37.0
def er(x,z):return ((x/AX)**2+((z-1)/AZ)**2)**.5
def gy(x,z):
    """height of the ground (feet y) on the island"""
    d=((x/1.05)**2+(z-27)**2)**.5
    if z>12 and er(x,z)<.9:
        if d<4.5:return 9
        if d<7.6:return 7
        if d<10.4:return 5
        if d<13:return 3
        if d<15.4:return 1
    return 0
def shell(w,trim=None):
    """the whole back: moss rim, shell plates, grass, hill. trim(x,z) False leaves a column out"""
    G={}
    for x in range(-41,42):
        for z in range(-46,50):
            e=er(x,z)
            if e>1.32 or trim and not trim(x,z):continue
            a=math.atan2((z-1)/AZ,x/AX)*26/(2*math.pi);fr=abs(a-round(a));plate=int(round(a))
            if e<1:
                g=gy(x,z)-1
                # shell plates drawn on the ground as a net of paths
                for y in range(-3,g+1):
                    b='dirt'
                    if y==g:b='grass_block'
                    elif y>=g-1:b='dirt'
                    if e>.93 and y<g+1:b='moss_block' if h3(x,z,1)<.7 else 'green_terracotta'
                    G[x,y,z]=b
            else:
                y1=round(-1.2-(e-1)*15-max(0,e-1.12)*22)
                seam=fr<.085;b='smooth_sandstone' if seam and e>1.04 else ('green_terracotta' if plate%2 else 'brown_terracotta')
                if not seam and h3(x,y1,z,2)<.24-(e-1)*.4:b='moss_block'
                if e>1.27 and not seam:b='terracotta' if h3(x,z,4)<.5 else 'brown_terracotta'
                for y in range(y1-3,y1+1):G[x,y,z]=b
    # the underside
    for x in range(-41,42):
        for z in range(-46,50):
            e=er(x,z)
            if e<1.24 and not(trim and not trim(x,z)):
                y=round(-13+7*max(0,(e-.55)/.69)**2)
                G.setdefault((x,y,z),'smooth_sandstone' if h3(x//3,z//3)<.8 else 'sandstone');G.setdefault((x,y-1,z),'smooth_sandstone')
    emit(w,G);return w
def hut(w,cx,z0,y=0,wall='orange_terracotta',top='sandstone'):
    """the other town's round-shouldered little houses, 5 wide"""
    w.walls((cx-2,y,z0),(cx+2,y+2,z0+4),wall);w.fill((cx-2,y+3,z0),(cx+2,y+3,z0+4),top);w.fill((cx-1,y+4,z0+1),(cx+1,y+4,z0+3),wall);w.block((cx,y+5,z0+2),top);w.door(cx,y,z0,wood='acacia');w.block((cx-1,y+1,z0),'glass');w.block((cx+1,y+1,z0),'glass');w.block((cx+1,y+3,z0-1),'wall_torch[facing=north]')
WELL=(0,-17)
def town(w,two=False,doors=True,well=True,plants=True,trim=None):
    r=random.Random(7);ok=lambda x,z:not trim or trim(x,z)
    H=[(-13,-12,'birch_planks','stripped_oak_log','spruce'),(13,-13,'white_terracotta','dark_oak_log','brick'),(-20,1,'white_terracotta','spruce_log','dark_oak'),(-8,3,'stripped_birch_log','oak_log','brick'),(8,2,'birch_planks','stripped_spruce_log','deepslate_tile'),(20,0,'stripped_oak_log','dark_oak_log','spruce')]
    for cx,z0,wl,lg,rf in H:
        if ok(cx,z0):w.house(cx,z0,0,wall=wl,log=lg,roof=rf)
    if not doors:
        for cx,z0,*_ in H:w.fill((cx,0,z0),(cx,1,z0),'air')
    # paths, also the seams of the shell plates
    used=lambda x,z:any(abs(x-cx)<=4 and z0-1<=z<=z0+7 for cx,z0,*_ in H)
    for z in range(-34,12):
        for x in(-1,0,1):
            if er(x,z)<.93 and ok(x,z):w.block((x,-1,z),'dirt_path')
    for x in range(-28,29):
        for z in(-16,-15,-2,-1):
            if er(x,z)<.9 and not used(x,z) and ok(x,z):w.block((x,-1,z),'dirt_path')
    # hill top: the bell tree
    if ok(0,27):
        w.fill((0,9,27),(0,16,27),'oak_log')
        for y,q in((13,4),(14,5),(15,5),(16,4),(17,3),(18,2)):
            for x in range(-q,q+1):
                for z in range(-q,q+1):
                    if x*x+z*z<=q*q+1 and (x,z)!=(0,0) or y>16 and x*x+z*z<=q*q:w.block((x,y,27+z),'oak_leaves')
        w.lamp(4,23,7);w.lamp(-4,23,7)
        for i,z in enumerate((12,14,16,18,20,22)):pass
    for x,z in((-22,-9),(23,-10),(-26,10),(26,11),(-15,17),(16,16),(-19,24),(19,25),(-9,34),(10,33)):
        if ok(x,z):w.tree(x,z,gy(x,z),log=r.choice(['oak_log','birch_log']),leaves=r.choice(['oak_leaves','birch_leaves','oak_leaves']))
    for x,z in((-5,-18),(5,-18),(-6,-3),(6,-3),(-16,-3),(16,-3),(-3,-28),(3,-28)):
        if ok(x,z):w.lamp(x,z)
    # the little harbour: a jetty over the front rim, stalls, crates
    if ok(12,-34):
        w.fill((9,-1,-40),(11,-1,-27),'spruce_planks')
        for z in(-39,-35,-31):
            for x in(8,12):w.fill((x,-3,z),(x,0,z),'spruce_log')
        w.block((12,0,-28),'barrel');w.block((12,0,-27),'barrel');w.block((12,1,-27),'barrel')
    if well and ok(*WELL):
        x,z=WELL
        for a in(-2,-1,0,1,2):
            for b in(-2,-1,0,1,2):
                if max(abs(a),abs(b))==2:w.block((x+a,0,z+b),'cobblestone')
                else:w.fill((x+a,-8,z+b),(x+a,-1,z+b),'air')
        for a in(-2,2):w.fill((x+a,1,z),(x+a,3,z),'stripped_spruce_log')
        w.fill((x-2,4,z),(x+2,4,z),'spruce_slab[type=bottom]')
    for a in range(-24,25,2):   # fields and fences
        pass
    for x0,z0 in((-27,-3),):pass
    if ok(24,-4):
        for x in range(21,27):
            for z in range(-7,-3):
                pass
    if plants:
        for _ in range(520):
            x,z=r.randint(-30,30),r.randint(-36,38)
            if er(x,z)>.97 or used(x,z) or not ok(x,z) or abs(x)<3 and z<12 or z in(-16,-15,-2,-1) or max(abs(x),abs(z-27))<2 or 8<=x<=12 and z<-26:continue
            if any(o['op']=='block' and o['at']==[x,gy(x,z),z] for o in w.ops[-0:0]):continue
            w.block((x,gy(x,z),z),r.choice(['short_grass']*5+['poppy','oxeye_daisy','dandelion','cornflower','azure_bluet']))
    if two:
        for cx,z0,wl,tp in((-24,-10,'orange_terracotta','sandstone'),(-21,-20,'yellow_terracotta','cut_sandstone'),(-13,-26,'terracotta','sandstone'),(24,-11,'yellow_terracotta','sandstone'),(20,-21,'orange_terracotta','cut_sandstone'),(12,-24,'red_terracotta','sandstone'),(-13,13,'yellow_terracotta','sandstone'),(13,13,'orange_terracotta','cut_sandstone'),(-24,14,'terracotta','sandstone'),(24,14,'red_terracotta','sandstone')):
            y=max(gy(cx+a,z0+b) for a in(-2,2) for b in(0,4));w.fill((cx-3,min(y-1,-1),z0-1),(cx+3,y-1,z0+5),'smooth_sandstone');w.fill((cx-3,y,z0-1),(cx+3,y+6,z0+5),'air');hut(w,cx,z0,y,wl,tp)
    return w
# ================================================================== posing the turtle
def Rm(p,y,r):
    p,y,r=map(math.radians,(p,y,r));cx,sx,cy,sy,cz,sz=math.cos(p),math.sin(p),math.cos(y),math.sin(y),math.cos(r),math.sin(r)
    return np.array([[1,0,0],[0,cx,-sx],[0,sx,cx]])@np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]])@np.array([[cz,-sz,0],[sz,cz,0],[0,0,1]])
def eul(R):
    y=math.asin(max(-1,min(1,R[0,2])));return math.degrees(math.atan2(-R[1,2],R[2,2])),math.degrees(y),math.degrees(math.atan2(-R[0,1],R[0,0]))
SLEEP=dict(neck=-13,nyaw=0,head=10,hyaw=0,lid=1,flF=-3,flR=-3,swF=-60,swR=-60,blF=-6,blR=-6,eye=0,eyeup=0)
AWAKE=dict(neck=52,nyaw=0,head=-46,hyaw=0,lid=.1,flF=-4,flR=-4,swF=-60,swR=-60,blF=-4,blR=-4,eye=0,eyeup=0)
# neck: up is +; head: pitch relative to the neck; fl*: flap (tip up +); sw*: sweep back; lid 0 open .. 1 shut; F = her left (+x), R = -x
def val(v,t):
    if callable(v):return v(t)
    if not isinstance(v,list):return v
    if t<=v[0][0]:return v[0][1]
    for (a,p),(b,q) in zip(v,v[1:]):
        if t<=b:u=(t-a)/max(1e-6,b-a);u=u*u*(3-2*u);return (np.array(p)+(np.array(q)-np.array(p))*u) if isinstance(p,tuple) else p+(q-p)*u
    return v[-1][1]
def frames_of(P,t):
    """world matrix (R, origin) of every part at time t"""
    g=lambda k:val(P[k],t);B=(Rm(g('pitch'),g('yaw'),g('roll')),np.array(g('at'),float))
    def ch(A,off,p=0,y=0,r=0):return A[0]@Rm(p,y,r),A[1]+A[0]@np.array(off,float)
    N=ch(B,NECK,g('neck'),g('nyaw'));H=ch(N,CRAN,g('head'),g('hyaw'))
    o={'T':B,'neck':N,'head':H}
    for s,sg in(('l',1),('r',-1)):
        c=(EYE[0][0]*sg,EYE[0][1],EYE[0][2]);E=ch(H,c,6,-EYE[1]*sg,0);o['eye'+s]=ch(E,(0,0,0),-g('eyeup'),-g('eye'));k=g('lid')
        o['lidu'+s]=ch(E,(0,0,0),-g('lid')*2+(-88)*(-1)*(1-k)*1.0 if 0 else (1-k)*88);o['lidd'+s]=ch(E,(0,0,0),-(1-k)*62)
    o['ffl']=ch(B,(27,-5,-19),0,g('swF')*-1,g('flF'));o['ffr']=ch(B,(-27,-5,-19),0,g('swR'),-g('flR'))
    o['bfl']=ch(B,(21,-8,27),0,-38,g('blF'));o['bfr']=ch(B,(-21,-8,27),0,38,-g('blR'))
    return o
SETS={'neck':'neck','head':'head','eyel':'eye','eyer':'eye','lidul':'lidu','lidur':'lidu','liddl':'lidd','liddr':'lidd','ffl':'ffl','ffr':'ffr','bfl':'bfl','bfr':'bfr'}
def pose(base,**kw):return {'at':(0,0,0),'yaw':0,'pitch':0,'roll':0,**base,**kw}
def turtle(s,P,town='isle',only=None,skip=()):
    """draw her for the whole shot. town=None when the shot's own world already is the town"""
    n=s.end;moving=any(callable(v) or isinstance(v,list) for v in P.values());fs=range(0,n+1) if moving else [0]
    F=[frames_of(P,s.t0+f/FPS) for f in fs]
    for part in F[0]:
        st=town if part=='T' else SETS[part]
        if not st or part in skip or only and part not in only:continue
        path=[];pi=[];ro=[]
        for f,fr in zip(fs,F):
            R,o=fr[part];p,y,r=eul(R)
            if pi:
                # keep the angles continuous (the other solution is p+180, 180-y, r+180)
                while p-pi[-1][1]>180:p-=360
                while p-pi[-1][1]<-180:p+=360
                while r-ro[-1][1]>180:r-=360
                while r-ro[-1][1]<-180:r+=360
            path.append({'f':f,'at':[round(float(v),4) for v in o],'facing':round(-y,3),'ease':'linear'});pi.append([f,round(p,3)]);ro.append([f,round(r,3)])
        same=lambda q:all(x[1:]==q[0][1:] for x in q)
        if all({**k,'f':0}==path[0] for k in path) and same(pi) and same(ro):path,pi,ro=path[:1],pi[:1],ro[:1]
        s.n['movers'].append({'set':st,'path':path,'pitch':pi,'roll':ro})
    return s
def on(P,t,part,v):
    """world point of a local point on a part"""
    R,o=frames_of(P,t)[part];return tuple(round(float(q),3) for q in o+R@np.array(v,float))
def swim(P,t0,rate=.5,amp=26):
    """slow strokes of all four flippers"""
    s=lambda ph,a,b=0:(lambda t:b+a*math.sin((t-t0)*2*math.pi*rate+ph))
    return {**P,'flF':s(0,amp*.62,-6),'flR':s(0,amp*.62,-6),'swF':s(1.6,amp*.8,6),'swR':s(1.6,amp*.8,6),'blF':s(2,9,-6),'blR':s(2.6,9,-6)}
# ================================================================== worlds
CAST=['pim','mayor','baker','fisher','smith','shep','lib','kid1','kid2','sh1','sh2','sh3','hen','hen2','cow','v1','v2','v3','v4']
ITEMS=['iron_shovel','bread','oak_door','chicken','bell']
def cast(w):
    w.mob('pim','player','pim').villager('mayor','snow','librarian').villager('baker','plains','butcher').villager('fisher','taiga','fisherman').villager('smith','desert','weaponsmith').villager('shep','savanna','shepherd').villager('lib','swamp','cartographer').villager('kid1','plains').villager('kid2','savanna')
    w.mob('sh1','sheep').mob('sh2','sheep').mob('sh3','sheep').mob('hen','chicken','chicken_temperate').mob('hen2','chicken','chicken_temperate').mob('cow','cow','cow_temperate')
    w.villager('v1','desert','mason').villager('v2','desert','farmer').villager('v3','savanna','cleric').villager('v4','desert','armorer')
    w.items=ITEMS;return w
def open_sea(id,preset):
    w=World(id,preset,150,420);w.fill((-12,-60,-12),(12,-60,12),'stone');cast(w);w.backdrop={'off':True};return w
def deck(id,preset,**kw):
    w=World(id,preset,150,420);shell(w);town(w,**kw);cast(w);w.backdrop={'off':True};return w
def isle(id='isle',**kw):w=World(id,'day');shell(w);town(w,**kw);return w
ffl=flipper('ffl',44,.3,17,2);bfl=flipper('bfl',25,.3,14,6)
PARTS=[neck(),head(),eye(),lid('lidu',True),lid('lidd',False),ffl,mirror(ffl,'ffr'),bfl,mirror(bfl,'bfr'),isle()]
W=PARTS+[open_sea('sea','day'),deck('deck','day')]

# ---- the well, cut open: camera looks from -z into a 3x3 shaft, floor ten blocks down
def cut(id,depth):
    w=World(id,'day',150,420);r=random.Random(3)
    LAY=[(-1,-1,('grass_block',)),(-4,-2,('dirt','dirt','coarse_dirt')),(-7,-5,('stone','andesite','stone','cobblestone')),(-10,-8,('brown_terracotta','brown_terracotta','packed_mud','green_terracotta')),(-19,-11,None)];c=Cells(6,2,.5)
    for a,b,k in LAY:
        for y in range(a,b+1):
            for x in range(-9,10):
                for z in range(0,5):
                    if y>=-depth and -1<=x<=1 and z<3:continue
                    if -13<=y<=-11 and -1<=x<=1 and z<3:continue
                    if not(z<2 or abs(x)<3 or y>=-2 or y==-19):continue
                    w.block((x,y,z),k[int(h3(x,y,z,7)*len(k))] if k else c(x,y,z))
    w.fill((-24,-1,5),(24,-1,30),'grass_block');w.house(-6,9,wall='white_terracotta',log='dark_oak_log',roof='brick');w.house(6,10);w.tree(-13,8).tree(14,9).tree(0,20)
    for x in(-2,2):w.fill((x,0,0),(x,0,2),'cobblestone');w.fill((x,1,1),(x,3,1),'stripped_spruce_log')
    w.block((-1,0,3),'cobblestone').block((0,0,3),'cobblestone').block((1,0,3),'cobblestone');w.fill((-2,4,1),(2,4,1),'stripped_spruce_log');w.block((0,3,1),'lantern[hanging=true]')
    for y in range(-min(depth,10),0):w.block((1,y,2),'ladder[facing=north]')
    for x,z,b in((-5,1,'short_grass'),(-7,2,'poppy'),(5,1,'oxeye_daisy'),(7,2,'short_grass'),(4,3,'short_grass')):w.block((x,0,z),b)
    w.fill((3,0,1),(4,0,2),'coarse_dirt');w.block((3,1,2),'coarse_dirt');cast(w);w.backdrop={'off':True};return w
def patch():
    w=World('patch','day')
    for x in(-1,0,1):
        for z in(0,1,2):w.fill((x,-3,z),(x,-1,z),'moss_block' if (x+z)%2 else 'lime_terracotta')
    return w
def plug():
    w=World('plug','day');w.fill((-1,-6,-1),(1,-1,1),'coarse_dirt');w.block((-1,-1,1),'dirt');w.block((1,-1,0),'dirt');return w
def islet(id,sd,R=7,tree=True):
    w=World(id,'day');G={}
    for x in range(-R-3,R+4):
        for z in range(-R-3,R+4):
            d=math.hypot(x,z)+1.6*math.sin(x*.7+sd)+1.2*math.cos(z*.8);top=round((R-d*.95)/2)
            for y in range(-4,top):G[x,y,z]='grass_block' if y>=1 and y==top-1 else ('sand' if y<2 else 'dirt')
    emit(w,G)
    if tree:w.tree(0,0,max(y for (x,y,z) in G if x==0 and z==0)+1)
    return w
def stack(id,sd,H=13):
    w=World(id,'day');G={}
    for y in range(-5,H):
        R=4.6*(1-(max(0,y)/H)**1.6*.75)+.8*math.sin(y*1.1+sd)
        for x in range(-7,8):
            for z in range(-7,8):
                if math.hypot(x+.6*math.sin(y*.5),z)<R:G[x,y,z]='stone' if h3(x,y,z,sd)<.6 else 'andesite' if y>1 else 'mossy_cobblestone'
    for (x,y,z) in list(G):
        if (x,y+1,z) not in G and y>H-6:G[x,y,z]='moss_block'
    emit(w,G);return w
def strand(id,preset,bridge=False):
    """the burning island: beach edge at z=0, the sea on the +z side"""
    w=World(id,preset,150,420);G={};r=random.Random(12)
    def hh(x,z):   # feet height
        e=((x/33)**2+((z+30)/33)**2)**.5
        if z>-4 or e>1:return round(min(0,-(z+3)*.42 if z>-4 else 0,-(max(0,e-.97))*26))
        t=0 if z>-15 else 1
        d=math.hypot(x*.8,z+42);
        for a,b in((15,3),(12,5),(9.5,8),(7,11),(4.5,14)):
            if d<a:t=b
        return t
    for x in range(-44,45):
        for z in range(-66,24):
            y=hh(x,z)
            if y<-11:continue
            top='sand' if y<=0 else 'grass_block' if y<9 else 'stone'
            for k in range(max(-12,y-4),y):G[x,k,z]=top if k==y-1 else('sandstone' if y<=0 else 'dirt')
    emit(w,G);w.fires=[]
    for cx,z0,wl,tp in((-13,-26,'orange_terracotta','sandstone'),(-4,-24,'yellow_terracotta','cut_sandstone'),(6,-25,'terracotta','sandstone'),(14,-23,'red_terracotta','sandstone'),(-21,-24,'yellow_terracotta','sandstone')):
        w.fill((cx-3,0,z0-1),(cx+3,0,z0+5),'smooth_sandstone');w.fill((cx-3,1,z0-1),(cx+3,7,z0+5),'air')
        # doors look at the sea: build it turned round
        w.walls((cx-2,1,z0),(cx+2,3,z0+4),wl);w.fill((cx-2,4,z0),(cx+2,4,z0+4),tp);w.fill((cx-1,5,z0+1),(cx+1,5,z0+3),'oak_planks');w.block((cx,1,z0+4),'black_concrete');w.block((cx,2,z0+4),'black_concrete');w.block((cx-1,2,z0+4),'shroomlight');w.block((cx+1,2,z0+4),'shroomlight')
        w.fires+=[(cx-1,5,z0+1),(cx+1,5,z0+3),(cx,5,z0+2),(cx+2,4,z0+4),(cx-2,4,z0+3)]
    for x,z in((-9,-19),(10,-18),(20,-20),(-18,-18),(1,-31),(-10,-33),(11,-32),(-20,-31),(20,-30),(-4,-38),(5,-39)):
        y=max(hh(x,z),0);w.tree(x,z,y,log='acacia_log',leaves='acacia_leaves');w.fires+=[(x,y+6,z),(x-2,y+4,z+1),(x+2,y+4,z-1),(x+1,y+6,z+1)]
    if bridge:
        for x,y,z in BRIDGE:w.block((x,y,z),plank(x,z) if y==-1 else 'oak_log')
    cast(w);w.backdrop={'off':True};return w
def plank(x,z):return ('oak_planks','spruce_planks','birch_planks','oak_planks','red_terracotta','spruce_planks','bookshelf','acacia_planks')[int(h3(x//1,z//2,5)*8)]
BRIDGE=[(x,-1,z) for z in range(19,-5,-1) for x in(-2,-1,0,1,2)]+[(x,y,z) for z in(13,9,5,1) for x in(-2,2) for y in range(-5,-1)]
def foamw():
    """flecks of foam lying on the sea: they stay put while she swims past"""
    w=World('foam','day');r=random.Random(9)
    for _ in range(120):
        x,z=r.randint(-85,85),r.randint(-190,60);n=r.randint(3,9)
        if abs(x)<30 and r.random()<.3:continue
        for k in range(n):w.block((x+int(k*.6*r.choice((1,1,0))),0,z+k),'white_carpet')
    return w
def winter(w):
    M={'grass_block':'snow_block','moss_block':'snow_block','dirt_path':'snow_block','oak_leaves':'spruce_leaves','birch_leaves':'snow_block'}
    for k,b in list(w.pal.items()):
        n=b.split('[')[0]
        if n in M:w.pal[k]=M[n]
        elif n in('short_grass','poppy','oxeye_daisy','dandelion','cornflower','azure_bluet'):w.pal[k]='air'
        elif n.endswith('_stairs'):w.pal[k]='quartz_stairs'+b[len(n):]
        elif n in('sandstone','cut_sandstone') :w.pal[k]='snow_block'
    return w
def boat():
    w=World('boat','day');w.fill((-1,0,-3),(1,0,3),'spruce_planks');w.fill((0,0,-4),(0,0,-4),'spruce_planks')
    for x in(-2,2):w.fill((x,1,-3),(x,1,3),'oak_planks')
    for z in(-4,4):w.fill((-1,1,z),(1,1,z),'oak_planks')
    w.fill((0,1,0),(0,8,0),'oak_log')
    for y in range(3,8):w.fill((-(8-y)//2-1,y,1),((8-y)//2+1,y,1),'white_wool')
    return w
def anchor():
    w=World('anchor','day');w.fill((0,0,0),(0,6,0),'polished_deepslate');w.fill((-2,5,0),(2,5,0),'polished_deepslate');w.fill((-2,0,0),(2,0,0),'polished_deepslate');w.fill((-3,1,0),(-3,2,0),'polished_deepslate');w.fill((3,1,0),(3,2,0),'polished_deepslate');w.block((0,7,0),'gray_concrete');return w
def doorset():return World('doorw','day').door(0,0,0)
def tablew():
    w=World('tablew','day');w.fill((-3,3,-2),(3,3,2),'oak_planks')
    for x in(-3,3):
        for z in(-2,2):w.fill((x,0,z),(x,2,z),'spruce_log')
    return w
def fencew():
    w=World('fencew','day')
    for x in(-4,0,4):w.fill((x,0,0),(x,5,0),'spruce_log')
    w.fill((-5,2,0),(5,2,0),'oak_planks');w.fill((-5,4,0),(5,4,0),'oak_planks');return w
PARTS+=[isle('isle2',two=True),foamw(),boat(),anchor(),doorset(),tablew(),fencew(),patch(),plug(),islet('islet',2),islet('islet2',5,9),stack('stack',1),stack('stack2',4,19)]
W=PARTS+[open_sea('sea','day'),deck('deck','day'),deck('deck-n','night'),cut('cut7',7),cut('cut10',10),open_sea('sea-s','sunset'),deck('deck-x','day',doors=False),deck('deck2','day',two=True),winter(deck('deck2-w','day',two=True)),deck('deck2-n','night',two=True),strand('strand','day'),strand('strand-b','day',True),strand('strand-n','night')]
KID=dict(scale=.75)
def pim(s,*ks,**kw):return s.mob('pim',*[(k[0],k[1],k[2],{**KID,**(k[3] if len(k)>3 else {})}) for k in ks],**kw)
def stay(s,id,at,fc,**e):return s.mob(id,(s.t0,at,fc,e) if e else (s.t0,at,fc))
def far(s,**kw):return s.look(**{**dict(fogNear=150,fogFar=520,haze=.0004,shafts=.0006,sunDir=[-.7,.62,-.12]),**kw})
def near(s,**kw):return s.look(**{**dict(fogNear=70,fogFar=330,haze=.0008,shafts=.001),**kw})
def held(s,**k):return s.set(held={a:[{'f':0 if t is None else s.f(t),'item':('t-'+i.replace('_','-')) if i else None} for t,i in v] for a,v in k.items()})
def burst(s,t,at,colors,n=14,speed=3,**kw):s.d.setdefault('bursts',[]).append({'f':s.f(t),'at':list(at),'colors':colors,'n':n,'speed':speed,**kw});return s
def smoke(s,at,h=9,color='#e8eef2',op=.35,size=.8,**kw):
    s.d.setdefault('steams',[]).append({'kind':'steam','path':[list(at),[at[0]+.4,at[1]+h*.5,at[2]+.5],[at[0]+1.6,at[1]+h,at[2]+2]],'speed':.06,'rate':.5,'width':.3,'size':size,'color':color,'opacity':op,'keys':[[-90,1],[s.end+60,1]],**kw});return s
# ================================================================== part 1
A0=((0,96,-134),(0,-2,-43),58)      # the hook: the whole turtle from the air
def hookpose(p,end=False):
    T=p.T if end else 0
    f=lambda b,a,rate=.16:(lambda t:b+a*math.sin((t-T)*2*math.pi*rate))
    return pose(SLEEP,flF=f(-3,7),flR=f(-3,7),swF=f(-60,6),swR=f(-60,6),blF=f(-6,6),blR=f(-6,6))
def part1():
    p=Part(SLUG,1);w=p.w;SD=[-.35,.62,-.7]
    s=far(p.shot('1a',0,2.2,'sea').cam((0,*A0),(2.2,(6,72,-108),(0,-1,-34),56),ease='linear').water((0,SEA)));turtle(s,hookpose(p));s.look(sunDir=[-.6,.66,-.22])
    b=w('warm')-1.15
    s=near(p.shot('1b',2.2,b,'deck').cam((2.2,(13,17,-90),(4,-2.6,-55),46),(b,(11,14,-85),(4,-2.2,-54),45)).water((2.2,SEA)))
    turtle(s,pose(SLEEP),None);stay(s,'fisher',(10.5,0,-38.6),(4,0,-60));stay(s,'baker',(9.4,0,-37.4),(6,0,-60)).act('fisher','nod',2.6).act('baker','nod',3.3);stay(s,'hen',(10.6,0,-34),150)
    c=w('they',2)-.12
    s=near(p.shot('1c',b,c,'deck').cam((b,(-6.2,6.4,-25.6),(-6.6,0,-22.9),44),(c,(-6.4,6.1,-25.4),(-6.7,0,-22.9),44)).water((b,SEA)))
    stay(s,'shep',(-7.5,.14,-23.6),180,tilt=[-90,0]);stay(s,'lib',(-5.8,.14,-23.8),180,tilt=[-90,0]);stay(s,'hen',(-6.7,0,-21),160);stay(s,'hen2',(-8.4,0,-24.6),200)
    for x,z in((-7.4,-22.2),(-5.2,-22.4),(-8.6,-23.4)):smoke(s,(x,.05,z),2.6,size=.22,op=.45,width=.5)
    d=w('then')-.2
    s=p.shot('1d',c,d,'deck-n').cam((c,(.4,11.5,18.2),(1.9,9.2,23.2),44),(d,(.8,10.9,18.9),(2,9.2,23.2),42)).water((c,SEA)).set(rumble=[[0,0],[12,.05],[60,.05]]).light((1.2,11,20.6),4,8,'#ffd9a8').look(horizon='#13244c',glowI=.2,hemi=1.3)
    pim(s,(c,(2.9,9.13,23.2),90,dict(tilt=[90,0],look=[.6,10.4,18.6])));stay(s,'kid1',(2.7,9,24.5),(1.2,9,21),scale=.6);stay(s,'sh1',(-.6,9,25),(1,9,20))
    e=w('ten')-.15
    s=near(p.shot('1e',d,e,'deck').cam((d,(2.4,4.6,-22),(.2,.4,-16.8),50),(e,(1.8,4.9,-20.9),(.3,.1,-16.7),47)).water((d,SEA)))
    H=[d+.3,d+.85,d+1.4];lv=lambda t:.1-.36*sum(t>q+.08 for q in H)
    s.mover('plug',[(t,(0,lv(t),-17)) for t in np.arange(d,e+.03,1/30)],ease='linear');pim(s,*[(t,(.5,lv(t),-16.5),200) for t in np.arange(d,e+.03,1/30)]);held(s,pim=[(None,'iron_shovel')]);stay(s,'mayor',(-2.9,0,-15.2),(0,0,-17));stay(s,'hen',(3.4,0,-15.6),(0,0,-17))
    for t in H:s.act('pim','punch',t+.06,target=[.5,lv(t)-.2,-17.6],crouch=.4);burst(s,t+.08,(.5,lv(t)+.2,-17.4),['#79553a','#8a6545','#5d8a3a'],22,4)
    g=w("floor's")-.12
    s=near(p.shot('1f',e,g,'cut7').cam((e,(.5,2.4,-13),(.4,-1.5,2),50),(w('shovel'),(.5,-6.5,-9),(.4,-8,2),50),(g,(.5,-7.6,-7),(.4,-8.6,2),48)),sunDir=SD)
    cells=[];digs=[(e+.35,-8),(e+.85,-9),(e+1.3,-10)]
    pim(s,(e,(.5,-7,1.2),180),*[q for t,y in digs for q in((t,(.5,y+1,1.2),180),(t+.14,(.5,y,1.2),180))]);held(s,pim=[(None,'iron_shovel')])
    for t,y in digs:s.act('pim','punch',t-.05,target=[.5,y,0.2]);cells+=[[x,y,z,s.f(t)] for x in(-1,0,1) for z in(0,1,2)]
    s.act('pim','punch',w('shovel')+.1,target=[.5,-10.6,.2]).act('pim','punch',w('stops')+.05,target=[.5,-10.6,.2]).shake(w('stops')+.05,.12,10)
    s.set(waves=[{'cells':cells,'from':'base','to':'cut10','motes':3}]);s.mover('patch',[(e,(0,-10,0))]);s.light((.5,-7,-2),2.5,8)
    h=w('he')-.02;fl=lambda t:round(-10-.34*abs(math.sin(max(0,t-g)*math.pi*2)),3)
    s=near(p.shot('1g',g,h,'cut10').cam((g,(2.2,-8.6,-3.6),(.4,-9.5,1.1),46),(h,(1.9,-8.9,-3),(.4,-9.6,1.1),44)),sunDir=SD).light((.5,-8.6,-2.6),4,8)
    s.mover('patch',[(g+f/30,(0,fl(g+f/30),0)) for f in range(s.end+1)],ease='linear');pim(s,*[(g+f/30,(.5,fl(g+f/30),1.1),200) for f in range(0,s.end+1,2)]).act('pim','footTest',g+.15,len=26)
    i=w('and',3)-.05;k=w('knocks')
    s=near(p.shot('1h',h,i,'cut10').cam((h,(-1.6,-9.1,-2.7),(.5,-9.6,.9),42),(i,(-1.2,-9.2,-2.2),(.5,-9.65,.9),40)),sunDir=SD).light((.2,-8,-2.4),2.5,7)
    s.mover('patch',[(h,(0,-10,0))]);pim(s,(h,(.6,-10,1.3),165)).act('pim','punch',k+.05,target=[.45,-10,.55],n=3,every=7,crouch=1)
    j=w('so')-.15;hit=[w('knocks',2),w('back')]
    s=near(p.shot('1i',i,j,'cut10').cam((i,(.6,-8.6,-4.6),(.5,-9.4,1),46),(j,(.6,-8.9,-3.8),(.5,-9.3,1),44)),sunDir=SD).light((.5,-7.8,-2.4),2.5,7)
    M=[(i,0)]
    for t in hit:M+=[(t-.02,0),(t+.07,.7),(t+.27,0)]
    s.mover('patch',[(t,(0,-10+y,0)) for t,y in M]);pim(s,(i,(.5,-10,1.3),180),(hit[0],(.5,-10,1.3),180),(hit[0]+.24,(.5,-10,1.4),180,dict(arc=.7)),(hit[1],(.5,-10,1.4),180),(hit[1]+.3,(.4,-10,1.8),180,dict(arc=1.2))).act('pim','doubleTake',i+.25).act('pim','armsUp',hit[1]+.1,len=20)
    for t in hit:s.shake(t,.22,12);burst(s,t,(.5,-9.8,.6),['#6b8f3a','#8fae55','#8a6545'])
    l=w('and',4)-.1
    s=near(p.shot('1j',j,l,'deck').cam((j,(1.9,1.9,-22.6),(.3,1.1,-17),42),(l,(1.5,1.75,-21.8),(.3,1.2,-17),38)).water((j,SEA)))
    pim(s,(j,(.5,-2.2,-17.6),180),(j+.7,(.5,-.35,-17.6),180),(w('really'),(.5,-.35,-17.6),180),(l,(.5,.35,-17.7),180)).act('pim','lookUp',j+.1,len=6);stay(s,'mayor',(-3.4,0,-15.2),(-1,0,-20))
    m=w('and',5)-.05;le=w('lean')
    s=far(p.shot('1k',l,m,'sea').cam((l,(-1.4,3.2,-28.4),(1.2,2.4,0),60),(m,(-.6,3,-27.6),(1.3,2.6,0),58)).water((l,SEA)));R=[(l,0),(w('start')-.2,1),(le+.25,13),(m,11)]
    Q=pose(SLEEP,roll=R);turtle(s,Q)
    for id,x,z,fc in(('shep',-1.6,-20.8,200),('baker',2.6,-20.4,160),('hen',1,-23,120)):s.mob(id,*[(t,on(Q,t,'T',(x-1.6*max(0,t-le+.2),0,z)),fc,dict(tilt=[0,val(R,t)])) for t in np.arange(l,m+.05,.1)]).act(id,'panicJump',le,len=20)
    n=w("they're")-.1
    s=near(p.shot('1l',m,n,'deck').cam((m,(-25.4,3,-20.6),(-36,-1.2,-26),58),(n,(-25,2.8,-20.2),(-36,-1,-25.6),56)).water((m,SEA)))
    pim(s,(m,(-28.4,0,-22.6),(-60,0,-24))).act('pim','armsUp',w('sliding'),len=20)
    v=15
    for id,x,y,z in(('stack',-52,0,-52),('islet',-70,1,-38),('stack2',-80,0,-90),('islet2',-110,1,-105)):s.mover(id,[(m,(x,SEA+y,z)),(n,(x,SEA+y,z+v*(n-m)))],ease='linear')
    o=w('and',6)-.12
    s=far(p.shot('1m',n,o,'sea').cam((n,(62,5.5,-74),(33,8,-24),60),(o,(61,5,-79),(33,3.5,-34),58),ease='linear').water((n,SEA)));V=11
    turtle(s,pose(SLEEP,at=lambda t:(0,.4*math.sin((t-n)*5),4-V*(t-n)),roll=[(n,3),(o,-3)],flF=[(n-.3,38),(n+.15,44),(n+.8,-8),(o+.3,-20)],flR=[(n-.3,38),(n+.15,44),(n+.8,-8),(o+.3,-20)],swF=[(n,-30),(o,4)],swR=[(n,-30),(o,4)]))
    for k in range(26):burst(s,n+.66+.012*k,(36+1.3*k,SEA,-28-V*.7+h3(k,3)*12),['#ffffff','#dff2ff','#b8e2f5'],16,9,size=.5)
    s.mover('stack',[(n,(-42,SEA,-70))]);foam(s)
    s=far(p.shot('1n',o,p.T,'sea').cam((o,(2.6,3.4,-37),(0,1.2,-26),52),(o+.65,(3,5.5,-41),(0,1.4,-20),52),(p.T,*A0)).water((o,SEA)));turtle(s,hookpose(p,True));s.look(sunDir=[-.6,.66,-.22])
    pim(s,(o,(.5,0,-31),0),(p.T,(.5,0,-19.6),0),ease='linear').act('pim','armsUp',o+.2,len=60)
    stay(s,'shep',(-3,0,-11),180);stay(s,'baker',(3.5,0,-12),180);return p
# ================================================================== part 2
HW=[x for x in W if x.id=='head'][0]
def spot(x,z):
    """feet on the skin of her head, head coordinates"""
    return (x+.5,HW.top[x,z]+1,z+.5)
def ongoing(P,t,x,z):return on(P,t,'head',spot(x,z))
def walk_head(s,id,P,t0,t1,zs,x=0,fc=180,**e):
    """walk along her head from local z to z"""
    a,b=zs;n=max(2,int((t1-t0)*15));ks=[]
    for i in range(n+1):
        t=t0+(t1-t0)*i/n;z=a+(b-a)*i/n;q=[HW.top.get((x,int(math.floor(z+d))),0)+1 for d in(-1,-.5,0,.5,1)];ks.append((t,on(P,t,'head',(x+.5,sum(q)/5,z)),fc,e))
    return ks
SMOKE=[(-13,-22),(5,-24),(-3,-38),(14,-30)]
def ablaze(s,W0,big=1.0,cells=True,far_=False):
    f=[c for w0 in W for c in getattr(w0,'fires',[]) if w0.id==W0]
    if cells:s.fire(f,s.t0-3,s.t0-2.5,h=2.6,light=1.6)
    for i,(x,z) in enumerate(SMOKE):s.d.setdefault('steams',[]).append({'kind':'steam','path':[[x,7,z],[x+3,26,z-3],[x+12,60*big,z-8]],'speed':.16,'rate':1.1 if far_ else .7,'width':1.6,'size':4.6 if far_ else 3.4,'color':'#2b2624','opacity':.62,'seed':i,'keys':[[-400,1],[s.end+60,1]]})
    return s
def crowd(s,n=60,frm=(-13,-13),to=(13,-6),y=0,face=(0,4,40),beats=None,seed=3,**kw):
    s.d.setdefault('crowds',[]).append({'templates':['v1','v2','v3','v4','kid1','kid2'],'area':{'from':list(frm),'to':list(to)},'y':y,'n':n,'spacing':1.25,'jitter':.4,'face':list(face),'seed':seed,'beats':beats or [{'f':-10,'kind':'wave','len':400,'every':14}],'sizes':[.8,1.05],**kw});return s
def drip(s,P,a,b,k=1.0,seed=0):
    """water running off her head, as falling blocks of water"""
    E=[(-9,-1,-9),(9,-1,-9),(-7.5,-3,-16),(7.5,-3,-16),(-5,-4,-21),(5,-4,-21),(-2,-4,-23.5),(2,-4,-23.5),(-9.3,-2,-5),(9.3,-2,-5),(-8.5,-2,-12.5),(8.5,-2,-12.5)]
    for n,t in enumerate(np.arange(a,b,2/30)):
        q=(1-(t-a)/(b-a))**.6
        for i,(x,y,z) in enumerate(E):
            if h3(n,i,seed)<.75*q*k:o=on(P,float(t),'head',(x+h3(n,i,1)*2-1,y,z));burst(s,float(t),o,['#ffffff','#cfe9fb','#8cc8ee','#5fb0e4'],5,1.7,size=.5)
    return s
def foam(s,at=(0,0)):return s.mover('foam',[(s.t0,(at[0],SEA+.1,at[1]))])
B0=((-10,3.2,-103),(0,5.4,-50),50)     # part 2 starts and ends here
def rise(p,end=False):
    T=p.T
    n=[(T-1.75,52),(T,36)] if end else [(0,36),(1.7,53),(2.4,52)]
    return pose(AWAKE,neck=n,head=[(a,-b*.88) for a,b in n],lid=[(T-1.3,.12),(T-.1,.62)] if end else [(0,.62),(1.2,.45),(2.2,.4)],flF=-8,flR=-8,swF=-20,swR=-20)
def part2():
    p=Part(SLUG,2);w=p.w
    a=w("she's")-.1
    s=far(p.shot('2a',0,a,'sea').cam((0,*B0),(a,(-8.5,4.2,-98),(0,7.4,-50),50)).water((0,SEA)),sunDir=[-.5,.5,-.7]);P=rise(p);turtle(s,P)
    drip(s,P,-.4,a)
    for x,z in((-7,-58),(7,-60),(0,-66)):burst(s,.03,(x,SEA,z),['#ffffff','#cfe9fb','#9fd0ef'],30,7,size=.5)
    b=w('and')-.05;A=pose(AWAKE,lid=.4)
    s=near(p.shot('2b',a,b,'sea').cam((a,(-27,14,-78),(-1,7.5,-50),46),(b,(-21,17,-74),(-.5,8,-49),44)).water((a,SEA)),sunDir=[-.6,.6,-.5]);turtle(s,A);drip(s,A,a-.3,b,.5)
    c=w("she's",2)-.12
    Q=pose(AWAKE,lid=[(b,.95),(w('just'),.8),(w('woke')+.12,0)],eye=[(w('up'),0),(w('up')+.2,14)])
    e0=on(Q,b,'eyel',(3,2,-24));e1=on(Q,b,'eyel',(2,1,-19.5));ec=on(Q,b,'eyel',(0,.2,-3))
    s=near(p.shot('2c',b,c,'sea').cam((b,e0,ec,46),(c,e1,ec,46)).water((b,SEA)),sunDir=[.45,.55,-.75]);turtle(s,Q)
    d=w('and',2)-.1
    V=7;mv=lambda t0,v=V,z=0:(lambda t:(0,.35*math.sin((t-t0)*2.2),z-v*(t-t0)))
    s=far(p.shot('2d',c,d,'sea').cam((c,(50,3.4,-124),(9,9,-52),52),(d,(48,2.6,-130),(8,8.5,-64),52),ease='linear').water((c,SEA)),sunDir=[.55,.55,-.65])
    turtle(s,swim(pose(AWAKE,at=mv(c)),c+.2,.45,22));s.mover('boat',[(c,(27,SEA-.2,-84),40),(d,(27.4,SEA-.1,-84.6),46)],roll=[(c,-4),(d,5)],scale=[(c,.7),(d,.7)]);foam(s)
    e=w('the',3)-.12
    s=far(p.shot('2e',d,e,'sea').cam((d,(26,64,62),(0,0,-16),60),(e,(20,60,36),(0,0,-44),60),ease='linear').water((d,SEA)),sunDir=[-.6,.62,.35])
    turtle(s,swim(pose(AWAKE,at=mv(d,13)),d-.3,.5,30));foam(s)
    for k in range(40):
        t=d+(e-d)*k/40
        for sg in(-1,1):burst(s,t,(sg*(34+6*h3(k,1)),SEA,-24-13*(t-d)+h3(k,2)*20),['#ffffff','#dff2ff'],7,5,size=.7)
    # the mayor and his anchor
    g=w('the',5)-.1;dr=w('drop')
    s=near(p.shot('2f',e,g,'deck').cam((e,(-37.4,3,-17.6),(-29.6,1,-9.4),50),(dr,(-37.8,2.8,-17.8),(-30,.6,-9.4),50),(g,(-38.6,2.2,-18.4),(-31.8,-.6,-10.4),50)).water((e,SEA)),sunDir=[-.7,.5,-.5]);turtle(s,pose(AWAKE),None)
    s.mob('mayor',(e,(-28,0,-9.6),(-60,0,-14)),(e+.45,(-29.3,0,-9.6),(-60,0,-14)),(g,(-29.3,0,-9.6),(-60,0,-14)))
    z=dr+.1;s.mover('anchor',[(e,(-28.4,1.95,-9.6),90),(e+.45,(-29.7,1.95,-9.6),90),(dr-.05,(-29.8,2.35,-9.6),90),(dr+.42,(-32.8,-.9,-10.6),90),(dr+.65,(-33.4,-.2,-11.2),90),(dr+.95,(-34.4,-2,-12),90)],scale=[(e,.42),(g,.42)],roll=[(dr,0),(dr+.42,-60),(dr+.95,-100)]) 
    burst(s,dr+.42,(-32.8,-.6,-10.6),['#ffffff','#cfe9fb','#8a6545'],22,4.5);s.shake(dr+.42,.14,10);s.act('mayor','panicJump',dr+.4,len=16)
    stay(s,'smith',(-26.6,0,-12.6),(-34,0,-9.6))
    # the fisherman and the plank
    h=w('but')-.1;j=w('jump')
    s=near(p.shot('2g',g,h,'deck').cam((g,(15.5,1.6,-45.2),(10.4,1.1,-37.6),50),(h,(14.6,1.2,-44.6),(10.4,1.1,-38.6),47)).water((g,SEA)),sunDir=[.5,.55,-.7]);turtle(s,pose(AWAKE,neck=16,head=-12,eye=[(j-.3,0),(j,-20)],lid=.05),None)
    s.mob('fisher',(g,(10.5,0,-31.5),180),(j-.35,(10.5,0,-39.2),180),(j-.2,(10.5,0,-39.2),180),(j+.12,(10.5,0,-39.3),180,dict(arc=.7)),(j+.3,(10.5,0,-39.3),180),(h,(10.5,0,-37.4),180)).act('fisher','panicJump',j-.1,len=18);stay(s,'baker',(9.7,0,-34),180);stay(s,'hen',(11.2,0,-35.4),200)
    # Pim and her head
    i=w('and',3)-.12;A=pose(AWAKE,lid=.12)
    s=near(p.shot('2h',h,i,'sea').cam((h,(1.5,14.6,-71),(0,8.6,-50),50),(i,(1,13.9,-68.5),(0,8.8,-50),48)).water((h,SEA)),sunDir=[.5,.55,-.7]);turtle(s,A)
    pim(s,*[(k[0],k[1],180) for k in walk_head(s,'pim',A,h,i,(-3,-13),0)])
    k=w('she',2)-.12;PX,PZ=5,-19
    A=pose(AWAKE,lid=.08,eye=8);me=ongoing(A,i,PX,PZ);ey=on(A,i,'eyel',(0,0,-4))
    s=near(p.shot('2i',i,k,'sea').cam((i,on(A,i,'head',(9.5,4.6,-38)),on(A,i,'head',(5.4,2,-14)),46),(k,on(A,i,'head',(9,4.2,-35)),on(A,i,'head',(5.4,2,-14)),42)).water((i,SEA)),sunDir=[.6,.55,-.65]);turtle(s,A)
    pim(s,(i,me,ey)).act('pim','talk',i+.35,len=40).act('pim','shrug',w("she's",4),len=16)
    l=w('so')-.1;bl=w('blinks')
    A=pose(AWAKE,lid=[(bl-.05,.08),(w('takes'),1),(w('about')+.1,1),(w('minute')+.35,.1)],eye=8)
    s=near(p.shot('2j',k,l,'sea').cam((k,on(A,k,'head',(13.5,2.6,-29)),on(A,k,'head',(6,2.2,-14)),50),(l,on(A,k,'head',(13,2.6,-28)),on(A,k,'head',(6,2.2,-14)),48)).water((k,SEA)),sunDir=[.8,.5,-.45]);turtle(s,A)
    pim(s,(k,me,ey)).act('pim','lookUp',k+.2,len=10).act('pim','sitTap',w('takes'),len=30)
    # what she sees
    m=w('and',4)-.1;FZ=236
    A=pose(AWAKE,at=(0,0,FZ),lid=.1,eye=[(l,8),(w('looks'),-16)]);me=ongoing(A,l,PX,PZ)
    s=near(p.shot('2k',l,m,'strand').cam((l,on(A,l,'head',(-3,4.4,-29)),on(A,l,'head',(4,1.6,-15)),46),(w('where'),on(A,l,'head',(-2,4,-28)),on(A,l,'head',(4,1.4,-16)),44),(m,on(A,l,'head',(-1.4,3.8,-27)),on(A,l,'head',(4,1.5,-17)),42)).water((l,SEA)),sunDir=[-.4,.55,-.7]);turtle(s,A)
    pim(s,(l,me,(me[0]+3,0,me[2]+6)),(w('looks')-.1,me,(me[0]+3,0,me[2]+6)),(w('where'),me,(-3,0,0)),(m,me,(-3,0,0))).act('pim','doubleTake',w('looking'))
    n=w("it's")-.12;cp=on(A,l,'head',(-1,11.5,-21))
    s=far(p.shot('2l',m,n,'strand').cam((m,cp,(0,14,20),44),(w('smoke')-.05,cp,(0,14,0),38),(n,cp,(0,12,-20),17)).water((m,SEA)),sunDir=[-.5,.5,.5]);turtle(s,A,None);pim(s,(m,me,(-1,0,0)));ablaze(s,'strand',far_=True)
    q=w('with')-.08
    s=far(p.shot('2m',n,q,'strand').cam((n,(-20,8,52),(0,7,-20),52),(q,(-13,6.5,38),(0,8,-22),52)).water((n,SEA)),sunDir=[-.5,.4,.7]);ablaze(s,'strand');crowd(s,50)
    o=w('she',2)-.14 if 0 else w('heard')-.32
    s=near(p.shot('2n',q,o,'strand').cam((q,(5,1.5,4),(0,1.6,-9),50),(o,(3.6,1.4,1),(0,1.7,-10),46)).water((q,SEA)),sunDir=[.4,.5,.75]);ablaze(s,'strand');crowd(s,46,(-11,-14),(11,-5.5),face=(3,2,30),beats=[{'f':-10,'kind':'cheer','len':500}]);stay(s,'v1',(1.2,0,-3.6),(4,0,4),);stay(s,'kid1',(-.6,0,-3.2),(4,0,4),scale=.6);stay(s,'v3',(-2.2,0,-4.2),(4,0,4));[s.act(v,'panicJump',t,len=20) for v in('v1','kid1','v3') for t in(q,q+.75)]
    u=w('so',2)-.1;A=pose(AWAKE,neck=[(o,50),(u,58)],head=[(o,-46),(u,-50)],lid=[(o,.1),(w('heard')+.3,.28)],eye=-10)
    s=near(p.shot('2o',o,u,'sea').cam((o,on(A,o,'head',(17,1.5,-45)),on(A,o,'head',(1,.6,-13)),54),(u,on(A,o,'head',(15,1.8,-43)),on(A,o,'head',(1,1.6,-13)),51)).water((o,SEA)),sunDir=[.7,.28,-.65],sun='#ffb46a',sunI=5.2);turtle(s,A)
    P=rise(p,True)
    s=far(p.shot('2p',u,p.T,'sea').cam((u,(3.6,16.4,-62),(.6,11.4,-46),50),(u+.55,(1.5,16,-66),(.4,10.6,-44),50),(p.T,*B0)).water((u,SEA)),sunDir=[-.5,.5,-.7]);turtle(s,P)
    pim(s,*[(k[0],k[1],0) for k in walk_head(s,'pim',P,u,u+1.25,(-11,-1),0)]).act('pim','armsUp',u+.3,len=40)
    for x,z in((-7,-58),(7,-60),(0,-66)):burst(s,p.T-.2,(x,SEA,z),['#ffffff','#cfe9fb','#9fd0ef'],24,5,size=.5)
    return p
# ================================================================== part 3
def T3(z=84,**kw):return pose(AWAKE,**{**dict(neck=28,head=-28,lid=.12,at=(0,0,z)),**kw})
def carry(s,set_,ks,scale,dy,**kw):return s.mover(set_,[(t,(x,y+dy,z),f) for t,(x,y,z),f in ks],scale=[(s.t0,scale),(s.t1,scale)],ease='linear',**kw)
def lookout(p,end=False):return pose(AWAKE,at=(0,0,86),neck=50,head=-46,lid=.1)
def outlook():
    x,y,z=ongoing(lookout(None),0,-2,-13);return (x,y,z),((x+1.5,y+3.1,z+6.8),(x+.5,y-6.2,z-27),52)      # part 3 starts and ends over Pim's shoulder
def part3():
    ME,C3=outlook();px=(-2,-13)
    p=Part(SLUG,3);w=p.w;NL=dict(horizon='#1a2850',glowI=.25)
    A=lookout(p)
    a=w('one')-.12
    s=far(p.shot('3a',0,a,'strand-n').cam((0,*C3),(a,(C3[0][0]-.2,C3[0][1]-.2,C3[0][2]-1.2),C3[1],50)).water((0,SEA)),**NL,sunDir=[.3,.5,.8]);turtle(s,A,'isle2')
    pim(s,(0,ongoing(A,0,*px),180)).act('pim','point',w('hundred'),target=[0,3,0],len=30);ablaze(s,'strand-n');crowd(s,100,(-14,-14),(14,-4.4),face=(0,8,40));s.light((ME[0]+1.5,ME[1]+2.5,ME[2]+3.5),4,8,'#9db8ff')
    b=w('but')-.12
    s=far(p.shot('3b',a,b,'strand-n').cam((a,(-3.4,4.2,-17),(.2,5.4,24),54),(b,(-2.8,3.7,-15),(.2,6.4,24),52)).water((a,SEA)),**NL,sunDir=[-.4,.45,-.8],sunI=3)
    turtle(s,pose(AWAKE,at=[(a,(0,0,112)),(b,(0,0,98))],lid=.06),'isle');crowd(s,60,(-12,-12),(12,-4.2),face=(0,8,40),beats=[{'f':-10,'kind':'cheer','len':500}]);s.light((-2,5,-9),7,14,'#ff9a4a',flicker=.3)
    c=w('she')-.1;DAY=dict(sun='#ffdba8',sunI=4.8)
    Q=T3(at=[(b,(0,0,96)),(w('shallow')+.05,(0,.6,85)),(w('shallow')+.4,(0,0,84))],neck=[(b,42),(w('shallow'),30),(c,28)],head=[(b,-40),(w('shallow')+.05,-26),(w('shallow')+.5,-28)],flF=-14,flR=-14)
    s=near(p.shot('3c',b,c,'strand').cam((b,(21,2,3),(0,1.6,29),54),(c,(19.5,1.6,2.5),(0,1.2,27.5),52)).water((b,SEA)),sunDir=[.6,.45,-.6],**DAY);turtle(s,Q);t=w('shallow')
    for x in(-6,-3,0,3,6):burst(s,t+.02,(x,SEA+.2,14.5),['#e8d9a0','#dcca8a','#ffffff'],22,6,size=.35)
    s.shake(t,.35,16)
    d=w('so')-.12;pu=[(c,(0,0,84)),(c+.45,(0,.3,83)),(c+.8,(0,0,84)),(c+1.25,(0,.3,82.8)),(d,(0,0,84))]
    s=near(p.shot('3d',c,d,'strand').cam((c,(9,23,-20),(.5,-1,7.5),54),(d,(8,22,-19),(.5,-1,8),52)).water((c,SEA)),sunDir=[.6,.6,-.4],**DAY);turtle(s,T3(at=pu,flF=[(c,-20),(c+.4,8),(c+.8,-18),(c+1.2,8),(d,-14)],flR=[(c,-20),(c+.4,8),(c+.8,-18),(c+1.2,8),(d,-14)]))
    crowd(s,40,(-11,-11),(11,-4),face=(0,2,20));A=T3();pim(s,(c,ongoing(A,c,1,-19),180)).act('pim','shrug',w("can't"),len=24);ablaze(s,'strand')
    # doors, tables, fences
    e=w('tables')-.12;y0=w('rips')+.05;D0=(13.5,0,-12.5)
    s=near(p.shot('3e',d,e,'deck-x').cam((d,(9.8,2.4,-20.6),(13.3,1.4,-13),50),(y0+.2,(9.2,2.4,-21.2),(12.8,1.5,-13.6),50),(e,(5.6,2.4,-24.4),(9.6,1.7,-16.4),50)).water((d,SEA)))
    P1=[(d,(13.5,0,-14),0),(y0,(13.5,0,-14),0),(y0+.18,(13.5,0,-15.2),0),(y0+.45,(13.5,0,-15.2),0),(e+.05,(8.8,0,-17.6),0)]
    s.mob('smith',*[(t,q,0 if n<4 else (4,0,-20)) for n,(t,q,_) in enumerate(P1)]).act('smith','nod',y0-.3)
    s.mover('doorw',[(d,(13,0,-13),0),(y0,(13,0,-13),0),(y0+.18,(13,.3,-14.4),0),(y0+.5,(13,2.15,-15.6),0),(e+.05,(8.3,2.15,-18),0)],pitch=[(y0,0),(y0+.18,-20),(y0+.5,-90)],ease='linear');burst(s,y0+.03,(13.5,1.2,-13.4),['#b8945f','#8a6545','#d8b57c'],24,4.5);s.shake(y0,.08,8)
    s.mob('lib',(d,(6.4,0,-13.4),(4,0,-24)),(e,(6.2,0,-19.6),(4,0,-24)));s.mover('doorw',[(d,(5.9,2.15,-13.8),0),(e,(5.7,2.15,-20),0)],pitch=[(d,-90)],ease='linear');stay(s,'hen',(15.4,0,-16),(13,0,-14)).light((10,2.2,-19.5),3,8)
    f=w('fences')-.18
    s=near(p.shot('3f',e,f,'deck-x').cam((e,(-4.6,2.5,-24),(-7.9,1.2,-15.2),50),(f,(-5,2.3,-24.4),(-8.3,1.2,-17),50)).water((e,SEA)))
    for id,dx in(('baker',-1.2),('shep',1.2)):s.mob(id,(e,(-8+dx,0,-14.6),(-9.4+dx,0,-26)),(f,(-8.6+dx,0,-17.6),(-9.4+dx,0,-26)))
    carry(s,'tablew',[(e,(-8,0,-14.6),0),(f,(-8.6,0,-17.6),0)],.42,1.45);stay(s,'hen',(-9.8,0,-19.4),160)
    g=w('they')-.1;yk=w('fences')+.12
    s=near(p.shot('3g',f,g,'deck-x').cam((f,(4.4,2.2,-27),(7.4,1.1,-20.6),48),(g,(4.2,2.1,-27.4),(6.8,1.2,-21.6),46)).water((f,SEA)))
    pim(s,(f,(7.2,0,-21),(7.6,0,-20)),(yk,(7.2,0,-21),(7.6,0,-20)),(g,(6.4,0,-22.4),(5,0,-24)));s.mover('fencew',[(f,(8,-.15,-20.2),0),(yk,(8,-.1,-20.2),0),(yk+.22,(7.3,1.15,-20.8),0),(g,(6.5,1.15,-22.2),0)],scale=[(f,.36)],pitch=[(yk,0),(yk+.22,-14)],ease='linear');s.act('pim','armsUp',yk+.05,len=30)
    for x in(6.7,8,9.3):burst(s,yk+.02,(x,.2,-20.2),['#79553a','#5d8a3a','#8a6545'],10,3.4)
    s.mover('fencew',[(f,(11.6,0,-19.4),0)],scale=[(f,.36)])
    # the bridge
    h=w('everybody')-.12;cells=[c for c in BRIDGE];zz=sorted({c[2] for c in cells},reverse=True);t0,t1=g+.12,h-.25
    s=near(p.shot('3h',g,h,'strand').cam((g,(-9.5,7.5,-8),(0,-.4,10.5),52),(h,(-7,5,-9.5),(0,.2,9),50)).water((g,SEA)),sunDir=[-.6,.55,-.6],**DAY)
    turtle(s,T3());s.set(waves=[{'cells':[[x,y,z,s.f(t0+(t1-t0)*(19-z+.17*(x+2))/23.5)] for x,y,z in sorted(cells,key=lambda c:(-c[2],c[0],-c[1]))],'from':'air','to':'strand-b','dust':False}])
    A=T3();run_=lambda id,x,d0,z1:s.mob(id,(g+d0,(x,0,20),180),(h,(x,0,z1),180))
    pim(s,(g,(.5,0,19.5),180),(t0+.5,(.5,0,17.5),180),(h,(.5,0,1.5),180)).act('pim','point',h-.5,target=[0,1,-8],len=20);run_('smith',-1.2,.25,5);run_('baker',1.8,.4,6.5);crowd(s,36,(-11,-13),(11,-6.4),face=(0,1,10),beats=[{'f':-10,'kind':'cheer','len':500}])
    # everybody across
    i=w('with')-.1
    s=near(p.shot('3i',h,i,'strand-b').cam((h,(.4,5.2,20.5),(0,.2,1),54),(i,(.2,4.6,21.6),(0,.2,3),52)).water((h,SEA)),sunDir=[.35,.55,.75],**DAY);ablaze(s,'strand-b')
    for x,sd in((-1.3,1),(.1,5),(1.5,8)):crowd(s,14,seed=sd,beats=[],path={'pts':[[x*3,0,-9],[x+.4,0,-2],[x+.4,0,16],[x+.4,0,40]],'f0':-118+sd,'speed':5.4,'gap':1.5,'run':True})
    turtle(s,T3());crowd(s,40,(-13,-14),(13,-6),face=(0,1,10),beats=[{'f':-10,'kind':'cheer','len':500}],seed=9)
    j=w('the',3)-.12
    s=near(p.shot('3j',i,j,'strand-b').cam((i,(8.6,2.4,11),(0,.5,6),48),(j,(8.2,2.2,11.6),(0,.5,6.8),46)).water((i,SEA)),sunDir=[.75,.5,.3],**DAY);turtle(s,T3());ablaze(s,'strand-b')
    L=j-i
    for n,(id,x,z,v,e_) in enumerate((('kid1',1.5,4.6,4,dict(scale=.6)),('kid2',.4,3.2,4.1,dict(scale=.55)),('sh1',1.6,1.6,4.1,{}),('v2',.1,.6,4,{}),('sh2',1.3,-.6,4.2,{}),('sh3',.3,-1.8,4.1,{}),('v3',1.5,-3.4,4.2,{}),('cow',.2,-5.4,4,{}))):s.mob(id,*[(t,q,0,e_) if e_ else (t,q,0) for t,q in((i,(x,0,z)),(j,(x,0,z+v*L)))])
    k=w('somebody')-.35
    s=near(p.shot('3k',j,k,'strand-b').cam((j,(3.6,2.1,16.5),(.2,1.2,5),46),(k,(2.6,1.9,14.6),(.3,1.2,7),42)).water((j,SEA)),sunDir=[.5,.5,.7],**DAY);ablaze(s,'strand-b');turtle(s,T3())
    s.mob('baker',(j,(.5,0,2),0),(w('last')+.1,(.5,0,9),0),(w('because'),(.5,0,9.2),0),(w('because')+.12,(.5,0,9.2),180),(k,(.5,0,9),180)).act('baker','doubleTake',w('because')-.05).act('baker','panicJump',w('because')+.05,len=12)
    l=w('then')-.15;gr=w('a',3)-.02 if 0 else w('forgot')+.1
    s=near(p.shot('3l',k,l,'strand-b').cam((k,(1.2,.75,-1.2),(-.2,.7,-7),48),(gr,(1.2,1,-1),(-.45,1,-6),48),(gr+.55,(1.7,1.7,2.2),(-.3,1.45,-3.6),47),(l,(2.2,2.1,6.6),(.3,1.5,-1.5),46)).water((k,SEA)),sunDir=[.5,.5,.75],**DAY);ablaze(s,'strand-b')
    s.mob('baker',(k,(-1.7,0,-2.4),(-.4,0,-5.6)),(gr,(-.6,0,-4.8),(-.4,0,-5.6)),(gr+.2,(-.6,0,-4.8),0),(gr+.3,(-.6,0,-4.8),0),(l,(.6,0,1.6),0))
    s.mob('hen',(k,(-.4,0,-5.6),20),(gr,(-.4,0,-5.6),20),(gr+.2,(-.6,1.95,-4.8),0,dict(arc=.3)),(gr+.3,(-.6,1.95,-4.8),0),(l,(.6,1.95,1.6),0)).act('hen','flap',gr,len=40)
    # home with two towns
    m=w('and',5)-.12
    s=far(p.shot('3m',l,m,'strand').cam((l,(44,58,30),(2,0,74),58),(m,(40,60,34),(4,0,80),58)).water((l,SEA)),sunDir=[.6,.55,-.3],**DAY);ablaze(s,'strand')
    turtle(s,swim(pose(AWAKE,at=lambda t:(6*(t-l),0,92+6*(t-l)),yaw=[(l-.5,25),(m+.5,150)]),l-.2,.8,30),'isle2')
    n=w('two')-.1
    SU=dict(sunDir=[-.45,.3,-.8],fogNear=120,fogFar=480);mv=lambda t0,v=8:(lambda t:(0,.4*math.sin((t-t0)*2.4),-v*(t-t0)))
    s=far(p.shot('3n',m,n,'sea-s').cam((m,(-24,8,-104),(0,8,-40),54),(n,(-21,9,-114),(0,9,-52),54),ease='linear').water((m,SEA)),**SU);turtle(s,swim(pose(AWAKE,at=mv(m,10),lid=[(m,.15),(m+.4,.7),(n,.5)]),m,.5,24),'isle2');foam(s)
    o=w('and',6)-.1
    s=far(p.shot('3o',n,o,'sea-s').cam((n,(26,54,-104),(4,1,-26),54),(o,(14,66,-124),(2,0,-44),56),ease='linear').water((n,SEA)),**SU);turtle(s,swim(pose(AWAKE,at=mv(n,8),lid=.3),n,.45,26),'isle2');foam(s)
    # a quiet year
    q=w('for')+.05;r_=w('then',2)-.25;fc=(-60,0,-30)
    def bench(s):
        pim(s,(s.t0,(9.8,0,-39.1),180)).act('pim','sit',s.t0-1,len=400);stay(s,'kid2',(11.1,0,-38.9),(10,0,-60),scale=.6);stay(s,'hen',(9.6,0,-36.8),170);turtle(s,pose(SLEEP),None)
    s=near(p.shot('3p',o,q,'deck2').cam((o,(16.4,2.6,-47.4),(10.2,1.1,-38.4),44),(q,(15.9,2.4,-46.8),(10.2,1.1,-38.4),43)).water((o,SEA)),sunDir=[.5,.5,-.7]);bench(s)
    s=near(p.shot('3q',q,r_,'deck2-w',8).cam((q,(15.9,2.4,-46.8),(10.2,1.1,-38.4),43),(r_,(15.3,2.2,-46),(10.2,1.1,-38.4),42)).water((q,SEA)),sunDir=[.5,.4,-.7],sat=.85,horizon='#d6dfe8',zenith='#9fb3c8',sunI=3,fogNear=30,fogFar=160).snow(1,n=2600);bench(s)
    u=w('and',7)-.15;hu=w('hum')
    s=p.shot('3r',r_,u,'deck2-n').cam((r_,(4.6,2.1,-25.6),(.6,.9,-20.6),46),(u,(3.6,1.7,-24.4),(.4,1,-20.6),42)).water((r_,SEA)).look(**NL).light((3,2.6,-23.6),5,8).set(rumble=[[0,0],[int((w('ground')-r_)*30),0],[int((w('ground')-r_)*30)+15,.09],[90,.09]])
    pim(s,(r_,(.5,0,-20.8),(3,0,-25)),(hu-.35,(.5,0,-20.8),(3,0,-25)),(hu-.05,(.6,0,-21.4),(3,0,-25)),(u,(.6,0,-21.4),(3,0,-25))).act('pim','sit',r_-1,len=int((hu-.4-r_+1)*30)).act('pim','headDrop',w('ground')+.1,len=12).act('pim','lookUp',hu+.1,len=14)
    s.mob('hen',(r_,(2,0,-20.2),200),(w('starts'),(2,0,-20.2),200),(w('starts')+.25,(2.3,0,-20.5),100,dict(arc=.4)),(hu,(2.3,0,-20.5),100),(hu+.25,(2.1,0,-20.2),200,dict(arc=.4)));stay(s,'kid2',(-1.4,0,-20.6),(2,0,-26),scale=.6)
    A=lookout(p,True);z1=u+.6
    X,Y,Z=ME;s=far(p.shot('3s',u,p.T,'strand-n').cam((u,(X+1.6,Y+1.9,Z-5),(X,Y+.8,Z+2),50),(u+.5,(X+4.6,Y+1.7,Z-1),(X,Y+.7,Z+.6),50),(u+.8,(X+2.8,Y+2.7,Z+5.2),(X+.5,Y-1,Z-9),52),(p.T-.25,*C3),(p.T,*C3)).water((u,SEA)),**NL,sunDir=[.3,.5,.8]);turtle(s,A,'isle2')
    pim(s,*[(k[0],k[1],180) for k in walk_head(s,'pim',A,u,z1,(-5,-13),-2)],(z1+.03,ongoing(A,0,*px),180));ablaze(s,'strand-n');crowd(s,100,(-14,-14),(14,-4.4),face=(0,8,40));s.light((ME[0]+1.5,ME[1]+2.5,ME[2]+3.5),4,8,'#9db8ff');s.light((ME[0]+1.5,ME[1]+2,ME[2]-3),3,7,'#ffb070');return p
P=[part1(),part2(),part3()]
run(SLUG,W,P,CAST)
