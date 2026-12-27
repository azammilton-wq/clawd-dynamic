"""Original score (synthesised here), sound effects on their moments, and the mix for the three parts."""
import numpy as np,subprocess,sys,json
from pathlib import Path
SR=48000;PARTS={1:(0,29.62),2:(29.62,59.72),3:(59.72,87.0)};D=Path('projects/night-chests/audio');SND=Path('mc-assets/sounds');N=int(87.2*SR);rng=np.random.default_rng(4)
def dec(p,ch=2):
    b=subprocess.run(['ffmpeg','-v','error','-i',str(p),'-f','f32le','-ac',str(ch),'-ar',str(SR),'-'],capture_output=True,check=True).stdout;return np.frombuffer(b,np.float32).reshape(-1,ch).astype(float)
def put(buf,x,t,g=1,pan=0):
    i=int(t*SR);x=x[max(0,-i):];i=max(0,i);x=x[:max(0,len(buf)-i)]
    if x.ndim==1:x=np.stack([x,x],1)
    buf[i:i+len(x)]+=x*g*np.array([min(1,1-pan),min(1,1+pan)])
hz=lambda m:440*2**((m-69)/12)
def pluck(m,v=1,d=1.8):
    t=np.arange(int(d*SR))/SR;f=hz(m);return v*(np.sin(2*np.pi*f*t)*np.exp(-t*3.2)+.35*np.sin(2*np.pi*f*4*t)*np.exp(-t*11)+.12*np.sin(2*np.pi*f*9.2*t)*np.exp(-t*28))*np.minimum(1,t/.003)
def pad(ms,d,v=1):
    t=np.arange(int(d*SR))/SR;y=0
    for m in ms:
        for c in(-.06,.05):f=hz(m+c);y=y+sum(np.sin(2*np.pi*f*k*t+rng.random()*6)/k**2.1 for k in(1,2,3,4))
    return v*y/len(ms)*np.minimum(1,t/.9)*np.minimum(1,(d-t)/.9)
def low(m,d,v=1):
    t=np.arange(int(d*SR))/SR;return v*np.sin(2*np.pi*hz(m)*t)*np.minimum(1,t/.02)*np.exp(-t*1.4)
def drum(v=1):
    t=np.arange(int(.5*SR))/SR;return v*np.sin(2*np.pi*(52*t+9*(1-np.exp(-t*22))))*np.exp(-t*9)
mus=np.zeros((N,2))
C={'Am':(57,60,64),'F':(53,57,60),'C':(48,55,64),'G':(55,59,62),'Em':(52,59,64),'Dm':(50,57,62),'E':(52,56,59)}
#        start end   chords                       mood   (beat .6 s, bar 2.4 s)
SEQ=[(0,17,'Am F C G Am F C'.split(),'warm'),(17,29.8,'Am Em F E Am'.split(),'low'),(29.8,43,'Dm Am F E Am'.split(),'low'),(43,49.5,'Am F E'.split(),'tense'),(49.5,60,'Am Am F E E'.split(),'storm'),
 (60,75,'F G Am F C G C'.split(),'rise'),(75,83,'F G C C'.split(),'warm'),(83,87.2,'Am Am'.split(),'end')]
for a,b,ch,mood in SEQ:
    bar=(b-a)/len(ch);bt=bar/8
    for i,c in enumerate(ch):
        t=a+i*bar;m=C[c];put(mus,pad(m,bar+1,{'warm':.10,'low':.13,'tense':.15,'storm':.17,'rise':.13,'end':.15}[mood]),t-.2)
        put(mus,low(m[0]-12,bar,.28 if mood!='low' else .2),t)
        if mood in('warm','rise'):
            for k,(n,o) in enumerate(((0,12),(1,12),(2,12),(1,24),(2,12),(1,12),(0,24),(2,12))):put(mus,pluck(m[n]+o,.13 if k%2 else .19),t+k*bt+rng.normal(0,.004),pan=.35*(-1)**k)
        elif mood in('low','tense'):
            for k,(n,o) in ((0,(2,12)),(3,(1,12)),(6,(0,12))):put(mus,pluck(m[n]+o,.15,2.5),t+k*bt,pan=.3*(-1)**k)
        if mood=='tense':
            for k in range(8):put(mus,low(m[0]-12,.3,.22),t+k*bt)
        if mood in('storm','rise'):
            for k in((0,3,4,6,7) if mood=='storm' else(0,4,6)):put(mus,drum(.42 if mood=='storm' else .28),t+k*bt)
put(mus,pluck(69,.3,3.5),84.29);put(mus,pluck(64,.25,3.5),84.75);put(mus,pluck(57,.3,3.5),85.3)
put(mus,pluck(64,.25,3),19.72);put(mus,pluck(63,.22,3),19.95)
# a small room
ir=rng.normal(size=(int(1.6*SR),2))*np.exp(-np.arange(int(1.6*SR))/SR*3.6)[:,None];ir/=np.sqrt((ir**2).sum(0));n=2**int(np.ceil(np.log2(N+len(ir))))
wet=np.fft.irfft(np.fft.rfft(mus,n,0)*np.fft.rfft(ir,n,0),n,0)[:N];mus=mus+.28*wet
# effects: (time, sound, level, pan)
fx=np.zeros((N,2));src={}
def s(n):
    if n not in src:src[n]=dec(SND/(n+'.ogg'))/1;src[n]/=max(1e-6,np.abs(src[n]).max())
    return src[n]
