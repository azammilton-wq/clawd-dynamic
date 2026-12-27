"""Shared tools for the block-town stories: worlds, shots, previews, sound, finished reels. See GUIDE.md."""
import json,math,random,subprocess,sys,hashlib,os,re,shutil,fcntl,time
from pathlib import Path
FPS=30;PUB=Path('public/mc-preview');SKINS=Path('mc-assets/custom/skins/wide');BUNDLE=os.environ.get('BUNDLE','out/t2')
BF=os.environ.get('BLOCKFAST','/home/user/clawd-dynamic/projects/blockfast/target/release/blockfast')
def yaw(a,b):return round(math.degrees(math.atan2(-(b[0]-a[0]),b[2]-a[2])),1)
class lock:
    """n programs at a time over all stories, so four cores are not fought over"""
    def __init__(s,name,n=1):s.n,s.name=n,name
    def __enter__(s):
        t=time.time()
        while 1:
            for i in range(s.n):
                s.f=open(f'/tmp/blockstories-{s.name}-{i}.lock','w')
                try:fcntl.flock(s.f,fcntl.LOCK_EX|fcntl.LOCK_NB);w=time.time()-t;w>2 and print(f'(waited {w:.0f}s for a free slot)');return s
                except OSError:s.f.close()
            time.sleep(.5)
    def __exit__(s,*a):s.f.close()
