"""Original score (synthesised here), effects on their moments, voice, and a mix that loops without a seam."""
import json,subprocess,urllib.request,hashlib,re
import numpy as np
from pathlib import Path
SR=48000;SND=Path('mc-assets/sounds');ASSETS=Path('/tmp/claude-0/s/272689713827/scratchpad/mcjar/assets.json')
def dec(p,ch=2):return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',str(p),'-f','f32le','-ac',str(ch),'-ar',str(SR),'-'],capture_output=True,check=True).stdout,np.float32).reshape(-1,ch).astype(float)
def sound(n,cache={}):
    """a game sound by its path, like mob/sheep/say1 (fetched once from Mojang's servers)"""
    if n not in cache:
        p=SND/(n.replace('/','_')+'.ogg')
        if not p.exists():
            d=json.loads(ASSETS.read_text());d=d.get('objects',d);k=f'minecraft/sounds/{n}.ogg'
            if k not in d:raise SystemExit(f'no sound {n}. Close names: '+' '.join(x[17:-4] for x in d if n.split('/')[-1].rstrip('0123456789') in x and x.endswith('.ogg'))[:600])
            h=d[k]['hash'];b=urllib.request.urlopen(f'https://resources.download.minecraft.net/{h[:2]}/{h}',timeout=30).read();assert hashlib.sha1(b).hexdigest()==h;p.write_bytes(b)
        x=dec(p);cache[n]=x/max(1e-6,np.abs(x).max())
    return cache[n]
def put(buf,x,t,g=1,pan=0):
    """add x at time t; what runs past the end comes back in at the start, so the loop has no seam"""
    if x.ndim==1:x=np.stack([x,x],1)
    N=len(buf);x=x[:N]*g*np.array([min(1,1-pan),min(1,1+pan)]);i=int(t*SR)%N;k=min(len(x),N-i);buf[i:i+k]+=x[:k];buf[:len(x)-k]+=x[k:]
