import numpy as np, traffic as t, banks as b
r = np.random.default_rng(0); p = t.chances(np.exp(r.normal(0, 1.7, (50, 896))), 16); assert abs(p.sum(1) - 16).max() < .01 and p.max() <= 1
h, top, rank = t.v4_flash(1.55); assert abs(h/19.2 - 1) < .1 and abs(top/.313 - 1) < .1 and abs(rank/2.15 - 1) < .15      # one setting, three measurements
assert abs(t.v4_flash(1.55, 32, True)[2]/1.22 - 1) < .1
L = t.Layer(np.random.default_rng(1), 896, 16, 1.5, 24, 36, 1e-7, 1e-9, 800); k, d, c = L.step(100, 8); assert abs(k.sum() - c.sum()) < 1e-6*c.sum() and all(len(set(w)) == len(w) for w in L.where)
assert t.layer_time(896, 16, 1.55, 24, 36, 0, 1e-9, 100, 8, layers=3)[0] >= 100*8*16/24*1e-9; assert .75 < b.read(8, 4) < b.read(8) < 1
print('ok')