O,CL,CL2,SP,SP2,HS,POP,RO='block_chest_open','block_chest_close1','block_chest_close2','liquid_splash','liquid_splash2','liquid_heavy_splash','random_pop','mob_horse_leather'
E=[(.25,SP,.2,0),(1.3,SP2,.22,-.2),(1.6,CL,.3,0),(1.9,CL2,.28,-.3),(2.2,CL,.28,.3),(2.45,CL2,.25,-.4),(4.15,O,.5,0),(5.6,POP,.4,0),(7.75,POP,.3,0),(8.5,'mob_villager_yes1',.25,0),(9.25,'fire_ignite',.4,0),(10.45,'mob_villager_no1',.4,0),(11.6,O,.45,0),(12.75,POP,.4,0),(13.35,'mob_villager_no2',.3,0),(15.05,'mob_pig_say1',.4,-.2),(16.1,'mob_pig_say2',.32,-.3),
 (18.2,O,.5,0),(21.3,CL2,.18,0),(22.4,CL,.35,0),(23.2,CL2,.3,0),(23.45,CL,.28,0),(25.0,'mob_villager_idle1',.2,-.3),(26.1,'mob_villager_no1',.22,-.2),(30.75,'mob_villager_no2',.3,-.2),(34.75,O,.45,0),(36.72,O,.4,0)]
E+=[(39.2+.36*i,CL if i%2 else CL2,.4,-.3+.1*i) for i in range(7)]+[(43.4+.35*i,O,.36,.3-.2*i) for i in range(4)]+[(45.15,RO,.35,0),(45.9,RO,.3,0),(48.5,'mob_villager_no1',.24,0),(50.7,'ambient_weather_thunder1',.6,0),(51.7,HS,.6,0),(51.75,'ambient_weather_thunder2',.55,0),(52.5,SP,.4,-.2),(53.2,SP2,.4,.2),(54.05,HS,.45,0),(55.15,CL2,.4,0),(58.7,'ambient_weather_thunder1',.45,.2),
 (60.65,'mob_villager_yes2',.25,0),(61.6,'liquid_swim1',.3,.2),(62.8,'liquid_swim10',.3,0),(63.9,HS,.25,0),(65.7,RO,.4,0),(66.6,RO,.45,0),(67.0,RO,.45,.2),(67.4,RO,.45,-.2),(68.3,'liquid_swim1',.3,0),(69.3,'liquid_swim10',.3,0),(70.94,CL,.4,0),(71.68,CL2,.4,0),(72.45,'mob_pig_say1',.5,0),(73.75,CL,.4,0),(77.0,'mob_villager_yes1',.25,-.2)]+[(76.95+.13*i,POP,.22,0) for i in range(9)]+[(77.9,'mob_villager_yes2',.22,.2),(81.55,O,.45,0),(81.7,O,.32,-.4),(81.8,O,.3,.4),(85.4,'liquid_swim1',.15,0)]
for t,n_,g,p in E:put(fx,s(n_),t-.01,g,p)
def bed(names,a,b,g,fi=.4,fo=.6):
    x=np.zeros((int((b-a)*SR),2));t=0;i=0
    while t<b-a:
        c=s(names[i%len(names)]).copy();k=min(int(.25*SR),len(c)//3);r=np.linspace(0,1,k)[:,None];c[:k]*=r;c[-k:]*=r[::-1];put(x,c,t);t+=len(c)/SR-.25;i+=1
    u=np.arange(len(x))/SR;put(fx,x*np.minimum(1,np.minimum(u/fi,(b-a-u)/fo))[:,None],a,g)
bed(['fire_fire'],9.2,11.42,.45,.05,.1);bed([f'ambient_weather_rain{i}' for i in(1,2,3,4)],49.55,72.5,.30,.5,6)
# sea: slow filtered noise, louder on the wall and at the end
w=rng.normal(size=N);k=np.fft.rfft(w);f=np.fft.rfftfreq(N,1/SR);w=np.fft.irfft(k/(1+(f/420)**2)*(f>60),N);w/=np.abs(w).max();t=np.arange(N)/SR;put(fx,w*(.55+.45*np.sin(2*np.pi*t/5.2-1.2)),0,.13)
# voice, ducking, mix
vo=dec(D/'vo.wav',1)[:,0];v=np.zeros(N);v[:len(vo)]=vo[:N];v/=np.abs(v).max()
e=np.convolve(np.abs(v[::48]),np.ones(180)/180,'same');e=np.interp(np.arange(N),np.arange(len(e))*48,e);duck=1-.62*np.clip(e/.09,0,1)
stem=lambda x:20*np.log10(np.sqrt((x**2).mean())+1e-9)
mix=v[:,None]*.8+mus*.42*duck[:,None]+fx*.8*(.45+.55*duck[:,None])
print('levels dB  voice %.1f  music %.1f  effects %.1f'%(stem(v*.8),stem(mus*.42*duck[:,None]),stem(fx*.8)))
for p,(a,b) in PARTS.items():
    x=mix[int(a*SR):int(b*SR)].copy();r=int(.03*SR);x[:r]*=np.linspace(0,1,r)[:,None];r=int((.35 if p<3 else 1.0)*SR);x[-r:]*=np.linspace(1,0,r)[:,None]
    o=D/f'mix{p}.wav';q=subprocess.run(['ffmpeg','-y','-v','error','-f','f32le','-ac','2','-ar',str(SR),'-i','-','-af','loudnorm=I=-14:TP=-1.5:LRA=9','-ar',str(SR),str(o)],input=x.astype(np.float32).tobytes(),check=True)
    r=subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',str(o),'-af','ebur128=peak=true','-f','null','-'],capture_output=True,text=True).stderr;print(p,round(len(x)/SR,2),[l.strip() for l in r.splitlines()[-14:] if 'I:' in l or 'Peak:' in l])
