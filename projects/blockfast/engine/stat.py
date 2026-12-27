import json,sys,struct,collections,os
for p in sys.argv[1:]:
    D=os.path.dirname(os.path.dirname(p)); L=json.load(open(p))
    for d in L:
        tri=0;c=collections.Counter();bl=collections.Counter()
        for it in d['items']:
            ms=[d['mats'][i] for i in it['mat']]; n=it.get('n',1)
            if it.get('g'): nv,ni=struct.unpack('II',open(f"{D}/blob/{it['g']}",'rb').read(8)); tri+=ni//3*n
            m=ms[0]; c[(it['k'],m['type'],'T' if m['transparent'] else 'O','at' if m['alphaTest'] else '',n>1)]+=1; bl[m['blend']]+=1
        print(p[-22:],d['shot'],'tris',tri,'items',len(d['items']),'mats',len(d['mats']),'op',d['opacity'],'fl',d['flash'],'storm',round(d['storm'],2),'water',d['water'],d['wave'],'unk',d['unknown'],'blend',dict(bl),[l['t'] for l in d['lights']].count('point'));print('   ',dict(c))
