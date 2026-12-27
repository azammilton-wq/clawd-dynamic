"""Attack the chosen AI-1K v2: finer search, burst, weaker drafting, long chats, 200 random trials, heat."""
import k3_spec
from ai1k import *
k3_spec.GRID = sorted({int(round(1.06**i)) for i in range(135)})
RB, Rusd = replace(RUBIN, ovh=ov/1.57), (gb + 2508)*72 + 9*rest
def rub(s, d, ctx=8192): return best(RB, 72, s, d, EGPU, ctx)[0]/Rusd*1e3
if __name__ == '__main__':
    code, prose = KD(4.73), KD(2.61)
    for A, n, L, clk in ((400, 24, 2, 1.5), (300, 32, 2, 1.5), (600, 32, 1, .8)):
        p = price(A, n, L); print(f'\n{A} mm2, {n} modules, {L} layers, {clk} GHz, ${p/1e3:.0f}k, yield die {(F.dies(A, 0.0001)/F.dies(A)):.2f} bonds {.9**(A/150*L):.2f}')
        for lab, s, d, ctx in (('code 400', 400, code, 8192), ('code 800', 800, code, 8192), ('code 200', 200, code, 8192), ('prose 400', 400, prose, 8192), ('prose 200', 200, prose, 8192), ('code 400, 100K chat', 400, code, 100000)):
            o = [result(A, n, L, clk, s, d, w, ctx) for w in (STEADY, BURST)]
            print(f'  {lab:20s}', ' | '.join(f'{w/1e3:.1f} kW limit: {r[0]:6.0f} tok/s {r[1]:4d} users {r[3]/1e3:.1f} kW {r[0]/p*1e3:4.0f}/k$ {r[3]/r[0]:.2f} J' if r else f'{w/1e3} none' for w, r in zip((STEADY, BURST), o)), f'| Rubin {rub(s, d, ctx):.0f}/k$')
        for w in (STEADY, BURST):
            fl = (w/LOSS - FIXED - PER_MOD*n)/n/(4*A); print(f'  {w/1e3:.1f} kW: {fl*4*A:.0f} W per module, {fl:.2f} W/mm2, hottest DRAM', {f'{wt:.0f} C water': round(dram_temp(fl, L, wt)) for wt in (30, 40, 45)}, 'plate 30% worse, 40 C:', round(dram_temp(fl, L, plate=COLDPLATE*1.3)))
    r = np.random.default_rng(7); v, base = [], rub(400, code); vR = []
    P0 = []
    for _ in range(200):
        k = dict(ovh=r.uniform(4, 20)*U, hot=r.uniform(.5, 1), eff=r.uniform(.35, .65), op=r.uniform(.5, 1.3), hotj=r.uniform(.016, .06)*1e-9, dens=r.uniform(.8, 1.4))
        x = result(400, 24, 2, 1.5, **k); usd = price(400, 24, 2, usd_gb=r.uniform(20, 60), by=r.uniform(.85, .96), d0=r.uniform(.07, .15))
        v.append((x[0] if x else 0)/usd*1e3); vR.append(base*r.uniform(.7, 1.1)); P0.append(list(k.values()) + [usd])
    v, vR, P0 = map(np.array, (v, vR, P0)); print(f'\n200 trials at 400: 10/50/90% {np.percentile(v, [10, 50, 90]).round()} /k$, Rubin {np.percentile(vR, [10, 50, 90]).round()} (its cost varied -10 to +43%, A); AI-1K ahead in {np.mean(v > vR)*100:.0f}%')
    print('which input matters most (correlation with value):', dict(sorted({q: round(float(np.corrcoef(P0[:, i], v)[0, 1]), 2) for i, q in enumerate(('layer delay', 'memory speed', 'compute efficiency', 'energy per op', 'memory energy', 'compute density', 'cost'))}.items(), key=lambda z: -abs(z[1]))))
    t, j, o = cost(KQ, machine(400, 24, 2, 1.5), 24, 8, 50, 8, 0, 8192, d=code, e=energy(400, 24, STEADY, 1.5), detail=True); print('step at 150 users, ms:', {k: round(float(x)*1e3, 2) for k, x in o.items()})
    print('die floorplan mm2:', {k: round(x, 1) for k, x in die(400, 1.5).items()}, 'POPS 4x8 per module', round(machine(400, 24, 2, 1.5).op4/1e15, 1))
    # the 1D heat formula against v1's 3D model: rise from sink to hottest DRAM at 75 W on 150 mm2
    import os; os.chdir('../scout'); sys.path.insert(0, '.'); import thermal as TH
    pk = TH.Package(TH.STACKS['mid'], n=24); q = pk.solve(TH.power_map(75), .219, 35)
    lid = float(q['map'][7].mean()); print(f"3D v1: lid to hottest DRAM {q['xo1'].max() - lid:.1f} C; 1D formula {dram_temp(.5, 2, 0, 0):.1f} C")
