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
        if y<2 or z<-14:continue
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
                if R0<=r<R1 and z<=0 and (y>=0 if up else y<0):G[x,y,z]='green_terracotta' if (y in(0,-1)) else ('lime_terracotta' if h3(x,y,z)<.75 else 'moss_block')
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
SLEEP=dict(neck=-13,nyaw=0,head=10,hyaw=0,lid=1,flF=-3,flR=-3,swF=-34,swR=-34,blF=-6,blR=-6,eye=0,eyeup=0)
AWAKE=dict(neck=52,nyaw=0,head=-46,hyaw=0,lid=.1,flF=-4,flR=-4,swF=-34,swR=-34,blF=-4,blR=-4,eye=0,eyeup=0)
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
exec(open(__file__.replace('story.py','test.py')).read()) if len(sys.argv)>1 and sys.argv[1]=='test' else None
