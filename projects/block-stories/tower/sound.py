from base import *
import p1,p2,p3
P={1:p1.p,2:p2.p,3:p3.p}
def steps(n,a,b,k=.3,s='stone',g=.22,pan=0):
    i=0
    while a+i*k<b:fx(P[n],a+i*k,f'step/{s}{i%4+1}',g,pan+.15*(-1)**i);i+=1
A=lambda n,*L:[fx(P[n],*x) for x in L]
w=P[1].w
A(1,(.05,'mob/villager/idle1',.4,-.2),(.62,'mob/chicken/hurt1',.35,.2),(1.6,'mob/villager/hit1',.3),(2.2,'mob/bat/takeoff',.12),(4.3,'mob/chicken/say1',.35,.3),(5.6,'random/pop',.3),(6.5,'mob/villager/yes1',.3,-.3),(7.45,'mob/villager/hit2',.35),(7.5,'mob/chicken/say2',.3,.4),(9.9,'mob/horse/jump',.2),(9.92,'random/pop',.35),(11.05,'mob/villager/hit3',.35),(12.0,'mob/chicken/say3',.25,-.4),(12.95,'mob/villager/no1',.3,.3),
 (13.6,'random/pop',.3),(13.95,'dig/wood1',.6),(14.25,'dig/wood2',.6),(14.55,'dig/wood3',.7),(15.4,'mob/villager/yes2',.25,-.4),(15.9,'mob/villager/yes3',.25,.4),(16.75,'mob/villager/yes1',.3),(17.2,'mob/chicken/say1',.25),(18.05,'ambient/weather/thunder1',.35),(19.22,'step/cloth1',.5),(19.5,'mob/villager/idle2',.2),(20.7,'random/breath',.3),(21.3,'block/bell/bell_use01',.3),(23.45,'mob/villager/haggle1',.35,-.3),(23.9,'mob/villager/haggle2',.35,.3),(24.55,'mob/villager/no1',.4,-.4),(24.7,'mob/villager/no2',.4,.4),(25.4,'mob/chicken/hurt1',.45),(26.0,'mob/bat/takeoff',.12))
steps(1,19.72,20.1);steps(1,26.0,26.9,.27)
w=P[2].w
for t in(.05,.32,.6,.9,1.2,26.4,26.55,26.7,26.95,27.2,27.5,27.8,28.1,28.35):fx(P[2],t,f'step/ladder{int(t*10)%5+1}',.4)
A(2,(.47,'dig/gravel2',.35),(1.65,'item/elytra/elytra_loop' if 0 else 'mob/enderdragon/wings1',.35),(2.2,'mob/enderdragon/wings2',.3),(2.8,'mob/enderdragon/wings3',.3),(3.6,'random/anvil_land',.12),(4.05,'block/bell/bell_use01',.3),(6.5,'mob/villager/idle1',.3,.2),(7.0,'mob/villager/idle2',.3),(7.8,'random/wood_click',.4),(7.95,'mob/villager/haggle3',.35),(9.4,'mob/villager/no1',.35),(10.9,'mob/chicken/say1',.4,-.4),(11.2,'step/gravel1',.2),(12.2,'mob/villager/no2',.35),(12.86,'dig/stone1',.45,-.1),(13.06,'dig/stone2',.45,-.1),(13.26,'dig/stone3',.45,-.1),(13.7,'mob/chicken/say2',.3,-.3),(14.15,'mob/villager/yes1',.3,-.3),(14.4,'mob/villager/yes2',.3,.2),(14.65,'mob/villager/yes3',.3,.4),(16.55,'random/orb',.35),(18.7,'mob/villager/hit1',.25,.3),(19.45,'random/anvil_land',.1),(20.5,'step/cloth2',.3),(21.0,'mob/warden/heartbeat_1',.5),(21.55,'mob/warden/heartbeat_2',.55),(22.1,'mob/warden/heartbeat_3',.6),(22.55,'mob/warden/heartbeat_4',.65),
 (22.95,'random/explode1',.5),(23.0,'ambient/weather/thunder2',.4),(23.3,'mob/villager/hit2',.35,.3),(23.55,'mob/villager/hit3',.35,-.3),(23.6,'dig/stone4',.6),(23.8,'random/explode2',.45),(24.55,'mob/enderdragon/wings1',.4),(24.6,'dig/snow1',.6),(24.75,'dig/snow2',.6),(24.9,'dig/snow3',.6))
