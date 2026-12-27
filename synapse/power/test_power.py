"""Heat balance, a hand calculation, grid size, and the supply solver against ngspice."""
from heat import *
import supply as U
p = load('long'); assert abs(sum(p[k] for k in ('rows', 'other', 'd1', 'd2')) - 807/4) < 2                 # one die's share of 856 W without links
s, *q = cell(p); t = s.solve(*q); assert abs(((t[-1].ravel() - WATER)*s.top[-t[-1].size:]).sum()/s.q.sum() - 1) < 1e-9
z, *q = cell(p, n=20); u = z.solve(*q); f = sum(p.values())/400                               # flat heat: hand sum of the layers above DRAM 2
hand = WATER + f*(PLATE + .225/.11); assert abs(u[3].mean() - hand) < .05, (u[3].mean(), hand)      # measured from the middle of DRAM 2's lower half
assert abs(peak(p, n=80)['dram1'] - peak(p)['dram1']) < .3
for r in (1e-8, 1e-7): a, b = U.dip(100, 500, r, 6e-6)[0], U.spice(100, 500, r, 6e-6); assert abs(a/b - 1) < .01, (a, b)
assert -U.dip(U.STATIC_W/U.V, U.current(.5), 2e-7, U.caps('plus metal sandwich, 300 mm2'))[0]*1e3 < U.SPARE_MV
b, n = U.parts()['bumps on the die, needed for 0.7 V and ground']; assert n < b; a, m = U.parts()['layer 2 supply: A needed, A allowed by its vias']; assert a < m
print('ok')
