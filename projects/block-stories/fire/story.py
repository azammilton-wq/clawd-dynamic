"""The Last Fire: three reels. Run from the engine folder: python3 <repo>/projects/block-stories/fire/story.py"""
import os,sys;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from worlds import *
lakeN,HN=lake('lake-n','night');lakeG,_=lake('lake-g','sunset',green=True);lakeL,_=lake('lake-l','night',lit=True)
W=[town('town','night'),town('town-g','day',green=True),lakeN,lakeG,lakeL,ship(),cage(),icicles(),one('ember','shroomlight'),one('scarf','blue_wool')]
p=Part(SLUG,1)
TEST=1
s=p.shot('t1',0,2,'town').cam((0,(.5,2.1,-3.6),(.5,1.25,3.1),46),(2,(.5,2.0,-3.2),(.5,1.3,3.1),45)).mob('ruby',(0,(.5,0,3.3),180)).look(**HALL);blaze(s)
s=p.shot('t2',2,4,'town').cam((2,(-6,7,-30),(0,3,0),55),(4,(-8,9,-34),(0,3,0),55)).look(**NIGHT).snow(.8);blaze(s)
s=p.shot('t3',4,6,'lake-n').cam((4,(6,3,-34),(0,12,24),58),(6,(5,3,-32),(0,12,24),58)).look(**NIGHT).mover('ship',[(4,(-13,0,-8),25)],roll=[(4,14)],pitch=[(4,-6)]).mover('ship',[(4,(16,-1,4),200)],roll=[(4,-20)])
s=p.shot('t4',6,8,'lake-n').cam((6,(3,1.6,19),(0,1.2,24),50),(8,(2.8,1.6,19),(0,1.2,24),50)).look(**NIGHT).mob('kid',(6,(.5,0,22.8),0,{'scale':.72})).mob('ruby0',(6,(2.2,0,21.8),(0,0,24)));lantern(s,[(6,(1.6,.7,22.2))],[(6,1)])
s=p.shot('t5',8,10,'lake-g').cam((8,(6,3,-34),(0,12,24),58),(10,(5,3,-32),(0,12,24),58)).water((8,-.4))
s=p.shot('t6',10,12,'town-g').cam((10,(-6,7,-30),(0,3,0),55),(12,(-8,9,-34),(0,3,0),55))
s=p.shot('t7',12,14,'lake-l').cam((12,(6,3,-34),(0,16,24),62),(14,(5,3,-32),(0,16,24),62)).look(**NIGHT)
s=p.shot('t8',14,p.T,'town').cam((14,(0.5,1.6,2),(.5,1,-7),50),(p.T,(0.5,1.6,2),(.5,1,-7),50)).look(**HALL).mob('kid',(14,(.5,0,-8.5),0,{'scale':.72})).set(doors=[{'at':[0,0,-7],'hinge':'-x','opens':'+z','open':[[0,0],[20,1]]}]);blaze(s)
run(SLUG,W,[p],CAST)
