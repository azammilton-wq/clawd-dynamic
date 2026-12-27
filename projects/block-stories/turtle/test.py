p=Part(SLUG,1);S=pose(SLEEP);A=pose(AWAKE);T=p.T
def q(i,env,P,pos,look,fov,town='isle'):
    a=T*i/8;b=T*(i+1)/8;s=p.shot(f't{i}',a,b,env).cam((a,pos,look,fov)).water((a,SEA));turtle(s,P,town);s.look(fogNear=150,fogFar=520,haze=.0004,shafts=.0006);return s

q(0,'sea',S,(0,96,-138),(0,0,-30),54)
q(1,'sea',S,(48,80,-116),(0,-2,-26),58)
q(2,'sea',A,(0,9,-110),(0,4,-50),45)
q(3,'sea',pose(AWAKE,lid=.3),(24,8,-90),(4,8,-58),50)
q(4,'sea',A,(-100,22,-90),(0,0,-24),62)
q(5,'sea',pose(AWAKE,lid=1),(10,20,-90),(2,10,-50),50)
q(6,'sea',pose(AWAKE,lid=0),(-14,3,-100),(0,6,-50),50)
q(7,'sea',S,(34,-8,-120),(0,-2,-26),62)
run(SLUG,W,[p],CAST)
