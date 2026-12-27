"""Cost of one M-X stack from the bottom up, the R&D bill, and how many boxes repay it. S sourced, A assumed, C calculated. Dollars."""
import json, math, os
import numpy as np
D = os.path.dirname(os.path.abspath(__file__)); LIM = json.load(open(D + '/limits.json')) if os.path.exists(D + '/limits.json') else None
PER_WAFER = math.pi*150**2/400 - math.pi*300/math.sqrt(800); WAFER = math.pi*150**2                        # 20 x 20 mm dies on a 300 mm wafer: count, mm2
BOX, OLD_STACK = 285.8e3, None                                                   # step 6 parts cost
PLAN = dict(logic=10e3, d0=.10, dram=29e3, accept=.82, prep=1500., attach=40., bond=.92, probe=12., final=25.)
# logic: S, 7 nm wafer. d0: A, faults per cm2. dram: S, what a 1z wafer earns as ordinary DDR5 at $1.50/Gb ($0.41/mm2), so a maker loses nothing by building ours.
# accept: C, step 3. prep: A, thinning, vias and polishing per wafer. attach: C below, one die bonded. bond: C, .97 per 150 mm2 as in the box model. probe, final: A, test per die and per stack


def attach(tool=3e6, hours=5*6000., per_hour=55., running=3., wafer=1500.):
    """One die bonded. S: tool price, 2 to 3 hours a wafer. A: other costs triple the tool, $1,500 a wafer for clean, activate, anneal."""
    return tool/hours/per_hour*running + wafer/PER_WAFER


def logic_die(p): a = 4*p['d0']; return p['logic']/PER_WAFER/((1 - math.exp(-a))/a)**2


def stack(**k):
    """Good stack, tested after each bond so a bad one stops costing. Returns total and parts."""
    p = {**PLAN, **k}; l = logic_die(p) + p['probe'] + p['prep']/PER_WAFER; d = ((p['dram'] + p['prep'])/PER_WAFER + p['probe'])/p['accept']; b = p['bond']
    first = (l + d + p['attach'] + p['probe'])/b; total = (first + d + p['attach'])/b + p['final']
    clean = dict(logic=l, dram=2*d, bonding=2*p['attach'] + p['probe'], test=p['final']); return total, {**clean, 'lost to bad bonds': total - sum(clean.values())}


def in_box():
    """What the box model pays for one stack today."""
    import sys; sys.path.insert(0, D + '/..'); import feasibility as F
    return (F.dies(400, wafer=10e3) + 2*(400*.025*30 + 10*400/150))/.97**(400/150*2)


# R&D, millions: low, middle, high. S: 7 nm design $217M to $249M for a full product, masks $3.5M to $15M a set. The rest A.
NRE = {'XPU design, 7 nm': (80, 150, 249), 'XPU masks, two rounds': (7, 16, 30), 'Link chiplet and licences': (10, 25, 50), 'Custom DRAM with a maker, two rounds': (20, 60, 150), 'Bonding, base and package qualification': (10, 20, 40),
       'Box, boards, cooling, power': (5, 10, 25), 'Compiler and system software': (30, 60, 120), 'Lab phase, test chips 0 to 3': (4, 11, 30)}


def trials(n=20000, seed=1):
    r = np.random.default_rng(seed); tri = lambda a, b, c: r.triangular(a, b, c, n); out = np.empty(n); K = dict(logic=tri(9e3, 10e3, 14e3), d0=tri(.07, .1, .2), dram=tri(12e3, 29e3, 46e3), accept=tri(.55, .82, .96), prep=tri(800, 1500, 4000), attach=tri(15, 40, 120), bond=tri(.75, .92, .98), probe=tri(5, 12, 40), final=tri(10, 25, 80))
    for i in range(n): out[i] = stack(**{k: v[i] for k, v in K.items()})[0]
    return out, K


if __name__ == '__main__':
    t, p = stack(); now = in_box(); print(f'{PER_WAFER:.0f} dies a wafer; bonding one die ${attach():.0f} (planned with {PLAN["attach"]:.0f})\ngood stack ${t:.0f}:', {k: round(v) for k, v in p.items()}, f'\nbox model pays ${now:.0f} a stack; box with this cost ${(BOX + 96*(t - now))/1e3:.0f}k')
    lim = {w: LIM['plan']/v*1e3 for w, v in LIM['rubin'].items()}; print('box may cost, before Rubin wins on coding agents:', {k: f'${v/1e3:.0f}k' for k, v in lim.items()}); room = (lim['Rubin, half delay'] - BOX)/96 + now; print(f'so one stack may cost ${room:.0f}')
    for lab, k in (('bond yield 0.98 a layer', dict(bond=.98)), ('0.85', dict(bond=.85)), ('0.80, one report for today', dict(bond=.80)), ('0.60', dict(bond=.60)), ('DRAM wafer $12k', dict(dram=12e3)), ('DRAM wafer $46k, value of 1b', dict(dram=46e3)), ('DRAM price doubles, $58k', dict(dram=58e3)), ('DRAM dies accepted 55%', dict(accept=.55)), ('both bad: 0.80 and $46k', dict(bond=.8, dram=46e3))):
        x = stack(**k)[0]; print(f'  {lab:32s} ${x:5.0f} a stack, box ${(BOX + 96*(x - now))/1e3:.0f}k', 'OVER' if x > room else '')
    x, K = trials(); print(f'20,000 random mixes: median ${np.median(x):.0f}, 10 to 90% ${np.quantile(x, .1):.0f} to ${np.quantile(x, .9):.0f}; within the limit {np.mean(x < room)*100:.0f}%'); print('what moves it most:', {k: round(float(np.corrcoef(v, x)[0, 1]), 2) for k, v in K.items()})
    lo = min(b for b in np.arange(.5, .99, .005) if stack(bond=b)[0] < room); w = max(w for w in range(10000, 150000, 500) if stack(dram=w)[0] < room); print(f'limits alone: bond yield {lo:.2f} a layer, DRAM wafer ${w/1e3:.0f}k')
    tot = [sum(v[i] for v in NRE.values()) for i in range(3)]; print('R&D $M, low, middle, high:', tot); parts = BOX + 96*(t - now)
    for lab, price in (('same value as Rubin, half delay', lim['Rubin, half delay']), ('20% better value than that', lim['Rubin, half delay']/1.2), ('same as Rubin today', lim['Rubin today']), ('30% better than Rubin today', lim['Rubin today']/1.3)):
        m = price*.9 - parts; print(f'  sold at ${price/1e3:.0f}k ({lab}): ' + ('no profit' if m <= 0 else 'boxes to repay R&D ' + ', '.join(f'{z*1e6/m:,.0f}' for z in tot)))
    print(f'DRAM wafers for 1,000 boxes: {1000*96*2/PER_WAFER/PLAN["accept"]/PLAN["bond"]**2:.0f}, logic wafers {1000*96/PER_WAFER/.67/PLAN["bond"]**2:.0f}')
