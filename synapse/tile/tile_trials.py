"""60 random trials of the box with the new tile against Rubin. Same draws of workload, links and Rubin as energy_trials.py; tile inputs vary mostly toward worse."""
from tile import *
FEW = [1, 8, 25, 60, 110, 180, 280, 450, 700, 1100]; M.GR = sorted({int(round(1.16**i)) for i in range(52)})


def trial(seed, power=False):
    L.USERS = FEW; r = np.random.default_rng(500 + seed); pop, eff, skip, noise, hb = r.uniform(.5, 1.8), r.uniform(.7, 1.3), r.uniform(.6, 1.), r.uniform(.6, 1.8), r.uniform(.72, 1); g = r.uniform(.8, 1.8)
    net = replace(link(24, True), hop=r.uniform(150, 600)*1e-9, stage=r.uniform(100, 600)*1e-9, route=r.uniform(.2, 1.5)*1e-6, layer=r.uniform(0, 5)*1e-6, draft=r.uniform(20, 150)*1e-6); net = replace(net, idle=net.idle*r.uniform(.8, 1.7)); q = np.zeros((2, 5))
    ua = price(400, 24, 2, usd_gb=r.uniform(20, 60), by=r.uniform(.95, .99), d0=r.uniform(.07, .15)) + r.uniform(4000, 20000); ur = Rusd*r.uniform(.91, 1.43); gp = gpu(r.uniform(.4, 1.)); ru = replace(RB, op8=r.uniform(17, 25)*P)
    c, e = chip(hot=r.uniform(1, 2.5), clk=r.uniform(.75, 1.05), eff=eff, idle=r.uniform(.1, .3)); c, e = replace(c, hot_bw=c.hot_bw*hb), replace(e, op16=e.op16*g)
    if power:                                                                  # step 5: conversion loss, gentle starts, regulators on the module
        z = np.random.default_rng(9000 + seed); e = replace(e, cap=((STEADY/LOSS - FIXED)/24 - 15)*z.uniform(.84, .92)); net = replace(net, stage=net.stage + z.uniform(.1, .4)*1e-6); ua += 24*z.uniform(100, 400)
    a, b = make(c, 24, 'AI', pop, FEW), make(ru, 72, 'Rubin', pop, FEW)
    for i, (_, s, m, x) in enumerate(CASES):
        q[0, i] = best_('AI', c, 24, e, net, a, s, m, x, (6,), True, skip, noise=noise, chunks=(2, 6, 12))[0]/ua*1e3
        q[1, i] = best_('Rubin', ru, 72, NOCAP, gp, b, s, m, x, (4, 12, 24), True, skip, extra=72, noise=noise, chunks=(2, 6, 12))[0]/ur*1e3
    return q


if __name__ == '__main__':
    with ProcessPoolExecutor() as p: q = np.array(list(p.map(trial, range(60), [len(sys.argv) > 1]*60)))
    for i, x in enumerate(CASES): a, b = q[:, 0, i], q[:, 1, i]; print(f'60 trials, {x[0]:18s} AI-1K 10/50/90% {np.percentile(a, [10, 50, 90]).round()} | Rubin {np.percentile(b, [10, 50, 90]).round()} | AI-1K ahead {np.mean(a > b)*100:.0f}%')
