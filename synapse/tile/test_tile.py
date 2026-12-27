"""The row gives exact sums on random and extreme numbers (needs iverilog); the power bill adds up to the meter; the die fits."""
import tempfile
from tile import *
from gates import run, codes, blocks
r = np.random.default_rng(1); a = r.standard_t(3, (32, 256)); w = r.standard_t(3, (2, 256)); w = np.clip(w, -31, 31); w[0, ::32] = -31.7; w[1, 1::32] = 31.7; a[3] = 9; a[4] = -9          # hits the largest negative and positive codes
q = np.maximum(blocks(w, 32, 8)[0], -119); assert (codes(w, 'hi')[1]*16 + codes(w, 'lo')[1] == q).all() and q.min() == -119
with tempfile.TemporaryDirectory() as t:
    for k in ('fp4', 'hi', 'lo'):
        for row in (0, 1):
            for T in (8, 32): assert run(None, t, 'x', a, w, k, 64, T=T, B=4, row=row, rtl=D + '/row.v') == 0, (k, row, T)
g = GATE; assert g['wrong'] == 0 and g['slow_ps'] < 1000 and all(g['wires x2'][k]['mac'] > g['plan'][k]['mac'] for k in ('fp4', 'hi', 'lo'))
assert sum(area(360).values()) < 400 and sum(budget()['8x8'].values()) < 2*375
c, e = chip(); net = link(24, True); tab = make(c, 24, 'AI', users=USERS); x = best_('AI', c, 24, e, net, tab, 400, 4.73, 8192, (6,), True, SKIP); b = bill(c, 24, e, net, tab, x, 8192, SKIP)
assert abs(sum(b.values())*1e3/wall(x[3], 24) - 1) < .03 and wall(x[3], 24) < 25.05e3 and x[0]/x[1] >= 400
print('ok')
