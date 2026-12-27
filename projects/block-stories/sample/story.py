"""A small worked example of every tool in kit.py. Run from the engine folder: python3 <repo>/projects/block-stories/sample/story.py"""
import sys;sys.path.insert(0,'/home/user/clawd-dynamic/projects/block-stories/kit')
from kit import *
SLUG='sample';CAST=['ruby','guard','zed','s1','s2','hen']
def base(id,preset):
    w=World(id,preset);w.fill((-40,-6,-30),(40,-2,40),'dirt').fill((-40,-1,-30),(40,-1,40),'grass_block');w.house(0,4).house(-12,5,wall='white_terracotta',log='dark_oak_log',roof='brick').tree(9,8).lamp(-5,0).lamp(5,0)
    for _ in range(60):w.block((w.r.randint(-30,30),0,w.r.randint(-20,2)),w.r.choice(['short_grass','short_grass','poppy','oxeye_daisy']))
    for x in range(-14,15):w.block((x,-1,-1),'dirt_path')
    w.mob('ruby','player','ruby').villager('guard','plains','weaponsmith').mob('zed','zombie').mob('s1','sheep').mob('s2','sheep').mob('hen','chicken',"chicken_temperate");w.items=['carrot'];w.backdrop={'mountains':26,'trees':.4};return w
tower=World('tower');tower.walls((-2,0,-2),(2,40,2),'stone_bricks')
for y in range(3,41,4):tower.fill((-3,y,-3),(3,y,3),'chiseled_stone_bricks')
W=[base('day','day'),base('night','night'),tower]
p=Part(SLUG,1);a,b=p.w('at'),p.w('years')
s=p.shot('1a',0,3,'day').cam((0,(4,2.2,-9),(0,1.4,0),50),(3,(2.5,1.9,-7),(0,1.3,0),48)).mob('ruby',(0,(0,0,-2),180),(3,(0,0,-2),180)).act('ruby','wave',.6).mob('s1',(0,(2,0,-1),200),(3,(1.2,0,-2.4),160)).mob('s2',(0,(-2.4,0,-.6),180),(3,(-2.4,0,-.6),180)).mob('hen',(0,(-1.2,0,-3),120),(3,(-1.2,0,-3),120)).item('carrot',[(.5,(1,.3,-3)),(1.5,(1,1.2,-3))],size=.7)
s=p.shot('1b',3,6,'day').cam((3,(-14,5,-24),(4,9,8),58),(6,(-15,6,-26),(4,12,8),60)).mover('tower',[(3,(10,-41,10)),(5.5,(10,-8,10))]).shake(3.2,.08,60)
s=p.shot('1c',6,9,'night').cam((6,(-3,1.8,-6.5),(.5,1.2,1),50),(9,(-2.4,1.7,-5.6),(.5,1.2,1),48)).mob('zed',(6,(.4,0,-3),(0,0,3)),(8,(.4,0,2.2),(0,0,4))).mob('guard',(6,(3,0,-1),(.5,0,2)),(9,(3,0,-1),(.5,0,2))).snow(.8)
s=p.shot('1d',9,p.T,'day',8).cam((9,(-4,2.6,-10),(0,1.4,0),52),(p.T,(4,2.2,-9),(0,1.4,0),50)).mob('ruby',(9,(0,0,-2),180),(p.T,(0,0,-2),180)).mob('s1',(9,(3,0,0),200),(p.T,(2,0,-1),200)).mob('s2',(9,(-2.4,0,-.6),180),(p.T,(-2.4,0,-.6),180)).mob('hen',(9,(-1.2,0,-3),120),(p.T,(-1.2,0,-3),120))
run(SLUG,W,[p],CAST)