# ------------------------------------------------------------------ worlds
class World:
    """blocks by code. Coordinates are block cells; +y up. Everything not filled is air."""
    def __init__(s,id,preset='day',near=45,far=110,seed=1):s.id=id;s.pal={'a':'air'};s.ops=[];s.sky={'preset':preset,'fogNear':near,'fogFar':far};s.mobs=[];s.items=[];s.r=random.Random(seed);s.backdrop=None
    def _p(s,b):
        k=''.join(c if c.isalnum() else '_' for c in b)[:24]
        while s.pal.get(k,b)!=b:k=k[:-2]+str(len(s.pal))
        s.pal[k]=b;return k
    def fill(s,a,b,k):s.ops.append({'op':'fill','from':list(a),'to':list(b),'block':s._p(k)});return s
    def block(s,a,k):s.ops.append({'op':'block','at':list(a),'block':s._p(k)});return s
    def walls(s,a,b,k):s.ops.append({'op':'walls','from':list(a),'to':list(b),'block':s._p(k)});return s
    def tree(s,x,z,y=0,log='oak_log',leaves='oak_leaves',h=4):s.fill((x-2,y+h-1,z-2),(x+2,y+h,z+2),leaves);s.fill((x-1,y+h+1,z-1),(x+1,y+h+2,z+1),leaves);s.fill((x,y,z),(x,y+h,z),log);return s
    def lamp(s,x,z,y=0,post='stripped_spruce_log'):s.fill((x,y,z),(x,y+2,z),post);s.block((x,y+3,z),'lantern');return s
    def door(s,x,y,z,facing='south',wood='oak',hinge='left',open=False):
        for h,d in(('lower',0),('upper',1)):s.block((x,y+d,z),f'{wood}_door[facing={facing},half={h},hinge={hinge},open={str(open).lower()}]')
        return s
    def house(s,cx,z0,y=0,wall='birch_planks',log='stripped_oak_log',roof='spruce',wood='oak',lit=True):
        """7 wide (cx-3..cx+3), 7 deep (z0..z0+6), front door at (cx,y,z0) facing -z, pitched roof to y+8"""
        z1=z0+6;x0,x1=cx-3,cx+3;s.fill((x0,y-1,z0),(x1,y-1,z1),'spruce_planks');s.walls((x0,y,z0),(x1,y,z1),'cobblestone');s.walls((x0,y+1,z0),(x1,y+3,z1),wall)
        for x in(x0,x1):
            for z in(z0,z1):s.fill((x,y,z),(x,y+3,z),log)
        s.door(cx,y,z0,wood=wood);s.fill((cx-2,y+1,z0),(cx-2,y+2,z0),'glass');s.fill((cx+2,y+1,z0),(cx+2,y+2,z0),'glass')
        for x in(x0,x1):s.fill((x,y+1,z0+3),(x,y+2,z0+3),'glass')
        s.fill((cx-1,y+1,z1),(cx+1,y+2,z1),'glass');s.block((cx-1,y+2,z0-1),'wall_torch[facing=north]')
        if lit:s.block((cx-2,y+3,z0+1),'glowstone');s.block((cx+2,y+3,z0+1),'glowstone')
        slab={'brick':'bricks','deepslate_tile':'deepslate_tiles','stone_brick':'stone_bricks'}.get(roof,roof+'_planks')
        for k in range(3):
            for x in(x0,x1):s.fill((x,y+4+k,z0+k),(x,y+4+k,z1-k),wall)
        for x in(x0,x1):s.block((x,y+7,z0+3),wall)
        for k in range(4):
            s.fill((x0-1,y+4+k,z0-1+k),(x1+1,y+4+k,z0-1+k),f'{roof}_stairs[facing=south,half=bottom,shape=straight]');s.fill((x0-1,y+4+k,z1+1-k),(x1+1,y+4+k,z1+1-k),f'{roof}_stairs[facing=north,half=bottom,shape=straight]')
        s.fill((x0-1,y+8,z0+3),(x1+1,y+8,z0+3),slab);return s
    def mob(s,id,kind,variant=None,overlays=None):s.mobs.append({'id':id,'mob':kind,**({'variant':variant} if variant else {}),**({'overlays':overlays} if overlays else {}),'at':[len(s.mobs)*2,90,0],'facing':180,'action':'idle'});return s
    def villager(s,id,type='plains',job='none'):return s.mob(id,'villager',overlays=['type/'+type]+(['profession/'+job] if job!='none' else []))
    def _park(s):
        """the compiler wants every actor on open ground; shots move them anyway"""
        if not s.mobs:return
        H={};NO=re.compile('grass$|poppy|daisy|flower|dandelion|torch|carpet|snow$|fern|water|lava|door|sign|air$')
        for o in s.ops:
            b=s.pal[o['block']]
            if o['op']=='block':a=c=o['at']
            else:a,c=o['from'],o['to']
            solid=not NO.search(b.split('[')[0]) or b.startswith('grass_block')
            for x in range(min(a[0],c[0]),max(a[0],c[0])+1):
                for z in range(min(a[2],c[2]),max(a[2],c[2])+1):
                    k=(x,z);t=max(a[1],c[1])
                    if b!='air' and t>=H.get(k,(-999,0))[0]:H[k]=(t,solid and b.split('[')[0].split('_')[-1] not in('stairs','slab','lantern','fence','wall','leaves','path'))
        ok=[k for k,(t,q) in H.items() if q and all(H.get((k[0]+i,k[1]+j),(999,0))[0]<=t for i in(-1,0,1) for j in(-1,0,1))]
        if len(ok)<len(s.mobs):sys.exit(f'world {s.id}: needs open flat ground for {len(s.mobs)} actors')
        step=max(1,len(ok)//len(s.mobs))
        for i,m in enumerate(s.mobs):k=ok[i*step];m['at']=[k[0],H[k][0]+1,k[1]]
    def stage(s,slug):
        s._park()
        """compile into public/mc-preview/<slug>/<id>; skipped when nothing changed"""
        d={'schemaVersion':'1.0.0','kind':'VoxelSet','id':s.id,'theme':'village','mcVersion':'any','palette':s.pal,'ops':s.ops,'sky':s.sky,'mobs':s.mobs,'props':[{'id':'t-'+i.replace('_','-'),'item':i,'at':[0,-20,40+k],'heldBy':None,'facing':0} for k,i in enumerate(s.items)],'characters':[],'cameras':[{'id':'wide','position':[14,6,-22],'lookAt':[-3,2,3],'fov':50}]}
        W=Path(f'projects/{slug}/sets');W.mkdir(parents=True,exist_ok=True);f=W/f'{s.id}.voxel.json';t=json.dumps(d);o=PUB/slug/s.id
        if not(f.exists() and f.read_text()==t and (o/'world.json').exists()):
            f.write_text(t);r=subprocess.run(['node','src/director/mc.ts','mc-stage',str(f),'--out',str(o)],capture_output=True,text=True)
            if r.returncode:f.unlink();sys.exit(f'WORLD {s.id} FAILED\n'+(r.stdout+r.stderr)[-2500:])
            w=[l for l in r.stdout.splitlines() if 'error' in l.lower() or 'UNKNOWN' in l];print('world',s.id,'staged',*w[:6])
        if s.backdrop:(o/'backdrop.json').write_text(json.dumps(s.backdrop))
        elif (o/'backdrop.json').exists():(o/'backdrop.json').unlink()
# ------------------------------------------------------------------ shots
class Shot:
    def __init__(s,part,id,t0,t1,env,xd=0):
        s.part,s.id,s.t0,s.t1,s.env,s.xd=part,id,t0,t1,env,xd;s.d={'cam':[],'mobs':{},'acts':{},'motion':'vanilla','gaitSync':True,'dof':0};s.n={'chests':[],'items':[],'ropes':[],'movers':[]};part.S.append(s)
    def f(s,t):return round((t-s.t0)*FPS)
    @property
    def end(s):return round((s.t1-s.t0)*FPS)
    def k(s,*ks):return [[s.f(t),v] for t,v in ks]
    def cam(s,*ks,ease='inOut'):
        s.d['cam']=[{'f':s.f(t),'pos':list(p),'look':list(l),'fov':v,'ease':ease} for t,p,l,v in ks];return s
    def mob(s,id,*ks,ease='linear'):
        o=[]
        for k in ks:
            t,at,fc=k[:3];e={'f':s.f(t),'at':list(at),'facing':yaw(at,fc) if isinstance(fc,(tuple,list)) else fc,'ease':ease}
            if len(k)>3:e.update(k[3])
            o.append(e)
        s.d['mobs'][id]=o;return s
    def act(s,id,kind,t,**kw):s.d['acts'].setdefault(id,[]).append({'f':s.f(t),'kind':kind,**kw});return s
    def chest(s,id,path,**kw):
        c={'id':id,'path':[{'f':s.f(p[0]),'at':list(p[1]),'facing':(p[2] if len(p)>2 else 180),'ease':'inOut',**(p[3] if len(p)>3 else {})} for p in path]}
        for k,v in kw.items():c[k]=s.f(v) if k=='pop' else (s.k(*v) if isinstance(v,list) else v)
        s.n['chests'].append(c);return s
    def item(s,item,path,show=None,ease='cubicOut',**kw):
        s.n['items'].append({'item':'item/'+item,'path':[{'f':s.f(p[0]),'at':list(p[1]),'ease':ease,**(p[2] if len(p)>2 else {})} for p in path],**({'show':s.k(*show)} if show else {}),**kw});return s
    def rope(s,a,b,t=None,**kw):s.n['ropes'].append({'a':a,'b':b,'f0':-99 if t is None else s.f(t),**kw});return s
    def mover(s,set,path,ease='inOut',**kw):
        s.n['movers'].append({'set':set,'path':[{'f':s.f(p[0]),'at':list(p[1]),'facing':(p[2] if len(p)>2 else 0),'ease':ease} for p in path],**{k:s.k(*v) for k,v in kw.items()}});return s
    def snow(s,a=1,b=None,wind=1.2,n=900):s.n['snow']={'k':[[0,a],[s.end,a if b is None else b]],'wind':wind,'n':n};return s
    def water(s,*ks):(a,y0),(b,y1)=ks if len(ks)==2 else (ks[0],(ks[0][0]+1,ks[0][1]));s.d['flood']=[{'at':[0,0],'r':200,'y0':y0,'y1':y1,'f0':s.f(a),'f1':s.f(b),'floor':-60,'opacity':.9}];return s
    def storm(s,k0=1,k1=None,rain=.6):s.d['storm']={'keys':[[0,k0],[s.end,k0 if k1 is None else k1]],'rain':rain};return s
    def fire(s,cells,t0=None,t1=None,**kw):s.d.setdefault('fires',[]).append({'cells':[list(c) for c in cells],'f0':0 if t0 is None else s.f(t0),'f1':0 if t1 is None else s.f(t1),**kw});return s
    def shake(s,t,amp=.06,len=14):s.d.setdefault('shake',[]).append({'f':s.f(t),'amp':amp,'len':len});return s
    def light(s,at,i=3,reach=6,color='#ffb060',flicker=0,keys=None):s.d.setdefault('rims',[]).append({'at':list(at),'i':i,'reach':reach,'color':color,'flicker':flicker,**({'keys':s.k(*keys)} if keys else {})});return s
    def look(s,**kw):s.d.setdefault('vivid',{}).update(kw);return s
    def set(s,**kw):s.d.update(kw);return s
class Part:
    def __init__(s,slug,n):
        s.slug,s.n,s.S=slug,n,[];v=json.loads(Path(f'projects/{slug}/audio/words{n}.json').read_text());s.words,s.lines,s.frames,s.T=v['words'],v['lines'],v['frames'],v['frames']/FPS
        s.base=PUB/slug/f'part{n}'
    def w(s,word,k=1,edge='s'):
        """time of the k-th time a word is spoken (letters only, any case)"""
        c=lambda x:re.sub(r"[^a-z0-9']",'',x.lower());h=[x for x in s.words if c(x['w'])==c(word)]
        if len(h)<k:raise SystemExit(f'{s.slug} part {s.n}: "{word}" is spoken {len(h)} times');
        return h[k-1][edge]
    def shot(s,id,t0,t1,env,xd=0):return Shot(s,id,round(t0*FPS)/FPS,round(t1*FPS)/FPS,env,xd)
    def write(s,mobs):
        s.S.sort(key=lambda x:x.t0);plan=[];dire={}
        assert abs(s.S[0].t0)<.02 and abs(s.S[-1].t1-s.T)<.05,f'part {s.n}: shots must run from 0 to {s.T}'
        ids=[x.id for x in s.S];assert len(set(ids))==len(ids),f'part {s.n}: shot ids repeat'
        for a,b in zip(s.S,s.S[1:]):assert abs(a.t1-b.t0)<.02,f'part {s.n}: gap or overlap between {a.id} (ends {a.t1:.2f}) and {b.id} (starts {b.t0:.2f})'
        for q in s.S:
            assert q.d['cam'],f'{q.id}: no camera';f0,f1=round(q.t0*FPS),round(min(q.t1,s.T)*FPS)
            for m in mobs:q.d['mobs'].setdefault(m,[{'f':0,'at':[0,-90,0],'facing':0,'hidden':True}])
            bad=set(q.d['mobs'])-set(mobs);assert not bad,f'{q.id}: not in the cast: {bad}'
            if q.xd:q.d['dissolve']=q.xd
            q.d['night']=q.n;dire[q.id]=q.d
            plan.append({'shotId':q.id,'take':None,'startSec':f0/FPS,'endSec':f1/FPS,'startFrame':f0,'endFrame':f1,'environmentId':q.env,'charactersPresent':[],'narrationText':'','cameraDirectives':[{'id':'c'+q.id,'startFrame':f0,'endFrame':f1,'action':'camera.dissolve' if q.xd else 'camera.hold','anchor':None,'params':{},'sourceRefs':[]}],'animationEvents':[],'continuityState':[],'skipped':[]})
        s.base.mkdir(parents=True,exist_ok=True);(s.base/'plan.json').write_text(json.dumps({'schemaVersion':'1.0.0','kind':'AnimationPlan','script':{'file':'','sha256':''},'fps':FPS,'generatedBy':{'backend':'skill','model':s.slug},'shots':plan}));(s.base/'direction.json').write_text(json.dumps({'shots':dire}))
        shutil.copy(f'projects/{s.slug}/audio/voice{s.n}.wav',s.base/'voice.wav');print(f'part {s.n}: {len(plan)} shots, {plan[-1]["endFrame"]} frames')
def run(slug,worlds,parts,mobs):
    """call at the end of story.py"""
    for w in worlds:w.stage(slug)
    for p in parts:p.write(mobs)
# ------------------------------------------------------------------ pictures
def sh(cmd,**kw):
    r=subprocess.run([str(c) for c in cmd],capture_output=True,text=True,**kw);t='\n'.join(l for l in (r.stdout+r.stderr).splitlines() if not re.search(r'memory|404 \(Not|^\s*$',l,re.I))
    if r.returncode:sys.exit(f'FAILED: {" ".join(str(c) for c in cmd[:4])}\n{t[-2500:]}')
    return t
def record(slug,n,a,b,out,pages=4,every=1,only=None):return sh(['node',Path(__file__).parent/'extract.mjs',out,f'mc-preview/{slug}/part{n}',a,b,pages,every]+([only] if only else []),env={**os.environ,'BUNDLE':BUNDLE,'CHROME_PATH':os.environ.get('CHROME_PATH','/usr/bin/google-chrome')})
def preview(slug,n,sids=None,every=None,size=(360,640)):
    """contact sheet(s) of part n: about 3 pictures a shot, or every k-th frame of the named shots"""
    from PIL import Image,ImageDraw,ImageFont
    pl=json.loads((PUB/slug/f'part{n}/plan.json').read_text())['shots'];pl=[s for s in pl if not sids or s['shotId'] in sids];assert pl,'no such shot'
    a,b=pl[0]['startFrame'],pl[-1]['endFrame']-1;every=every or (12 if not sids else max(3,(b-a)//14));O=Path(f'out/{slug}/pre{n}');shutil.rmtree(O,ignore_errors=True);(O/'png').mkdir(parents=True)
    with lock('preview',2):print(record(slug,n,a,b,O,2,every,','.join(s['shotId'] for s in pl) if sids else None));t=sh([BF,O,f'{a}-{b}',O/'png','--size',f'{size[0]}x{size[1]}','--every',every])
    W=json.loads(Path(f'projects/{slug}/audio/words{n}.json').read_text())['words'];F=[(f,s) for f in range(a,b+1,every) for s in pl if s['startFrame']<=f<s['endFrame'] and (O/f'png/{f:05}.png').exists()]
    ft=ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-Bold.otf',15);w,h=(230,409) if not sids else (300,533);c=8 if not sids else 6;L=[];per=c*(4 if not sids else 3)
    for g in range(0,len(F),per):
        G=F[g:g+per];S=Image.new('RGB',(c*(w+4),-(-len(G)//c)*(h+40)),'#15171c');d=ImageDraw.Draw(S)
        for i,(f,s) in enumerate(G):
            x,y=i%c*(w+4),i//c*(h+40);S.paste(Image.open(O/f'png/{f:05}.png').convert('RGB').resize((w,h)),(x,y));sp=' '.join(q['w'] for q in W if f/FPS-.05<=q['s']<(f+every)/FPS-.05)
            d.text((x+3,y+h+3),f"{s['shotId']}  {f/FPS:.2f}s",font=ft,fill='#ffd53b');d.text((x+3,y+h+20),sp[:30],font=ft,fill='#e6e8ee')
        p=O/f'sheet{g//per+1}.png';S.save(p);L.append(str(p.resolve()))
    print('look at:',*L,sep='\n  ')
def loop(slug,n):
    """how close the last picture is to the first (0 = the same). Under about 12 reads as a clean loop"""
    from PIL import Image,ImageChops,ImageStat,ImageFilter
    e=json.loads((PUB/slug/f'part{n}/plan.json').read_text())['shots'][-1]['endFrame']-1;O=Path(f'out/{slug}/loop{n}');shutil.rmtree(O,ignore_errors=True);(O/'png').mkdir(parents=True)
    with lock('preview',2):
        for f in(0,e):record(slug,n,f,f,O,1);sh([BF,O,f'{f}-{f}',O/'png','--size','360x640'])
    a,b=[Image.open(O/f'png/{f:05}.png').convert('RGB') for f in(0,e)];d=sum(ImageStat.Stat(ImageChops.difference(a.filter(ImageFilter.GaussianBlur(4)),b.filter(ImageFilter.GaussianBlur(4)))).mean)/3
    S=Image.new('RGB',(724,640));S.paste(a,(0,0));S.paste(b,(364,0));S.save(O/'pair.png');print(f'part {n}: first against last picture: {d:.1f}  {(O/"pair.png").resolve()}')
def final(slug,n,title):
    """the finished reel: every frame at 1080x1920, sound, captions"""
    pl=json.loads((PUB/slug/f'part{n}/plan.json').read_text())['shots'];N=pl[-1]['endFrame'];R=Path(f'out/{slug}/rec{n}');shutil.rmtree(R,ignore_errors=True);V=Path(f'out/{slug}/part{n}_silent.mp4');t0=time.time()
    with lock('final',1):
        t=record(slug,n,0,N-1,R,4);t1=time.time();miss=[f for f in range(N) if not (R/f'frame/{f:05}.json').exists()];assert not miss,f'frames not recorded: {miss[:9]}'
        r=sh([BF,R,f'0-{N-1}',V,'--crf','15']);t2=time.time();print(t);print(r.splitlines()[0]);shutil.rmtree(R)
    print(f'record {t1-t0:.0f}s, draw {t2-t1:.0f}s');mux(slug,n,title)
def mux(slug,n,title):
    """sound, captions and the subscribe button on the drawn pictures (no drawing)"""
    import audio,captions
    N=json.loads((PUB/slug/f'part{n}/plan.json').read_text())['shots'][-1]['endFrame'];V=Path(f'out/{slug}/part{n}_silent.mp4')
    A=audio.mix(slug,n,N);C=captions.make(slug,n,title,N);F=Path('out/reels');F.mkdir(parents=True,exist_ok=True);f=F/f'{slug}-part{n}.mp4'
    with lock('final',1):sh(['ffmpeg','-y','-v','error','-i',V,'-i',A,'-vf',f'ass={C},format=yuv420p','-c:v','libx264','-preset','fast','-crf','19','-maxrate','14M','-bufsize','20M','-r','30','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-c:a','aac','-b:a','192k','-t',f'{N/30:.4f}','-movflags','+faststart',f])
    q=sh(['ffprobe','-v','error','-count_packets','-show_entries','stream=codec_name,width,height,nb_read_packets,duration','-of','csv=p=0',f]).split();print(f'{f.resolve()}  {q}  want {N} frames, {f.stat().st_size/1e6:.1f} MB')
if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).parent));a=sys.argv[1:]
    if a[0]=='preview':preview(a[1],int(a[2]),a[3].split(',') if len(a)>3 and a[3]!='all' else None,int(a[4]) if len(a)>4 else None)
    elif a[0]=='loop':loop(a[1],int(a[2]))
    elif a[0] in('final','mux'):
        T=json.loads(Path(f'projects/{a[1]}/story.json').read_text())['title']
        for n in a[2:]:(final if a[0]=='final' else mux)(a[1],int(n),T)
    elif a[0]=='mix':
        import audio
        for n in a[2:]:audio.mix(a[1],int(n),json.loads((PUB/a[1]/f'part{n}/plan.json').read_text())['shots'][-1]['endFrame'])
    elif a[0]=='words':
        for n in a[2:] or '123':
            v=json.loads(Path(f'projects/{a[1]}/audio/words{n}.json').read_text());print(f'PART {n}: {v["seconds"]}s')
            for l in v['lines']:print(f'  {l["s"]:6.2f}-{l["e"]:6.2f}  '+' '.join(f'{w["w"]}@{w["s"]:.2f}' for w in v['words'] if l['s']-.001<=w['s']<l['e']))
    else:sys.exit('preview | loop | final | mux | mix | words')
