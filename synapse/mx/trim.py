"""Check only the drafted tokens likely to be kept. Each step of each user has its own difficulty; the drafter's confidence is noisy."""
import numpy as np, functools
SU, SP, SC = 1.2, .8, .8                                                       # spread between steps, between positions, and error of the confidence (log-odds), A


@functools.lru_cache(None)
def curve(mean, k=7, su=SU, sp=SP, sc=SC, n=40000, seed=0):
    """List of (tokens checked per step, tokens kept per step). Full block keeps `mean`."""
    r = np.random.default_rng(seed); u, w, c = r.normal(0, su, (n, 1)), r.normal(0, sp, (n, k)), r.normal(0, sc, (n, k)); sg = lambda x: 1/(1 + np.exp(-x))
    lo, hi = -8., 8.
    for _ in range(40):
        a = (lo + hi)/2; s = np.cumprod(sg(a + u + w), 1); lo, hi = (a, hi) if 1 + s.sum(1).mean() < mean else (lo, a)
    guess = np.cumprod(sg(a + u + w + c), 1); out = []
    for th in (0, .03, .06, .1, .15, .2, .25, .3, .4, .5, .6, .75):
        on = guess >= th; out.append((1 + on.sum(1).mean(), 1 + (s*on).sum(1).mean()))
    return tuple(out)


if __name__ == '__main__':
    for m, lab in ((4.73, 'benchmark code'), (3.11, 'SWE-bench Pro'), (3.23, '95K chats'), (2.61, 'creative')):
        print(lab, m, '| checked:kept', ' '.join(f'{a:.2f}:{b:.2f}' for a, b in curve(m)))
    print('LMSYS measured: average windows 5.24, 3.78, 2.91 of 6 keep 88 to 97% of what a full block keeps')
    for su, sp, sc in ((1.2, .8, .8), (.5, .5, .8), (1.2, .8, 1.6), (2., 1., .8)): print('  block of 6, spreads', su, sp, sc, [f'mean {m}: ' + ' '.join(f'{a - 1:.1f} drafts {b/m*100:.0f}%' for a, b in curve(m, 5, su, sp, sc)[2:9:3]) for m in (4.5, 3.2, 2.5)])
