"""The Zombie Who Knocks. Run from the engine folder: python3 <repo>/projects/block-stories/knock/story.py"""
import sys;from pathlib import Path;sys.path.insert(0,str(Path(__file__).parent))
from worlds import *
SLUG='knock'
N,DAWN,DAY=home('home','night'),home('home-dawn','sunset'),home('home-day','day')
W=[N,DAWN,DAY]
def pose(s,who,t0,t1=None,r=None,l=None,head=None,ein=8,eout=8,**k):
    """hold arms / head: r, l = [x (-1.57 level ahead, 0 hanging), y, z]"""
    j={}
    if r:j['r_arm']=r
    if l:j['l_arm']=l
    if head:j['head']=head
    s.act(who,'pose',t0,joints=j,ein=ein,eout=eout,len=round(((t1 or s.t1+2)-t0)*30),**k);return s
def zombie(s,flower=True):
    """he always carries the flower in his right hand"""
    s.d.setdefault('held',{})['zed']=[{'f':0,'item':held('zed','poppy') if flower else None}];return s
def hold(s,who,item,t=0,off=None):
    s.d.setdefault('held',{}).setdefault(who,[]).append({'f':max(0,s.f(t)) if t else 0,'item':held(who,item) if item not in('torch',None) else item})
    if off:s.d['held'][who].append({'f':s.f(off),'item':None})
    return s
