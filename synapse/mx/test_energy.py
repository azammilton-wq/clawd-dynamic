from energy import *; import torch, history_skip as H
for m in (4.73, 3.11, 2.61): c = curve(m); assert abs(c[0][0] - 8) < 1e-9 and abs(c[0][1] - m) < .02 and all(a[0] >= b[0] and a[1] >= b[1] >= 1 and b[1] <= b[0] for a, b in zip(c, c[1:]))
c, e = ai(); tab = make(c, 24, 'AI', users=USERS); net = link(24, True); r = best_('AI', c, 24, e, net, tab, 400, 4.73, 8192, (6,), True, SKIP); b = bill(c, 24, e, net, tab, r, 8192, SKIP)
assert abs(sum(b.values())*1e3/wall(r[3], 24) - 1) < .03, (sum(b.values()), wall(r[3], 24)); assert wall(r[3], 24) < 25.05e3      # the bill adds up to the meter
assert r[0]/r[1] >= 400
class M: num_key_value_groups = 1                                              # dropped weight never exceeds eps
torch.manual_seed(0); H.S.update(on=True, eps=.03, bits=0, kept=[], lost=[]); q = torch.randn(1, 4, 8, 16)*3; k = torch.randn(1, 4, 500, 16)*3; H.attn(M, q, k, k, None, scaling=.25); assert 0 < H.S['lost'][0] <= .03
print('ok')
