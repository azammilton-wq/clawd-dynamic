"""M-X step 3: error correction, refresh, spares and repair. S sourced, A assumed, C calculated."""
import math, sys, numpy as np
from concurrent.futures import ProcessPoolExecutor
from scipy.stats import binom, poisson
import bank as B, stack as S, ecc
CELLS = B.BANKS*B.PHYS*17*1024                         # per layer
NEEDB = math.ceil(10e9/2**24); SPARES = B.BANKS - NEEDB
BER0 = 2464/(2*2**30*8)                                # S: 2,464 failing cells in 2 GB at 1,024 ms and 45 C


def weak(ms, temp, power):
    """Share of cells that cannot hold data. S: 10x per 10 C. A: falls with interval to this power (2 to 3)."""
    return BER0*10**((temp - 45)/10)*(ms/1024)**power


def hopeless(p_cell, hard=1):
    """Chance that a 136-byte codeword has more than `hard` weak bytes, so its row must be replaced."""
    return binom.sf(hard, 136, 8*p_cell)


def rows(ms, temp, power, faults=1.):
    """Rows per bank needing a spare: hopeless codewords plus `faults` row defects (A). Chance the 128 spares are enough."""
    lam = 8192*(1 - (1 - hopeless(weak(ms, temp, power)))**16) + faults
    return lam, poisson.cdf(128, lam)


def layers(dens, void_dens, med=150., n=3000, reserve=4, fatal=.05, seed=9):
    """dens: faults per cm2 that kill a bank. fatal: share that hits shared circuits and kills the die.
    Bad dies are rejected before bonding: a die may enter with at most `limit` dead banks. Returns die yield and stack yield."""
    r = np.random.default_rng(seed); limit = SPARES - reserve - 12       # 12 banks kept for bond voids
    x = r.poisson(dens*4*(1 - fatal), n*6); good = (x <= limit) & (r.poisson(dens*4*fatal, n*6) == 0); dy = good.mean(); x = x[good]
    fx, fy = 46*S.PITCH/2, 8*S.PITCH/2; cx = (np.arange(20) + .5)*1000; cy = np.arange(32)*625 + 58.
    X, Y = (v.ravel() for v in np.meshgrid(cx, cy, indexing='ij')); ok = 0
    if len(x) < 2*50: return dy, float('nan'), limit
    for i in range(n):
        m = [np.zeros(B.BANKS, bool), np.zeros(B.BANKS, bool)]
        for f in (0, 1):
            for _ in range(r.poisson(void_dens*4)):
                a, b, R = r.uniform(0, 2e4), r.uniform(0, 2e4), med*math.exp(r.normal(0, .8))
                m[f] |= np.hypot(np.maximum(abs(X - a) - fx, 0), np.maximum(abs(Y - b) - fy, 0)) < R
        m[1] |= m[0]
        for f in (0, 1): m[f][r.integers(0, B.BANKS, x[r.integers(len(x))])] = True
        ok += all(v.sum() <= SPARES - reserve for v in m)
    return dy, ok/n, limit


def trouble(ber, hard):
    """Flagged codewords per day for the whole box at 960 TB/s, if random bit errors arrive at rate `ber` per read."""
    left = 3 - hard; return binom.sf(left, 136 - hard, 8*ber)*960e12/128*86400


