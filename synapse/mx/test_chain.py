from chain import *
def allreduce(p, F, h):                                                        # count bytes by really doing it
    x = np.random.default_rng(0).normal(size=(p, F, h)); own = np.array_split(np.arange(F), p); part = [x[:, o].sum(0) for o in own]
    assert np.allclose(np.concatenate(part), x.sum(0)); return np.mean([sum((x[s][own[q]].size + part[s].size)*2 for q in range(p) if q != s) for s in range(p)])
assert abs(allreduce(6, 60, 70)/(2*60*70*2*5/6) - 1) < 1e-9
tiny = lambda *a: (1.6, 1.6, 1); z = Net(hop=0, stage=0, route=0, serial=0, draft=0, far=1e30); f = lambda net, b=1, C=1: step(AIC, 24, 6, b, tiny, net, .82, 'op4', .373, chunks=C)
h = (f(replace(z, hop=1e-6)) - f(z))*1e6; assert 7*93 < h < 8*93 + 5, h             # 8 messages in a row per layer, part of one hidden behind the shared experts
g = (f(replace(z, stage=1e-6)) - f(z))*1e6; assert 4.5 < g/93 < 8, g
assert abs(4.73/step(RB, 72, 8, 1, tiny, GPU, sim.MEM, 'op8', .373, chunks=1)/885 - 1) < .01
m = KQ; mat = AIC.op8*sim.FIT['ops']*AIC.attn/.67; work = 2*50*8*1.05*(KQ.dense_params - 3*m.h*m.dense_ffn)/6/mat; big = lambda *a: (0, 0, 1)
assert f(z, 50, 6) > 0 and step(AIC, 24, 6, 50, big, z, .82, 'op4', .373) > .97*work                # never faster than its arithmetic
assert step(AIC, 24, 6, 50, big, z, .82, 'op4', .373) < 1.25*work
print('ok')
