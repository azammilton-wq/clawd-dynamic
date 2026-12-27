"""Kimi K3 with speculative decoding and power: AI-1K against NVIDIA racks. Answers only (prompts on other machines)."""
from serve import *
from k3_study import module, mod_cost, GRID, F
def one(c, n, d, e=EGPU, m=KQ):
    return max(d.mean/x[0] for tp in (8, 16, 32) if n % tp == 0 for x in [cost(m, c, n, tp, 1, d.k + 1, 0, 8700, d=d, e=e)] if x)
def best(c, n, speed, d, e, ctx=8192):
    r = (0, 0, 0, 0)
    for tp in (1, 2, 4, 8, 16, 32):
        if n % tp: continue
        for b in GRID:
            x = cost(KQ, c, n, tp, b, d.k + 1, 0, ctx, d=d, e=e)
            if x is None or d.mean/x[0] < speed: break
            o = b*(n//tp)*d.mean/x[0]; r = max(r, (o, b*(n//tp), tp, n*(x[1]/x[0] + e.other)))
    return r
gb = F.BOX['B300 server (8)']['chips']/8; rest = F.REST; ov = sim.FIT['ovh']/1.9
AI = module(4, 3, link=800*G); usd = 32*mod_cost(4, 3) + 1.5*rest
if __name__ == '__main__':
    old = replace(GB300); print('one user, K3, drafting: 16 GB300 sim', round(one(replace(old), 16, KD(4.73), m=K3)), '(370 used to set the draft delay) | 8 GB300 sim', round(max(4.73/cost(K3, old, 8, 8, 1, 8, 0, 8700, d=KD(4.73))[0], 0)), 'real 331')
    print('later software: GB300', round(one(replace(old, ovh=ov), 16, KD(4.73))), 'real 842 | Rubin', round(one(replace(RUBIN, ovh=ov/1.57), 16, KD(4.73))), 'real 885 (K3.1) | AI-1K', round(one(AI, 32, KD(4.73), EAI)))
    M = [('GB300 x72', replace(old, ovh=ov), 72, gb*72 + 9*rest, EGPU), ('Rubin x72, faster software', replace(RUBIN, ovh=ov/1.57), 72, (gb + 2508)*72 + 9*rest, EGPU), ('AI-1K, 32 modules', AI, 32, usd, EAI)]
    for mean in (4.73, 2.61, 1.):
        d = KD(mean) if mean > 1 else NONE; print(f'\nTokens kept per step {mean}')
        for name, c, n, dol, e in M:
            z = [best(c, n, s, d, e) for s in (100, 200, 400, 800)]
            print(f'{name:28s}', ' | '.join(f'{x[0]:8.0f} ({x[1]} users) {x[0]/dol*1e3:5.0f}/k$' + (f' {x[3]/1e3:5.1f} kW {x[3]/x[0]:.2f} J' if 'Rubin' not in name and x[0] else '') for x in z))
    r = np.random.default_rng(3); v = {400: [], 800: []}; w = []; R = {}
    for s in v: R[s] = best(M[1][1], 72, s, KD(4.73), EGPU)[0]/M[1][3]*1e3
    for _ in range(60):
        c = module(4, 3, ovh=r.uniform(4, 20)*U, hot=r.uniform(.4, 1), eff=r.uniform(.35, .6), link=r.uniform(200, 800)*G)
        dol = usd*r.uniform(.85, 1.6); e = replace(EAI, hot=r.uniform(.016, .06)*1e-9)
        for s in v: x = best(c, 32, s, KD(4.73), e); v[s].append(x[0]/dol*1e3); w += [x[3]/1e3] if s == 400 and x[0] else []
    for s in v: print(f'\n{s} tok/s per user, AI-1K inputs varied together: 10/50/90% {np.percentile(v[s], [10, 50, 90]).round()} tok/s per k$; Rubin {R[s]:.0f}; AI-1K ahead in {np.mean(np.array(v[s]) > R[s])*100:.0f}% of trials')
    print('AI-1K box power at 400, kW 10/50/90%', np.percentile(w, [10, 50, 90]).round(1))
    for b in (1, 4, 16, 32): t, j, o = cost(KQ, AI, 32, 32, b, 8, 0, 8192, d=KD(4.73), e=EAI, detail=True); print(b, 'users', {k: round(float(x)*1e3, 2) for k, x in o.items()}, f'{j/t:.0f} W/module')