hz=lambda m:440*2**((m-69)/12);tt=lambda d:np.arange(int(d*SR))/SR
def pluck(m,v,d=1.8):t=tt(d);f=hz(m);return v*(np.sin(2*np.pi*f*t)*np.exp(-t*3.2)+.35*np.sin(2*np.pi*f*4*t)*np.exp(-t*11)+.12*np.sin(2*np.pi*f*9.2*t)*np.exp(-t*28))*np.minimum(1,t/.003)
def bell(m,v,d=2.6):t=tt(d);f=hz(m);return v*sum(a*np.sin(2*np.pi*f*r*t)*np.exp(-t*k) for r,a,k in((1,.8,1.6),(2.01,.35,2.4),(2.76,.3,3.5),(5.4,.14,7)))*np.minimum(1,t/.002)
def piano(m,v,d=2.2):t=tt(d);f=hz(m);return v*sum(np.sin(2*np.pi*f*k*(1+.0004*k*k)*t)*np.exp(-t*(1.4+k*.9))/k**1.3 for k in range(1,7))*np.minimum(1,t/.004)
def flute(m,v,d=1.1):t=tt(d);f=hz(m);return v*(np.sin(2*np.pi*f*t+.12*np.sin(2*np.pi*5*t)*np.minimum(1,t/.4))+.18*np.sin(4*np.pi*f*t))*np.minimum(1,t/.07)*np.minimum(1,(d-t)/.25)
LEAD={'pluck':pluck,'bell':bell,'piano':piano,'flute':flute}
C={'Am':(57,60,64),'F':(53,57,60),'C':(48,55,64),'G':(55,59,62),'Em':(52,59,64),'Dm':(50,57,62),'E':(52,56,59),'Bb':(58,62,65),'A':(57,61,64),'D':(50,57,66)}
def score(n,sec,key,lead,rng):
    """sec = [(t0,t1,'Am F C G',mood)]. moods: warm wonder low tense storm rise sad still"""
    mus=np.zeros((n,2));L=LEAD[lead]
    def pad(ms,d,v):
        t=tt(d);y=0
        for m in ms:
            for c in(-.06,.05):f=hz(m+c);y=y+sum(np.sin(2*np.pi*f*k*t+rng.random()*6)/k**2.1 for k in(1,2,3,4))
        return v*y/len(ms)*np.minimum(1,t/.9)*np.minimum(1,(d-t)/.9)
    def low(m,d,v):t=tt(d);return v*np.sin(2*np.pi*hz(m)*t)*np.minimum(1,t/.02)*np.exp(-t*1.4)
    def drum(v):t=tt(.5);return v*np.sin(2*np.pi*(52*t+9*(1-np.exp(-t*22))))*np.exp(-t*9)
    def tick(v):t=tt(.06);return v*rng.normal(size=len(t))*np.exp(-t*90)
    for a,b,ch,mood in sec:
        ch=ch.split();bar=(b-a)/len(ch);bt=bar/8
        for i,c in enumerate(ch):
            t=a+i*bar;m=[x+key for x in C[c]];put(mus,pad(m,bar+1,{'warm':.10,'wonder':.13,'low':.13,'tense':.15,'storm':.17,'rise':.13,'sad':.14,'still':.12}[mood]),t-.2);put(mus,low(m[0]-12,bar,.2 if mood in('low','sad','still','wonder') else .28),t)
            if mood in('warm','rise'):
                for k,(q,o) in enumerate(((0,12),(1,12),(2,12),(1,24),(2,12),(1,12),(0,24),(2,12))):put(mus,L(m[q]+o,.13 if k%2 else .19),t+k*bt+rng.normal(0,.004),pan=.35*(-1)**k)
            elif mood=='wonder':
                for k,(q,o) in((0,(0,24)),(2,(1,24)),(3,(2,24)),(5,(1,24)),(6,(0,36))):put(mus,L(m[q]+o-(12 if lead!='bell' else 0),.14),t+k*bt,pan=.35*(-1)**k)
            elif mood in('low','tense'):
                for k,(q,o) in((0,(2,12)),(3,(1,12)),(6,(0,12))):put(mus,L(m[q]+o,.15),t+k*bt,pan=.3*(-1)**k)
            elif mood=='sad':
                for k,(q,o) in((0,(0,12)),(2,(2,12)),(4,(1,24)),(7,(2,12))):put(mus,L(m[q]+o,.16),t+k*bt+rng.normal(0,.008),pan=.2*(-1)**k)
            elif mood=='still':put(mus,L(m[2]+12,.12),t+bt*2)
            if mood=='tense':
                for k in range(8):put(mus,low(m[0]-12,.3,.22),t+k*bt);put(mus,tick(.05 if k%2 else .09),t+k*bt)
            if mood in('storm','rise'):
                for k in((0,3,4,6,7) if mood=='storm' else(0,4,6)):put(mus,drum(.42 if mood=='storm' else .28),t+k*bt)
    ir=rng.normal(size=(int(1.6*SR),2))*np.exp(-np.arange(int(1.6*SR))/SR*3.6)[:,None];ir/=np.sqrt((ir**2).sum(0));q=np.zeros((n,2));q[:len(ir)]=ir[:n]
    return mus+.28*np.fft.irfft(np.fft.rfft(mus,None,0)*np.fft.rfft(q,None,0),n,0)
