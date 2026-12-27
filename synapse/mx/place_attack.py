"""Attack the placement: popularity shifts, similar users, slow links, long chats, and random trials that vary both machines."""
import place as L
from place import *
PR = {'AI': price(400, 24, 2, by=.97), 'Rubin': Rusd}
SHORT = [1, 8, 25, 60, 110, 180, 280, 450, 700, 1100]
CASES = (('code 400', 400, 4.73, 8192), ('code 800', 800, 4.73, 8192), ('creative 400', 400, 2.61, 8192), ('code 400, 100K chat', 400, 4.73, 100000))


def one(seed):
    r = np.random.default_rng(seed); L.USERS = USERS_ = SHORT; globals()['USERS'] = SHORT; res = []
    pop, taste, stale = r.uniform(.5, 1.8), r.uniform(.3, 1.2), r.uniform(.3, 1.2); dens, eff = r.uniform(.8, 1.4), r.uniform(.35, .65)
    ai = replace(machine(400, 24, 2, 1.5, eff=eff, ovh=r.uniform(4, 20)*U, dens=dens), hot_bw=4*13.0*T*r.uniform(.72, 1), hot_cap=AIC.hot_cap)
    ru = replace(RB, op8=r.uniform(17, 25)*P, ovh=RB.ovh*r.uniform(.7, 1.1)); L.MACH['AI'] = (ai, 24, 'op4'); L.MACH['Rubin'] = (ru, 72, 'op8')
    e = energy(400, 24, STEADY, 1.5, op=r.uniform(.5, 1.3), hot=r.uniform(1, 2.5)*8e-12)
    usd = {'AI': price(400, 24, 2, usd_gb=r.uniform(20, 60), by=r.uniform(.95, .99), d0=r.uniform(.07, .15)), 'Rubin': Rusd*r.uniform(.91, 1.43)}
    jobs = [('AI', 'cut4', pop, 36, taste, stale), ('Rubin', 'gpu', pop, 72, taste, stale)]; out = []
    for j in jobs:
        tab = [L.point((j, u)) for u in SHORT]
        out.append([L.score(j, tab, s, KD(m), e=e if j[0] == 'AI' else None)[0]/usd[j[0]]*1e3 for s, m in ((400, 4.73), (800, 4.73), (400, 2.61))])
    return out


def scen(j): return j, [L.point((j, u)) for u in USERS]


if __name__ == '__main__':
    jobs = {'plan': ('cut4', 1.55, 36, .7, .5), 'popularity data badly wrong': ('cut4', 1.55, 36, .7, 1.5), 'users very different from average': ('cut4', 1.55, 36, 1.5, .5),
            'extreme spread': ('cut4', 2.2, 36, .7, .5), 'one die per expert, data badly wrong': ('die', 1.55, 36, .7, 1.5)}
    lst = [('AI', *v) for v in jobs.values()] + [('Rubin', 'gpu', *v[1:2], 72, *v[3:]) for v in list(jobs.values())[:4]]
    with ProcessPoolExecutor() as p:
        tabs = dict(p.map(scen, lst)); mc = np.array(list(p.map(one, range(100))))
    names = list(jobs) + [f'Rubin, {x}' for x in list(jobs)[:4]]
    for nm, j in zip(names, lst):
        z = [score(j, tabs[j], s, KD(m), ctx=c) for _, s, m, c in CASES]
        print(f'{nm:38s}', ' | '.join(f"{t[0]}: {x[0]:6.0f} tok/s {x[1]} users {x[0]/PR[j[0]]*1e3:.0f}/k$" + (f" {wall(x[3]/24, 24)/1e3:.1f} kW" if j[0] == 'AI' and x[0] else '') for t, x in zip(CASES, z)))
    j = lst[0]
    for lab, c in (('module links at half speed', replace(AIC, link=400*G)), ('delay 10 us per layer', replace(AIC, ovh=10*U)), ('delay 20 us per layer', replace(AIC, ovh=20*U))):
        z = [score(j, tabs[j], s, KD(m), c=c) for _, s, m, _ in CASES[:3]]; print(f'{lab:38s}', ' | '.join(f"{t[0]}: {x[0]:6.0f} tok/s {x[0]/PR['AI']*1e3:.0f}/k$" for t, x in zip(CASES, z)))
    z = [score(j, tabs[j], s, KD(m), w=BURST) for _, s, m, _ in CASES[:3]]; print('burst 28.5 kW'.ljust(38), ' | '.join(f"{t[0]}: {x[0]:6.0f} tok/s" for t, x in zip(CASES, z)))
    for i, t in enumerate(CASES[:3]):
        a, b = mc[:, 0, i], mc[:, 1, i]; print(f"100 trials, {t[0]}: AI-1K 10/50/90% {np.percentile(a, [10, 50, 90]).round()} | Rubin {np.percentile(b, [10, 50, 90]).round()} | AI-1K ahead in {np.mean(a > b)*100:.0f}%")
    s, _, o = (lambda old: (setattr(SV, 'quick_route', route(tabs[j])), SV.cost(MODEL['AI'], AIC, 24, 8, 73, 8, 0, 8192, d=KD(4.73), e=energy(400, 24, STEADY, 1.5, hot=12e-12), mem=.82, detail=True), setattr(SV, 'quick_route', old))[1])(SV.quick_route)
    print('step at 219 users, ms', {k: round(float(x)*1e3, 2) for k, x in o.items()})
    n = 219*8.4*16/24; print(f'module per layer: {n:.0f} token-expert pairs, inputs {n*3584/1e6:.1f} MB, partial sums {n*3584*2/1e6:.1f} MB; each die sends about {(n*3584*.75 + n*3584*2*.75)/1e6:.1f} MB in {o["experts"]/92*1e6:.0f} us = {(n*3584*2.25)/(o["experts"]/92)/1e12:.2f} TB/s')
