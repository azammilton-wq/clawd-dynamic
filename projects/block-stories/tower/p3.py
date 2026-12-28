from base import *
p=Part(SLUG,3);w=p.w;T=p.T
FL=9;TOP=FL*H+1;F0=((1.7,TOP+3.5,-.7),(.4,TOP+.35,-4.9),62);Y0=TOP-1.0
NB=dict(fogNear=80,fogFar=300,haze=.0006,exposure=1.25)
# 1 she reaches the top
s=p.shot('3a',0,2.32,'night').cam((0,*F0),(2.32,(1.4,TOP+2.9,.3),(.42,TOP+.95,-4.7),56)).look(**NB).light((1.6,TOP+2.6,-1.6),2.2,7,'#ffd9a0');tw(s,(0,FL),set='ts')
s.mob('ruby',(0,(.5,Y0,-3.5),0),(.75,(.5,TOP,-3.5),0),(1.15,(.5,TOP,-2.9),0)).act('ruby','climb',-.4,len=30,every=4,height=1.4,target=[.5,TOP,-3.0]).act('ruby','lookCam',1.2,target=[-1.5,TOP+1.6,2],len=14).act('ruby','lookCam',1.8,target=[2.5,TOP+1.4,2],len=30)
# 2 what the mayor never wanted
s=p.shot('3b',2.32,3.55,'night').cam((2.32,(.0,1.3,-6.4),(.9,1.95,-9.8),50),(3.55,(.15,1.2,-6.8),(.9,1.9,-9.8),46)).look(sunDir=[-.4,.6,.6],exposure=1.25).light((.5,1.35,-8.2),2.2,4,'#ffd9a0');boss(s,(2.32,(1.0,0,-10.0),5)).act('mayor','lookCam',2.35,target=[.6,8,-5],len=60,ein=1).act('mayor','headGrab',2.85,len=40)
s=p.shot('3c',3.55,4.4,'night').cam((3.55,(1.2,TOP+1.75,-.2),(.45,TOP+1.55,-3),44),(4.4,(1.0,TOP+1.7,-.6),(.45,TOP+1.6,-3),42)).look(**NB).light((1.4,TOP+2.2,-1.2),2.2,6,'#ffd9a0');tw(s,(3.55,FL),set='ts');s.mob('ruby',(3.55,(.5,TOP,-2.9),0)).act('ruby','doubleTake',3.75).act('ruby','lookUp',3.6,len=6)
# 3 lights past the hills
s=p.shot('3d',4.4,5.66,'vista').cam((4.4,(.2,TOP+6.4,-3.4),(-.1,TOP-1.9,16),50),(5.66,(.0,TOP+6.2,-2.2),(-.2,TOP-1.7,18),46)).look(fogNear=120,fogFar=380,haze=.0005,exposure=1.35).light((1.5,TOP+2.5,.5),1.6,6,'#ffd9a0');tw(s,(4.4,FL),set='tv');s.mob('ruby',(4.4,(1.2,TOP,2.6),0)).act('ruby','point',4.55,target=[-1.5,TOP-6,30],len=50)
s=p.shot('3e',5.66,7.92,'vista').cam((5.66,(-1,TOP+3,10),(-.5,6,80),54),(7.92,(0,19,51),(0,3,90),56)).look(fogNear=120,fogFar=380,haze=.0005,exposure=1.35)
s.mob('o1',(5.66,(-2,0,70),-90),(7.92,(2.5,0,70),-90)).mob('o2',(5.66,(3,0,81),180),(7.92,(1,0,75),180))
for x,z in((-10,72),(10,72),(0,80),(-5,84),(15,84)):s.light((x,3,z),3,9,'#ffb860')
# 4 what he had told them
ES={'at':[-.9,0,-1.5],'facing':180,'text':'NOBODY\nOUT THERE','w':2.0,'h':1.05,'post':1.0,'lean':-3}
s=p.shot('3f',7.92,9.62,'edge').cam((7.92,(.0,1.6,-9.0),(-.15,2.1,0),52),(9.62,(-.05,1.6,-8.4),(-.15,2.1,0),50));boss(s,(7.92,(.95,0,-1.9),185)).light((.3,1.7,-5.2),1.6,6,'#fff0d8').act('mayor','lookCam',7.95,target=[0,1.6,-8.5],len=26,ein=1).act('mayor','headShake',8.9,len=26,amt=15).act('mayor','shrug',8.5);s.set(signs=[ES])
s.mob('pim',(7.92,(-1.4,0,-5),0,{'scale':.75})).mob('baker',(7.92,(1.7,0,-5),10))
s=p.shot('3g',9.62,11.32,'edge').cam((9.62,(1.5,1.3,-12.6),(.2,1.9,-3),52),(11.32,(1.4,1.3,-12.9),(.2,1.85,-3),52));s.set(signs=[ES]);boss(s,(9.62,(.95,0,-1.7),180)).act('mayor','armsCrossed',9.7,len=60)
for m,x,z in(('baker',1.7,-5),('pim',.6,-5.3),('fisher',-.5,-4.6)):k=SC=({'scale':.75} if m=='pim' else {});s.mob(m,(9.62,(x,0,z),180,k),(11.32,(x,0,z-3.4),180,k)).act(m,'headDrop',10.0,len=50)
# 5 she shouts the truth
def shout(s,t,n=1):
    s.act('ruby','pose',t,joints={'r_arm':[-1.75,-.5,0],'l_arm':[-1.75,.5,0],'r_elbow':-1.0,'l_elbow':-1.0},len=26,ein=5)