RAIN=dict(k0=.32,rain=.75)
NIGHT=dict(exposure=1.25,sat=1.1)
DOOR=(.2,1.5,4.02)
def door(s,*k,at=(0,0,4)):s.set(doors=[{'at':list(at),'hinge':'-x','opens':'+z','open':[[s.f(t),v] for t,v in k]}]);return s
def porch(s,i=5):return zombie(s).light((2.2,2.3,2.6),i,5,'#ffb060').look(**NIGHT)
# ================================================================= part 1
p=Part(SLUG,1);w=p.w
A=((3.55,1.62,3.55),(.62,1.38,3.1),50)          # the first picture: along the wall, his face in the lamp light
s=porch(p.shot('1a',0,1.47,'home')).storm(**RAIN).cam((0,*A),(1.47,(3.0,1.6,3.5),(.6,1.42,3.12),48)).mob('zed',(0,(.5,0,3.02),0,{'look':[.3,1.7,4.2]}),(1.47,(.5,0,3.12),0,{'look':[.3,1.5,4.2]})).act('zed','reach',-1,target=[.25,1.72,3.95],side='l',len=200)
s=porch(p.shot('1b',1.47,2.66,'home'),3).storm(**RAIN).cam((1.47,(4.6,2.3,-6.4),(.7,2.5,4),52),(2.66,(4.2,2.1,-5.4),(.6,2.3,4),50)).mob('zed',(0,(.5,0,3.12),0)).act('zed','reach',0,target=[.25,1.72,3.95],side='l',len=200)
s=porch(p.shot('1c',2.66,4.6,'home')).storm(**RAIN).cam((2.66,(2.35,1.95,3.25),(.45,1.5,3.65),46),(3.4,(2.3,1.9,3.2),(.45,1.5,3.6),45),(4.6,(2.3,1.75,3.25),(.5,1.45,3.2),46)).mob('zed',(0,(.5,0,3.12),0)).act('zed','knock',w('three')+.02,target=list(DOOR),side='l',n=3,every=8).act('zed','headDrop',w('waits.')-.1,len=60,amt=.5).shake(w('three')+.02,.02,5)
s=porch(p.shot('1d',4.6,5.72,'home')).storm(**RAIN).cam((4.6,(1.9,1.0,3.05),(.5,1.5,3.3),50),(5.72,(1.8,1.15,3.05),(.5,1.52,3.3),47)).mob('zed',(0,(.5,0,3.12),0,{'look':[.4,1.3,4.2]})).act('zed','reach',w('never')-.05,target=[.35,1.35,3.99],side='l',len=16)
s=porch(p.shot('1e',5.72,7.3,'home')).storm(**RAIN).cam((5.72,(4.0,.75,1.2),(.7,.95,3.0),46),(7.3,(3.6,.8,1.4),(.7,.95,3.0),44)).mob('zed',(5.72,(.5,0,3.0),-60,{'look':[2.2,1.2,2.2]}),(6.2,(.5,0,3.0),-60,{'look':[1.5,.3,2.4]})).mob('hen',(5.72,(3.0,0,1.6),(1.5,0,2.4)),(6.35,(1.55,0,2.4),(.6,0,3))).act('zed','nod',6.5)
F=((3.2,2.0,-1.6),(.4,1.75,4),50);F2=((2.7,1.9,-1.0),(.45,1.65,4),49)
s=porch(p.shot('1f',7.3,9.15,'home'),4).storm(.45,rain=1).cam((7.3,*F),(9.15,*F2)).mob('zed',(0,(.5,0,2.95),-20,{'look':[.8,.9,1]})).act('zed','sigh',7.7)
s=zombie(p.shot('1g',9.15,10.33,'home-dawn',20)).storm(.12,rain=.25).cam((9.15,*F2),(10.33,(2.5,1.85,-.7),(.45,1.6,4),49)).mob('zed',(0,(.5,0,2.95),-20,{'look':[.8,.9,1]}),(9.8,(.5,0,2.95),-20,{'look':[-6,4,-20]})).look(exposure=1.15)
s=zombie(p.shot('1h',10.33,12.35,'home-dawn')).cam((10.33,(1.6,1.5,2.4),(.5,1.5,-6),50),(12.35,(1.4,2.3,2.8),(.5,1.9,-8),50)).mob('zed',(10.33,(.6,0,-1.2),180),(12.4,(.4,0,-6.6),180)).look(sunDir=[.18,.16,-1],haze=.006,shafts=.012,exposure=1.05)
s=p.shot('1i',12.35,14.3,'home-day').cam((12.35,(-3.4,1.9,-3.0),(-.6,1.35,1.6),52),(14.3,(-2.8,1.8,-2.6),(-.5,1.35,1.6),50)).mob('ruby',(0,(.5,0,2.6),(-1.5,0,.6))).mob('v1',(12.35,(-1.5,0,.4),(.5,0,2.4)),(13.2,(-1.0,0,.9),(.5,0,2.4))).mob('v2',(12.35,(1.6,0,.0),(.5,0,2.4)),(13.4,(1.4,0,.5),(.5,0,2.4))).act('v1','nod',12.7).act('v2','headShake',12.9,n=4,len=24).act('ruby','armsCrossed',12.7,len=60).act('ruby','headShake',13.35,n=3,len=20)
s=hold(p.shot('1j',14.3,16.3,'home-day'),'g1','iron_sword').cam((14.3,(1.5,1.0,-3.4),(.2,1.55,.2),46),(16.3,(1.2,1.1,-2.9),(.2,1.55,.2),43)).mob('g1',(14.3,(.1,0,.6),180),(14.75,(.1,0,-.2),190)).mob('ruby',(0,(1.35,0,2.3),(.1,0,-1))).act('g1','swing',15.15).act('g1','nod',15.75).act('ruby','headGrab',15.3,len=30)
s=porch(p.shot('1k',16.3,18.1,'home')).storm(**RAIN).cam((16.3,(-.9,1.95,7.4),(-1.0,1.35,3.4),46),(18.1,(-1.0,1.85,6.7),(-.9,1.35,3.4),44)).mob('ruby',(16.3,(-1.55,0,5.5),180,{'look':[.3,1.5,3]})).mob('zed',(0,(-1.0,0,2.4),180))
s=porch(p.shot('1l',18.1,19.45,'home')).storm(**RAIN).cam((18.1,(-.9,1.6,1.9),(-1.5,1.55,5),36),(19.45,(-1.05,1.6,2.4),(-1.5,1.55,5),34)).mob('ruby',(18.1,(-1.5,0,5.45),180,{'look':[.3,1.5,2]}),(18.8,(-1.5,0,5.3),180,{'look':[.6,.9,2]})).act('ruby','doubleTake',w('noticed'),side='l')
s=porch(p.shot('1m',19.45,20.95,'home')).storm(**RAIN).cam((19.45,(-.9,1.0,1.3),(.1,.85,2.9),40),(20.95,(-.55,1.0,1.7),(.1,.95,2.9),36)).mob('zed',(0,(.5,0,3.0),150,{'look':[-.6,.6,2]}))
s=p.shot('1n',20.95,22.75,'home').storm(**RAIN).look(**NIGHT).light((1.9,2,5.6),4,5).cam((20.95,(2.3,1.55,6.6),(.2,1.3,4.6),48),(22.75,(1.9,1.5,6.0),(.2,1.35,4.5),45)).mob('ruby',(20.95,(.6,0,6.4),180),(21.55,(.5,0,5.05),180)).act('ruby','reach',w('hand')-.05,target=[.25,1.3,4.2],side='r',len=90)
s=p.shot('1o',22.75,23.6,'home').storm(**RAIN).look(**NIGHT).light((1.6,2,5.0),4,5).cam((22.75,(-.95,1.55,4.75),(.5,1.5,5.05),46),(23.6,(-.8,1.55,4.75),(.5,1.5,5.05),44)).mob('ruby',(0,(.5,0,5.05),165,{'look':[-.4,1.5,4.3]})).act('ruby','reach',22.7,target=[.35,1.3,4.2],side='l',len=90)
s=porch(p.shot('1p',23.6,p.T,'home')).storm(**RAIN).cam((23.6,(4.6,1.8,2.2),(.6,1.4,2.4),50),(p.T,*A)).mob('zed',(23.6,(.55,0,1.7),0,{'look':[.3,1.7,4.2]}),(24.2,(.5,0,3.02),0,{'look':[.3,1.7,4.2]})).act('zed','reach',24.5,target=[.25,1.72,3.95],side='l',len=200)
P=[p]
run(SLUG,W,P,CAST)
