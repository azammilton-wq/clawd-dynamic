import math, circuit as c, array_model as M, bank as B
for n in (256, 512, 1024):
    f = (c.VDD - c.VBLP)*c.CS/(c.CS + c.C_BL*n + c.C_SA)*1e3; assert abs(c.run(n)['sig']/f - 1) < .03      # charge sharing
    e = (c.C_BL*n + c.C_SA + c.CS)*c.VDD*c.VBLP; assert .7 < c.run(n)['fj']/e < 1.35                        # restore energy
assert not c.run(512, v0=.65*c.VDD, offset=.06)['ok'] and c.run(512, v0=0.)['ok']
for p, d in (('1y', .215), ('1z', .241)): assert abs(M.density(p, 688, 1024, 8, 65536, tsv=0)/d - 1) < .06
w, h = B.size(); assert w < 980 and h < 615 and B.fits() < 392; assert B.speed()[0] > 5*1.3 and B.BANKS*2**24 > 10e9
print('ok')
