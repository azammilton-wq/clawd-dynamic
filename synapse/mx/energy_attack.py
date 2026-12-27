"""Attack the energy plan and size the next targets (random trials: energy_trials.py). The clock is picked per workload from 1.1, 1.3 and 1.5 GHz."""
from energy import *
CLK = (1.1, 1.3, 1.5)


def one(a):
    i, clk, case, kw, trim, skip, noise, pop, lk = a; c, e = ai(24, clk, **kw); net = link(24, True); net = replace(net, idle=net.idle*lk); _, s, m, x = CASES[case]
    return i, case, clk, best_('AI', c, 24, e, net, make(c, 24, 'AI', pop), s, m, x, (6,), trim, skip, noise=noise)


if __name__ == '__main__':
    B = dict(kw={}, trim=True, skip=SKIP, noise=.8, pop=1.55, lk=1.); V = [('Plan, clock follows the load', {})]
    V += [('drafter confidence twice as noisy', dict(noise=1.6)), ('no draft trimming', dict(trim=False)), ('no history skipping', dict(skip=1.)), ('history: keep 25% instead of 45%', dict(skip=(576 + 512*.25)/1088)), ('even expert use', dict(pop=.5)),
          ('arithmetic uses 30% more', dict(kw=dict(op=1.3))), ('memory at 2.5 pJ/bit', dict(kw=dict(hot=2.5))), ('chip idle power 50% higher', dict(kw=dict(stat=1.5))), ('link power doubled', dict(lk=2.)),
          ('burst 28.5 kW', dict(kw=dict(w=BURST))), ('TARGET arithmetic energy halved', dict(kw=dict(op=.5))), ('TARGET chip idle power halved', dict(kw=dict(stat=.5))), ('TARGET both', dict(kw=dict(op=.5, stat=.5)))]
    jobs = [(i, k, case, *[({**B, **o})[q] for q in ('kw', 'trim', 'skip', 'noise', 'pop', 'lk')]) for i, (_, o) in enumerate(V) for case in range(5) for k in CLK]
    best = {}
    with ProcessPoolExecutor() as p:
        for i, case, clk, x in p.map(one, jobs, chunksize=3):
            if x[0] > best.get((i, case), (0, (0,)))[1][0]: best[i, case] = clk, x
        print('tok/s, users, clock, tok/s per k$, J per token:', ' | '.join(x[0] for x in CASES))
        for i, (lab, _) in enumerate(V): print(f'{lab:36s}', ' | '.join(f'{x[0]:6.0f} {x[1]:3d}u {k} {x[0]/usd(24)*1e3:4.0f}/k$ {wall(x[3], 24)/x[0]:.2f}J' for k, x in (best[i, j] for j in range(5))), flush=True)