def mix(slug,p,frames):
    """projects/<slug>/story.json: {title, key, lead, parts:{"1":{music:[...], sfx:[[t,sound,gain,pan]...], beds:[[sound(s),t0,t1,gain]...]}}}"""
    J=json.loads(Path(f'projects/{slug}/story.json').read_text());P=J['parts'][str(p)];n=round(frames/30*SR);D=Path(f'projects/{slug}/audio');rng=np.random.default_rng(len(slug)*7+p)
    mus=score(n,P['music'],J.get('key',0),J.get('lead','pluck'),rng);fx=np.zeros((n,2))
    for t,s,g,*pan in P['sfx']:put(fx,sound(s),max(0,t-.01),g,pan[0] if pan else 0)
    put(fx,sound('random/pop'),frames/30-2.8,.5);put(fx,sound('random/orb'),frames/30-2.7,.22)  # the subscribe button
    for names,a,b,g in P.get('beds',[]):
        names=[names] if isinstance(names,str) else names;whole=a<=0 and b>=frames/30-.05;L=n if whole else int((b-a)*SR);x=np.zeros((L,2));t=0;i=0
        if names[0]=='sea':w=rng.normal(size=L);k=np.fft.rfft(w);f=np.fft.rfftfreq(L,1/SR);w=np.fft.irfft(k/(1+(f/420)**2)*(f>60),L);x=(w/np.abs(w).max()*(.6+.4*np.sin(2*np.pi*np.arange(L)/L*max(1,round(L/SR/5)))))[:,None].repeat(2,1)
        elif names[0]=='wind':
            w=rng.normal(size=L);k=np.fft.rfft(w);f=np.fft.rfftfreq(L,1/SR);u=np.arange(L)/L*2*np.pi;c=max(1,round(L/SR/6));lo,hi=[np.fft.irfft(k*np.exp(-((f-q)/(q*.35))**2),L) for q in(280,620)];lo/=np.abs(lo).max();hi/=np.abs(hi).max();x=((lo*.8+hi*.5*(.5+.5*np.sin(u*c+2)))*(.6+.4*np.sin(u*c)))[:,None].repeat(2,1)
        else:
            while t<L/SR:
                c=sound(names[i%len(names)]).copy();k=min(int(.25*SR),len(c)//3);r=np.linspace(0,1,k)[:,None];c[:k]*=r;c[-k:]*=r[::-1];put(x,c,t) if whole else x[int(t*SR):int(t*SR)+len(c)].__iadd__(c[:max(0,L-int(t*SR))]);t+=max(.3,len(c)/SR-.25);i+=1
        if not whole:u=np.arange(L)/SR;x*=np.minimum(1,np.minimum(u/.4,((b-a)-u)/.5)).clip(0)[:,None]
        put(fx,x,a,g)
    v=np.zeros(n);x=dec(D/f'voice{p}.wav',1)[:n,0];v[:len(x)]=x;v/=np.abs(v).max();e=np.interp(np.arange(n),np.arange(0,n,48),np.convolve(np.abs(v[::48]),np.ones(180)/180,'same'));duck=(1-.62*np.clip(e/.09,0,1))[:,None]
    m=v[:,None]*.8+mus*.42*duck*J.get('musicGain',1)+fx*.8*(.45+.55*duck);o=D/f'mix{p}.wav';raw=D/f'pre{p}.wav'
    def save(f,y):subprocess.run(['ffmpeg','-y','-v','error','-f','f32le','-ac','2','-ar',str(SR),'-i','-','-c:a','pcm_s16le',str(f)],input=y.astype(np.float32).tobytes(),check=True)
    def lufs(f):r=subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',str(f),'-af','ebur128=peak=true','-f','null','-'],capture_output=True,text=True).stderr;return float(re.findall(r'I:\s+(-?[\d.]+)',r)[-1]),float(re.findall(r'Peak:\s+(-?[\d.]+)',r)[-1])
    # one fixed gain for the whole reel plus a soft ceiling, so the end is exactly as loud as the start
    lim=lambda y:np.where(np.abs(y)<.6,y,np.sign(y)*(.6+.24*np.tanh((np.abs(y)-.6)/.24)));y=m/np.abs(m).max()*.8;save(raw,y);g=10**((-14-lufs(raw)[0])/20)
    save(o,lim(y*g));q=lufs(o);g*=10**((-14-q[0])/20);save(o,lim(y*g));raw.unlink();st=lambda x:20*np.log10(np.sqrt((x**2).mean())+1e-9);q=lufs(o)
    print(f'sound {slug} {p}: {q[0]} LUFS, peak {q[1]} dB; voice {st(v*.8):.0f} music {st(mus*.42*duck):.0f} effects {st(fx*.8):.0f} dB');return o