steps(2,4.35,6.15,.36);steps(2,17.55,18.5,.32);steps(2,25.75,26.25,.17,g=.3)
A(3,(.05,'step/ladder1',.4),(.3,'step/ladder2',.4),(.55,'step/cloth1',.35),(.85,'step/wood1',.35),(1.1,'step/wood2',.35),(2.35,'block/bell/bell_use01' if 0 else 'random/wood_click',.3),(2.9,'mob/villager/no1',.35),(3.75,'random/orb',.25),(4.45,'block/amethyst_block/chime1' if 0 else 'random/levelup',.22),(5.0,'random/orb',.2,.3),(5.7,'mob/enderdragon/wings1',.2),(6.9,'mob/villager/idle1',.2),(7.4,'mob/villager/idle2',.2),(8.0,'dig/wood1',.4),(8.95,'mob/villager/no2',.35),(10.4,'mob/villager/haggle1',.22),(11.65,'step/wood1',.35),(11.95,'block/bell/bell_use01',.35),(12.95,'block/bell/bell_use02',.35),(14.5,'mob/villager/hit1',.35,-.3),(14.6,'mob/villager/hit2',.3,.3),(15.8,'block/bell/bell_use01',.4),(16.55,'ambient/weather/thunder1',.35),(17.0,'random/explode2',.4),(18.45,'random/pop',.4),(18.65,'random/levelup',.3),(18.7,'mob/villager/yes1',.35,-.3),(18.85,'mob/villager/yes2',.35,.3),(19.9,'mob/chicken/say1',.45,-.2),(21.45,'mob/villager/yes3',.35,-.2),(21.65,'mob/villager/yes1',.35,.3),(21.95,'mob/villager/yes2',.3),(22.65,'random/pop',.25),(23.5,'random/anvil_land',.14),(24.6,'mob/villager/no1',.45,-.2),(25.62,'step/ladder1',.4),(25.85,'step/ladder2',.4),(26.1,'step/ladder3',.4),(26.35,'step/ladder4',.4),(26.65,'step/ladder1',.4),(26.95,'step/ladder2',.4),(27.25,'step/ladder3',.4))
steps(3,9.65,11.2,.36,'grass');steps(3,19.0,20.3,.17,g=.2);steps(3,20.45,21.35,.3,'grass')
MUS={1:[[0,3.95,'Am F','tense'],[3.95,11.84,'C G Am F','warm'],[11.84,16.4,'Dm E','low'],[16.4,17.62,'C','warm'],[17.62,18.72,'E','storm'],[18.72,22.42,'Am F','wonder'],[22.42,P[1].T,'Dm F E','tense']],
 2:[[0,4.3,'Am F','rise'],[4.3,9.82,'Dm Am E','tense'],[9.82,13.98,'Am E','still'],[13.98,17.4,'F G','low'],[17.4,22.9,'Dm Am E','tense'],[22.9,25.72,'Am F','storm'],[25.72,P[2].T,'E','rise']],
 3:[[0,4.4,'Am F','wonder'],[4.4,7.92,'C G','wonder'],[7.92,11.32,'Dm Am','sad'],[11.32,17.64,'F G Am','rise'],[17.64,20.44,'C G','warm'],[20.44,25.58,'F C G','warm'],[25.58,P[3].T,'E','tense']]}
BED={1:[['wind',0,99,.12]],2:[['wind',0,4.3,.4],['wind',24.0,P[2].T,.4],['wind',0,99,.08]],3:[['wind',0,7.9,.35],['wind',11.3,17.6,.3],['wind',25.6,P[3].T,.35],['wind',0,99,.08]]}
J={'title':'The Tower of Lies','key':-2,'lead':'pluck','parts':{str(n):{'music':MUS[n],'sfx':sorted(SFX[n]),'beds':BED[n]} for n in(1,2,3)}}
Path(f'projects/{SLUG}').mkdir(parents=True,exist_ok=True)
for f in(Path(f'projects/{SLUG}/story.json'),Path(__file__).with_name('story.json')):
    if f.exists() or f.is_symlink() or 1:f.write_text(json.dumps(J,indent=1))
print('story.json',{n:len(SFX[n]) for n in SFX})
