"""Fetch the few game sounds used from Mojang's own servers. usage: python3 -I sounds.py <assets.json> <out dir>"""
import json,sys,urllib.request,hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
N='block/chest/open block/chest/close1 block/chest/close2 ambient/weather/rain1 ambient/weather/rain2 ambient/weather/rain3 ambient/weather/rain4 liquid/heavy_splash liquid/splash liquid/splash2 liquid/swim1 liquid/swim10 liquid/water fire/fire fire/ignite mob/pig/say1 mob/pig/say2 mob/villager/no1 mob/villager/no2 mob/villager/yes1 mob/villager/yes2 mob/villager/idle1 mob/villager/idle2 random/pop mob/horse/leather block/bell/bell_use01 ambient/weather/thunder1 ambient/weather/thunder2'.split()
d=json.load(open(sys.argv[1]));o=Path(sys.argv[2])
def g(n):
    k=f'minecraft/sounds/{n}.ogg'
    if k not in d:return n+' MISSING'
    h=d[k]['hash'];b=urllib.request.urlopen(f'https://resources.download.minecraft.net/{h[:2]}/{h}',timeout=30).read()
    assert hashlib.sha1(b).hexdigest()==h;(o/(n.replace('/','_')+'.ogg')).write_bytes(b);return n+' ok'
print(*ThreadPoolExecutor(8).map(g,N),sep='; ')
