"""Kimi K3 with realistic expert traffic on AI-1K v2 with M-X, against a Rubin rack. Same traffic model and rules for both."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE + '/..'); sys.path[:0] = [os.path.dirname(HERE), HERE]
import numpy as np, traffic
from concurrent.futures import ProcessPoolExecutor
from ai1k_check import *
from dataclasses import replace
import serve as SV
EB, EP = KQ.expert*KQ.exp_bytes, KQ.expert
USERS = sorted({int(round(1.75**i)) for i in range(15)}); GR = sorted({int(round(1.08**i)) for i in range(100)})
AIC = replace(machine(400, 24, 2, 1.5), hot_bw=4*13.0*T, hot_cap=4*2*597*2**24)
# 4-bit weights with 8-bit activations: AI-1K has units for this (op4 field, 11.9 POPS); NVIDIA chips use their 8-bit rate.
MACH = {'AI': (AIC, 24, 'op4'), 'Rubin': (RB, 72, 'op8'), 'Rubin+': (replace(RB, op8=25*P), 72, 'op8')}
MODEL = {'AI': replace(KQ, exp_ops='op4'), 'Rubin': KQ, 'Rubin+': KQ}
EFF = {'die': .90, 'cut4': .82}


def unit(name, me):
    """Seconds per expert read and per token for one chip or module."""
    c, n, k = MACH[name]; return EB/((c.hot_bw or c.bw)*me), 2*EP/(getattr(c, k)*sim.FIT['ops']*c.attn/.67)


def point(ju):
    (name, mode, pop, extra, taste, stale), u = ju; c, n, _ = MACH[name]; traffic.TASTE, traffic.STALE = taste, stale
    a, b = unit(name, EFF.get(mode, sim.MEM)); q = 4 if mode == 'die' else 1
    t, r, i = traffic.layer_time(896, 16, pop, n*q, extra, a*q, b*q, u, 8.4, layers=6, steps=2, group=q); return t/b, r, i


def tables(jobs):
    with ProcessPoolExecutor() as p: z = list(p.map(point, [(j, u) for j in jobs for u in USERS], chunksize=2))
    return {j: z[k*len(USERS):(k + 1)*len(USERS)] for k, j in enumerate(jobs)}


def route(tab):
    lx = np.log(USERS); A = np.log(np.array([[t, max(r, .01), i] for t, r, i in tab]))
    def f(nexp, topk, n, tokens):
        x = np.log(max(1., tokens/8.4)); t, r, i = (float(np.exp(np.interp(x, lx, A[:, j]))) for j in range(3)); return t, r, i     # reads per die equal reads per module when each die holds whole experts
    return f


def fits(n, tp, b, extra, ctx):
    need = KQ.dense_params/tp + (KQ.expert_total + extra*92*EB)/n + b*(KQ.state + KQ.history(ctx))/tp
    return need <= .98*AIC.hot_cap


def score(job, tab, speed, d, w=STEADY, ctx=8192, e=None, c=None):
    """Best tok/s with every user at or above speed, checking that everything fits in fast memory (AI) or at all (Rubin)."""
    name, mode, extra = job[0], job[1], job[3]; c = c or MACH[name][0]; n = MACH[name][1]
    e = e or (energy(400, 24, w, 1.5, hot=1.5*8e-12) if name == 'AI' else EGPU); old = SV.quick_route; SV.quick_route = route(tab); best_ = (0, 0, 0, 0)
    try:
        for tp in (1, 2, 4, 8, 12, 24) if name == 'AI' else (1, 2, 4, 8, 12, 24, 36, 72):
            for b in GR:
                if b*(n//tp) > 3000 or (name == 'AI' and not fits(n, tp, b, extra, ctx)): break
                x = SV.cost(MODEL[name], c, n, tp, b, d.k + 1, 0, ctx, d=d, e=e, mem=EFF.get(mode, sim.MEM))
                if x is None or d.mean/x[0] < speed: break
                best_ = max(best_, (b*(n//tp)*d.mean/x[0], b*(n//tp), tp, n*x[1]/x[0]))
    finally: SV.quick_route = old
    return best_


if __name__ == '__main__':
    PR = {'AI': price(400, 24, 2, by=.97), 'Rubin': Rusd, 'Rubin+': Rusd}; jobs = []
    for pop in (.5, 1., 1.55): jobs += [('AI', m, pop, x, .7, .5) for m in ('die', 'cut4') for x in (0, 18, 36)] + [('Rubin', 'gpu', pop, x, .7, .5) for x in (0, 72, 216)] + [('Rubin+', 'gpu', pop, 72, .7, .5)]
    tabs = tables(jobs)
    print('old model, code 400/800, creative 400: AI', [round(result(400, 24, 2, 1.5, s, KD(m), hotj=12e-12)[0]/PR['AI']*1e3) for s, m in ((400, 4.73), (800, 4.73), (400, 2.61))], 'Rubin', [round(rub(s, KD(m))) for s, m in ((400, 4.73), (800, 4.73), (400, 2.61))])
    for j in jobs:
        z = [score(j, tabs[j], s, KD(m)) for s, m in ((400, 4.73), (800, 4.73), (400, 2.61))]
        print(f"{j[0]:6s} {j[1]:4s} spread {j[2]:<4} copies {j[3]:3d} | " + ' | '.join(f"{x[0]:7.0f} tok/s {x[1]:4d} users {x[0]/PR[j[0]]*1e3:4.0f}/k$" for x in z) + f" | busiest/mean at ~200 users {np.interp(200, USERS, [t[2] for t in tabs[j]]):.2f}")
