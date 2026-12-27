"""Random trials of AI-1K with LINK v1 against Rubin, both varied. 60 trials."""
from chain import *
def one(seed):
    import place as L
    r = np.random.default_rng(1000 + seed); L.USERS = S = [1, 8, 25, 60, 110, 180, 280, 450, 700, 1100]; globals()['USERS'] = S
    pop, taste, stale, eff = r.uniform(.5, 1.8), r.uniform(.3, 1.2), r.uniform(.3, 1.2), r.uniform(.35, .65)
    ai = replace(machine(400, 24, 2, 1.5, eff=eff, dens=r.uniform(.8, 1.4)), hot_bw=4*13.0*T*r.uniform(.72, 1), hot_cap=AIC.hot_cap); L.MACH['AI'] = (ai, 24, 'op4')
    ru = replace(RB, op8=r.uniform(17, 25)*P); L.MACH['Rubin'] = (ru, 72, 'op8')
    net = replace(LINK, hop=r.uniform(150, 600)*1e-9, stage=r.uniform(100, 600)*1e-9, route=r.uniform(.2, 1.5)*1e-6, layer=r.uniform(0, 5)*1e-6, draft=r.uniform(20, 150)*1e-6, idle=LINK.idle*r.uniform(.8, 1.7))
    e = energy(400, 24, STEADY, 1.5, op=r.uniform(.5, 1.3), hot=r.uniform(1, 2.5)*8e-12); g = gpu(r.uniform(.4, 1.))
    usd = {'AI': price(400, 24, 2, usd_gb=r.uniform(20, 60), by=r.uniform(.95, .99), d0=r.uniform(.07, .15)) + r.uniform(4000, 20000), 'Rubin': Rusd*r.uniform(.91, 1.43)}; out = []
    for j, c, nt, ps, en in ((('AI', 'cut4', pop, 36, taste, stale), ai, net, (6,), e), (('Rubin', 'gpu', pop, 72, taste, stale), ru, g, (2, 4, 8, 12, 24, 72), None)):
        tab = [L.point((j, u)) for u in S]; out.append([score(j[0], tab, s, m, nt, ps, c=c, e=en, chunks=(2, 6))[0]/usd[j[0]]*1e3 for _, s, m in CASE3])
    return out
if __name__ == '__main__':
    with ProcessPoolExecutor(3) as p: a = np.array(list(p.map(one, range(60))))
    for i, k in enumerate(CASE3): print(f"{k[0]}: AI-1K 10/50/90% {np.percentile(a[:, 0, i], [10, 50, 90]).round()} | Rubin {np.percentile(a[:, 1, i], [10, 50, 90]).round()} | AI-1K ahead {np.mean(a[:, 0, i] > a[:, 1, i])*100:.0f}% | AI-1K misses the speed {np.mean(a[:, 0, i] == 0)*100:.0f}%, Rubin {np.mean(a[:, 1, i] == 0)*100:.0f}%")
