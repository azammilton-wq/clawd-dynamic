"""The town: a sea wall, a quay, five houses facing the sea, gardens, a second row on the hill."""
import json, random, subprocess, sys
from pathlib import Path
OUT=Path('public/mc-preview/night');WORK=Path('projects/night-chests/sets');WORK.mkdir(parents=True,exist_ok=True)
HX=[-22,-11,0,11,22]
STYLE={-22:('mangrove_planks','mangrove_log','spruce'),-11:('white_terracotta','stripped_dark_oak_log','brick'),0:('birch_planks','stripped_oak_log','warped'),11:('spruce_planks','dark_oak_log','deepslate_tile'),22:('calcite','cherry_log','cherry')}
def town(sky,sid):
    pal={'a':'air'};ops=[]
    def P(b):
        k=''.join(c if c.isalnum() else '_' for c in b)[:24]
        while pal.get(k,b)!=b:k=k[:-2]+str(len(pal))
        pal[k]=b;return k
    F=lambda a,b,k:ops.append({'op':'fill','from':list(a),'to':list(b),'block':P(k)})
    B=lambda a,k:ops.append({'op':'block','at':list(a),'block':P(k)})
    r=random.Random(11)
    # ground, sea
    B((-50,-2,-9),'water');B((-50,-3,-9),'sand')
    F((-60,-4,-8),(60,-2,14),'dirt');F((-60,-1,-8),(60,-1,-1),'stone_bricks');F((-60,-1,0),(60,-1,14),'grass_block')
    for x in range(-34,35):
        for z in range(-7,0):
            t=r.random()
            if t<.5:B((x,-1,z),r.choice(['cobblestone','andesite','cobblestone','cracked_stone_bricks','mossy_stone_bricks','gravel']))
    # sea wall
    F((-60,-4,-8),(60,0,-8),'stone_bricks')
    for x in range(-58,60,4):B((x,1,-8),'stone_brick_slab[type=bottom]' if x%8 else 'chiseled_stone_bricks')
    for x in range(-40,41):
        if r.random()<.25:B((x,0,-8),'mossy_stone_bricks')
    # hill
    for i,z in enumerate((15,16,17,18)):F((-60,-3,z),(60,i-1,z),'dirt');F((-60,i,z),(60,i,z),'grass_block')
    F((-60,-1,19),(60,2,60),'dirt');F((-60,3,19),(60,3,60),'grass_block')
    for i in range(6):F((-60,4+i,34+i*3),(60,4+i,60),'grass_block')
    # lamp posts
    for x in (-27,-16,-6,6,16,27):F((x,0,-6),(x,2,-6),'stripped_spruce_log');B((x,3,-6),'lantern')
    def house(cx,z0,y,st,main):
        wall,log,roof=st;z1=z0+6;x0,x1=cx-3,cx+3
        F((x0,y-1,z0),(x1,y-1,z1),'spruce_planks')
        ops.append({'op':'walls','from':[x0,y,z0],'to':[x1,y,z1],'block':P('cobblestone')})
        ops.append({'op':'walls','from':[x0,y+1,z0],'to':[x1,y+3,z1],'block':P(wall)})
        for x in(x0,x1):
            for z in(z0,z1):F((x,y,z),(x,y+3,z),log)
        F((cx,y,z0),(cx,y+1,z0),'a' if False else 'air')
        B((cx,y,z0),'oak_door[facing=south,half=lower,hinge=left,open=false]');B((cx,y+1,z0),'oak_door[facing=south,half=upper,hinge=left,open=false]')
        F((cx-2,y+1,z0),(cx-2,y+2,z0),'glass');F((cx+2,y+2,z0),(cx+2,y+2,z0),'glass')
        for x in(x0,x1):F((x,y+1,z0+3),(x,y+2,z0+3),'glass')
        F((cx-1,y+1,z1),(cx+1,y+2,z1),'glass')
        B((cx-1,y+2,z0-1),'wall_torch[facing=north]')
        # lit inside, so the windows glow
        B((cx-2,y+3,z0+1),'glowstone');B((cx+2,y+3,z0+1),'glowstone')
        slab={'brick':'bricks','warped':'warped_planks','deepslate_tile':'deepslate_tiles'}.get(roof,roof+'_planks')
        for k in range(3):
            for x in(x0,x1):F((x,y+4+k,z0+k),(x,y+4+k,z1-k),wall)
        for x in(x0,x1):B((x,y+7,z0+3),wall)
        for k in range(4):
            F((x0-1,y+4+k,z0-1+k),(x1+1,y+4+k,z0-1+k),f'{roof}_stairs[facing=south,half=bottom,shape=straight]')
            F((x0-1,y+4+k,z1+1-k),(x1+1,y+4+k,z1+1-k),f'{roof}_stairs[facing=north,half=bottom,shape=straight]')
        F((x0-1,y+8,z0+3),(x1+1,y+8,z0+3),slab)
    for cx in HX:house(cx,1,0,STYLE[cx],True)
    for i,cx in enumerate((-28,-17,-5,6,17,28)):house(cx,21+(i%2)*2,4,STYLE[HX[(i*2+1)%5]],False)
    # bakery: awning, chimney, hay, crate of bread
    for x in range(-14,-7):B((x,3,0),'red_wool' if x%2 else 'white_wool')
    F((-9,5,5),(-9,10,5),'bricks');B((-9,11,5),'campfire[facing=north,lit=true]')
    B((-14,0,0),'hay_block');B((-14,1,0),'hay_block') ;B((-15,0,0),'hay_block')
    # fisherman: barrels, a drying rack
    for p in((14,0,0),(15,0,0),(15,1,0),(15,0,-1)):B(p,'barrel[facing=up,open=false]')
    # Ruby: flower box and yellow flowers; Pim: leaves
    for x in(-3,-2):B((x,0,0),'dandelion')
    F((25,0,0),(26,0,0),'azalea_leaves');B((19,0,0),'flowering_azalea')
    # gardens, trees
    for x in(-16,-6,5,17):
        for z in range(8,15):
            B((x,0,z),'oak_leaves')
    def tree(x,z,y,log,lv,h=4):
        F((x-2,y+h-1,z-2),(x+2,y+h,z+2),lv);F((x-1,y+h+1,z-1),(x+1,y+h+2,z+1),lv);F((x,y,z),(x,y+h,z),log)
    tree(-16,4,0,'cherry_log','cherry_leaves',4);tree(8,12,0,'oak_log','oak_leaves',4);tree(17,5,0,'birch_log','birch_leaves',4);tree(-27,5,0,'oak_log','oak_leaves',5)
    for x,z in((-11,31),(0,30),(11,31),(23,32),(-23,32),(-34,26),(34,27)):tree(x,z,4,'spruce_log','spruce_leaves',5)
    for _ in range(240):
        x,z=r.randint(-34,34),r.randint(8,14)
        if x in(-16,-6,5,17) or -5<x<5 or abs(x-17)<2:continue
        B((x,0,z),r.choice(['short_grass','short_grass','short_grass','poppy','cornflower','oxeye_daisy']))
    items=['water_bucket','carrot','lead','bread']
    return {'schemaVersion':'1.0.0','kind':'VoxelSet','id':sid,'theme':'village','mcVersion':'any','palette':pal,'ops':ops,'sky':sky,
     'mobs':[{'id':'ruby','mob':'player','variant':'ruby','at':[0,0,-4],'facing':180,'action':'idle'},{'id':'pim','mob':'player','variant':'pim','at':[3,0,-4],'facing':180,'action':'idle'}]
      +[{'id':i,'mob':'villager','overlays':['type/'+t,'profession/'+p],'at':[x,0,-4],'facing':180,'action':'idle'} for i,t,p,x in(('baker','plains','butcher',-11),('fisher','swamp','fisherman',11),('v1','plains','librarian',-20),('v2','savanna','farmer',-18),('v3','taiga','shepherd',20))]
      +[{'id':'pig','mob':'pig','variant':'pig_temperate','at':[8,0,-4],'facing':180,'action':'idle'}],
     'props':[{'id':'t-'+i.replace('_','-'),'item':i,'at':[0,-20,40+k],'heldBy':None,'facing':0} for k,i in enumerate(items)],'characters':[],
     'cameras':[{'id':'wide','position':[14,6,-22],'lookAt':[-3,2,3],'fov':50}]}
if __name__=='__main__':
    for sid,sky in {'day':{'preset':'day','fogNear':45,'fogFar':110},'night':{'preset':'night','fogNear':35,'fogFar':95},'dusk':{'preset':'sunset','fogNear':45,'fogFar':110}}.items():
        f=WORK/f'{sid}.voxel.json';f.write_text(json.dumps(town(sky,sid)))
        r=subprocess.run(['node','src/director/mc.ts','mc-stage',str(f),'--out',str(OUT/sid)],capture_output=True,text=True);print(r.stdout[-700:],r.stderr[-800:])
        if r.returncode:sys.exit(1)
        (OUT/sid/'backdrop.json').write_text(json.dumps({'sea':{'y':-2,'depth':14,'coast':{'axis':'z','sign':-1,'at':-8}},'mountains':26,'trees':.4}))