if __name__ == '__main__':
    out = 'CODE CHECK, random bad bytes: right / flagged / silently wrong\n'
    jobs = [(1, 1500, 3, 1), (3, 1500, 3, 2), (4, 2500, 3, 3), (6, 2500, 3, 4), (12, 2500, 3, 5), (64, 2500, 3, 6), (4, 1500, 4, 7)] + [(12, 5000, 4, s) for s in range(8, 12)]
    with ProcessPoolExecutor(4) as p: res = list(p.map(ecc.trial, jobs))
    for n, t, q in res[:7]: out += f'  {n} bad, repair up to {t}: {q}\n'
    w = sum(q[2] for n, t, q in res[7:]); th = lambda t: sum(math.comb(136, i)*255**i for i in range(t + 1))/256**8
    print(out + f'  12 bad, repair up to 4: {w} silent in 20,000; formula {th(4)*20000:.0f}. Formula for our setting of 3: one in {1/th(3):,.0f}')
    r = np.random.default_rng(1); c = ecc.encode([int(v) for v in r.integers(0, 256, 128)]); good = 0
    for _ in range(300):
        m = int(r.integers(17)); w = c[:]
        for p in range(m*8, m*8 + 8): w[p] = int(r.integers(256))
        good += ecc.fill(w, range(m*8, m*8 + 8)) == c
    print(f'  one whole dead mat at a known place: {good} of 300 rebuilt')
    print('WEAK CELLS (cells per layer) and rows per bank replaced, 128 spares')
    for pw in (2., 3.):
        for T, ms in ((75, 16), (85, 16), (85, 32), (95, 16), (95, 8)):
            p = weak(ms, T, pw); l, ok = rows(ms, T, pw); print(f'  power {pw:.0f}, {T} C, {ms} ms: {p*CELLS:9,.0f} weak cells, {1088*p*100:.3f}% of codewords use one repair, {l:.2f} rows/bank, spares enough {ok*100:.1f}%')
    print('  if weak cells are 30x worse than measured (85 C, 16 ms, power 2):', [round(float(v), 3) for v in (8192*(1 - (1 - hopeless(30*weak(16, 85, 2)))**16) + 1, poisson.cdf(128, 8192*(1 - (1 - hopeless(30*weak(16, 85, 2)))**16) + 1))])
    print('RANDOM ERRORS: flagged codewords per day in the whole box')
    for b in (1e-12, 1e-10, 1e-9, 1e-8): print(f'  {b:.0e} per bit read: clean codeword {trouble(b, 0):.2g}, codeword already using one repair {trouble(b, 1)*2e-4:.2g}')
    print(f'SPARE BANKS: {SPARES} per layer, 4 kept for ageing, 12 for bond voids')
    jobs = [(d, v, m) for d in (.2, 1., 3., 6., 9.) for v, m in ((.1, 150.),)] + [(1., .1, 400.), (1., .5, 400.), (3., .5, 400.), (3., 1., 150.)]
    with ProcessPoolExecutor(4) as p: z = list(p.map(layers, *zip(*jobs)))
    for (d, v, m), (dy, sy, lim) in zip(jobs, z): print(f'  {d}/cm2 bank-killing faults, voids {v}/cm2 of {m:.0f} um: DRAM die yield {dy*100:.1f}% (at most {lim} dead banks), stack yield after bonding {sy*100:.1f}%')
    print('READ DISTURBANCE: opens of one row per 16 ms refresh')
    for lab, st in (('400 tok/s per user', 400/4.73), ('one user, fastest', 2375/4.73)): print(f'  {lab}: {st*.016:.1f} opens per read pass; limit 3,500 / 1.17 for long opens / 2 sides = {3500/1.17/2:.0f}')
    print(f'  a fault that re-reads one row nonstop: {.016/188e-9:,.0f} opens, so a guard is needed: refresh one random neighbour with chance p per open')
    for p in (.01, .02): print(f'    p {p}: chance a neighbour goes 1,496 opens without refresh {(1 - p/2)**1496:.0e}, cost {p*48/188*100:.2f}% of time')
    f = B.speed()[1]; scrub = 10.74e9/60/6.8e12; print(f'TIME LOST: refresh {f*100:.2f}%, checking all memory every minute {scrub*100:.4f}%, guard 0.51%, speed {B.speed()[0]*(1-scrub-.0051):.2f} TB/s')
    print(f'RELOAD: one 2 KB row from capacity memory at 1 TB/s module {2048/1e12*1e9:.0f} ns + about 1 us; a whole bank {2**24/1e12*1e6:.0f} us')