s=p.shot('3h',11.32,13.46,'night').cam((11.32,(3.9,TOP+.2,-8.4),(.55,TOP+1.35,-3.0),50),(13.46,(3.5,TOP+.2,-7.6),(.5,TOP+1.35,-3.1),46)).look(sunDir=[-.4,.5,-.7],**NB).light((2,TOP+1.6,-6.2),2.4,6,'#ffd9a0');tw(s,(11.32,FL),set='ts')
s.mob('ruby',(11.32,(.5,TOP,-1.6),180),(11.65,(.5,TOP,-3.0),180),(11.8,(.5,TOP,-3.0),180,{'tilt':[8,0]}),(12.6,(.5,TOP,-3.0),180,{'tilt':[15,0]}));shout(s,11.95);shout(s,12.95)
d=w('drops')
s=p.shot('3i',13.46,15.5,'night').cam((13.46,(3.2,.9,-18.6),(.5,6.2,-3),62),(15.5,(2.7,.9,-17.6),(.5,5.6,-3),62)).look(exposure=1.25,sunDir=[-.5,.5,-.6]).light((1,3,-13),2,8,'#ffd9a0');tw(s,(13.46,FL),('grow',d+.05,FL,FL-1,.3),set='ts',amp=.16)
for m,x,z,k in(('baker',-1.3,-10.3,1),('fisher',2.6,-10.6,1),('v1',3.9,-8.6,1),('pim',.4,-9.2,.75)):s.mob(m,(13.46,(x,0,z),0,{'scale':k}));(m[0]!='v') and s.act(m,'lookCam',13.5,target=[.5,20,-3],len=16);s.act(m,'panicJump',d+.2+.05*k,len=26)
s=p.shot('3j',15.5,16.36,'night').cam((15.5,(.2,TOP+1.9,-6.3),(2.2,TOP+1.5,-3),46),(16.36,(.4,TOP+1.8,-5.9),(2.2,TOP+1.5,-3),44)).look(sunDir=[-.4,.5,-.7],**NB).light((1.4,TOP+1.7,-5),2.2,5,'#ffd9a0');tw(s,(15.5,FL),set='ts');s.mob('ruby',(15.5,(2.3,TOP,-2.75),180,{'tilt':[14,0]}));shout(s,15.75)
d=w('drops',2);A,B=14,4
s=p.shot('3k',16.36,17.64,'night').cam((16.36,(3,7,-48),(0,27,0),62),(17.64,(2.6,6,-45),(0,22,0),62)).look(fogNear=120,fogFar=420,haze=.0003,shafts=.0005,sunDir=[-.5,.6,-.55],exposure=1.35);tw(s,(16.36,A),('grow',d,A,B,.62),set='ts',amp=.25)
s.mob('ruby',(16.36,(2.2,A*H+1,-2.6),180),(d,(2.2,A*H+1,-2.6),180),(d+.434,(2.2,(B-.25)*H+1,-2.6),180),(d+.62,(2.2,(B+.05)*H+1,-2.6),180)).act('ruby','armsUp',d,len=40)
# 6 morning: no tower, no mayor
s=p.shot('3l',17.64,19.0,'dusk',6).cam((17.64,(3.0,1.5,-15.5),(.4,2.3,-3),56),(19.0,(2.4,1.5,-14.6),(.4,2.0,-3),54)).look(sunDir=[-.6,.42,-.55]);tw(s,(17.64,-.2),(18.0,-.35),(18.5,-2.3),set='ts',ease='inOut');fx(p,18.1,'dig/gravel1',.4);fx(p,18.3,'dig/stone2',.5)
for i,(m,x,z,f,k) in enumerate((('ruby',1.6,-9.6,175,1),('pim',-.2,-9.2,190,.75),('baker',-1.7,-8.2,200,1),('fisher',3.0,-8.0,160,1))):s.mob(m,(17.64,(x,0,z),(.5,0,-3),{'scale':k}),(18.4,(x,0,z),(.5,0,-3),{'scale':k}),(18.6,(x,0,z),f,{'scale':k})).act(m,'armsUp',18.62+.05*i,len=30)
s.act('v1','bounce',18.5).mob('v1',(17.64,(.6,0,-6.4),180)).d.setdefault('bursts',[]).append({'f':s.f(18.35),'at':[.5,.2,-3],'colors':DUST,'n':40,'speed':1.6,'size':.35})
s=p.shot('3m',19.0,20.44,'dusk').cam((19.0,(1.9,.75,-9.7),(.1,1.05,-17),50),(20.44,(1.7,.7,-10.2),(.05,1.05,-17),46)).look(sunDir=[-.6,.42,.55]);s.mover('hat',[(19.0,(.75,.06,-12.6),0)]);s.n['movers'][-1]['scale']=[[0,.09]];s.n['movers'][-1]['roll']=[[0,14]]
s.mob('mayor',(19.0,(.5,0,-19),180,{'gait':'run'}),(20.44,(.3,0,-29),180,{'gait':'run'})).mob('hen',(19.0,(-.9,0,-12.2),-70),(19.8,(-.2,0,-12.4),-90)).act('hen','doubleTake',19.9)
# 7 the friendly town
s=p.shot('3n',20.44,21.4,'edge').cam((20.44,(1.2,9.9,14.6),(1.9,10.2,21.5),54),(21.4,(-.9,9.9,14.6),(-.5,10.2,21.5),54),ease='linear')
for m,x,k in(('ruby',2.4,1),('pim',3.6,.75),('baker',4.8,1),('fisher',6,1),('v1',7.2,1)):s.mob(m,(20.44,(x,9,21.5),90,{'scale':k}),(21.4,(x-2.9,9,21.5),90,{'scale':k}))
s.act('ruby','wave',20.7,len=30)
s=p.shot('3o',21.4,22.62,'bday').cam((21.4,(-1.4,1.7,-17.6),(1.05,1.8,-10),54),(22.62,(-1.1,1.6,-17.0),(1.05,1.85,-10),53)).look(fogNear=70);tw(s,(21.4,30),set='tc')
s.mob('ruby',(21.4,(1.6,0,-12.2),75)).mob('pim',(21.4,(2.0,0,-10.4),95,{'scale':.75})).act('ruby','wave',21.5,len=30).act('pim','wave',21.65,len=30)
for i,(m,x,z) in enumerate((('o1',-.3,-11.6),('o2',.1,-9.4),('o3',-1.3,-10.2))):s.mob(m,(21.4,(x,0,z),-135));s.act(m,'bounce',21.5+.12*i,len=30)
s=p.shot('3p',22.62,24.12,'bday').cam((22.62,(4.4,1.1,-21),(.5,5,-3),60),(24.12,(4.0,1.1,-20),(.5,24,-3),66)).look(fogNear=120,fogFar=420,haze=.0006);tw(s,(22.62,30),set='tc');s.mob('ruby',(22.62,(1.5,0,-13.4),0)).act('ruby','lookUp',23.2,len=50).mob('o1',(22.62,(3.2,0,-11),0)).mob('pim',(22.62,(.1,0,-12.4),0,{'scale':.75})).act('pim','lookUp',23.3,len=50)
s=p.shot('3q',24.12,25.58,'bday').cam((24.12,(.2,1.5,-15.0),(.85,2.0,-6),50),(25.58,(.3,1.45,-14.3),(.85,1.95,-6),49));tw(s,(24.12,30),set='tc');s.set(signs=[{'at':[-.2,0,-6.8],'facing':180,'text':'DO NOT\nCLIMB','w':1.7,'h':1.0,'post':1.0,'lean':3}]);boss(s,(24.12,(1.75,0,-7.0),190),id='mayor2').act('mayor2','armsCrossed',24.15,len=60,ein=1).act('mayor2','headShake',24.55,len=26,amt=28)
# 8 so Ruby climbs it
s=p.shot('3r',25.58,26.52,'bnight').cam((25.58,(3.6,1.2,-9.6),(.6,2.6,-3.6),54),(26.52,(3.4,1.6,-9.0),(.5,4.6,-3.6),54)).look(sunDir=[-.5,.5,-.6],exposure=1.3).light((2.2,3.4,-6.4),2.4,6,'#ffd9a0');tw(s,(25.58,30),set='tc');climb(s,'ruby',(25.58,.7),(26.52,3.6));s.act('ruby','lookCam',25.75,target=[3.6,1.6,-9.6],len=10)
s=p.shot('3s',26.52,T,'night').cam((26.52,(1.9,TOP+3.9,-.3),(.4,TOP+.1,-4.9),62),(T,*F0)).look(**NB).light((1.6,TOP+2.6,-1.6),2.2,7,'#ffd9a0');tw(s,(26.52,FL),set='ts');N=s.end
s.mob('ruby',(26.52,(.5,Y0-1.25,-3.5),0),(T,(.5,Y0,-3.5),0));s.d['acts']['ruby']=[{'f':N-36,'kind':'climb','len':80,'every':4,'height':1.4*80/30,'target':[.5,TOP,-3.0]}]
