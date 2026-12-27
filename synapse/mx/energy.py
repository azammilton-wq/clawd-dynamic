"""Energy per token: where 25 kW goes, what each saving is worth, and which module count and clock fit best. Same software savings for Rubin."""
from chain import *
import place as L
from trim import curve
CASES = (('code 400', 400, 4.73, 8192), ('code 800', 800, 4.73, 8192), ('agent code 400', 400, 3.11, 8192), ('creative 400', 400, 2.61, 8192), ('agent code, 100K', 400, 3.23, 100000))
SKIP = (576 + 512*.45)/1088                       # value pass on 45% of positions: 25 to 35% measured on a small model, plus margin
IDLE = 12.                                        # W per module, A: DRAM refresh and standby


def link(n, short=False):
    """96 lanes: 60 on the board, the rest to other boards. short: board lanes use medium-reach circuits, S 3 pJ/bit against 4.5, plus 1."""
    m = mesh(n=n); lanes = 60 + 2*(n - 6); w = 60*112e9*(4 if short else 6)*1e-12 + (lanes - 60)*112e9*(5.5 if short else 6)*1e-12; return replace(m, idle=w)


def ai(n=24, clk=1.5, op=1., hot=1.5, stat=1., w=STEADY):
    c = replace(machine(400, n, 2, clk), hot_bw=4*13.0*T, hot_cap=AIC.hot_cap); e = energy(400, n, w, clk, op=op, hot=hot*8e-12); return c, replace(e, static=e.static*stat + IDLE)


def usd(n): return price(400, n, 2, by=.97) + n*150 + 3000


def tab_point(a):
    c, n, name, u, pop = a; L.MACH[name] = (c, n, 'op4' if name == 'AI' else 'op8'); return L.point(((name, 'cut4' if name == 'AI' else 'gpu', pop, 36 if name == 'AI' else 72, .7, .5), u))


def make(c, n, name, pop=1.55, users=None): return [tab_point((c, n, name, u, pop)) for u in users or USERS]


def best_(name, c, n, e, net, tab, speed, mean, ctx, ps, trim=False, skip=1., extra=36, noise=.8, chunks=(2, 12)):
    """Most tok/s with every user at or above speed. Returns tok/s, users, tokens checked, W per chip, step, energy split."""
    is_ai = name == 'AI'; me = .82 if is_ai else sim.MEM; old = SV.quick_route, SV.score_ops; f = L.route(tab); SV.quick_route = f; SV.score_ops = lambda m, x: old[1](m, x)*skip; out = (0,)
    lv = [(8., mean)] if not trim else [(8., mean)] + list(curve(mean, sc=noise)[2:11:2])
    try:
        for v, kept in lv:
            d = replace(KD(mean), work=.4/v)                                   # drafting always makes the full block
            for p in ps:
                for b in GR:
                    need = KQ.dense_params/p + (KQ.expert_total + extra*92*EB + VOCAB)/n + b*(KQ.state + KQ.history(ctx))/p
                    if need > (.98*c.hot_cap if is_ai else .92*c.cap): break
                    m = MODEL[name]; q = SV.cost(m, replace(c, hot_cap=c.hot_cap*1.05) if is_ai else c, n, p, b, v, 0, ctx, d=d, e=e, mem=me)
                    if q is None: break
                    z = min((step(c, n, p, b, f, net, me, 'op4' if is_ai else 'op8', sim.FIT['ops']*c.attn/.67, v=v, ctx=ctx, work=d.work, chunks=k, names=True) for k in chunks), key=lambda x: x[0])
                    J = q[1] - e.static*q[0] + 2*b*v*VOCAB/p*e.op16*.5; t = max(z[0], J/(e.cap - e.static - net.idle))
                    if kept/t < speed: break
                    tps = b*(n//p)*kept/t
                    if tps > out[0]: out = (tps, b*(n//p), v, J/t + e.static + net.idle, t, p, b, z[0])
    finally: SV.quick_route, SV.score_ops = old
    return out


def bill(c, n, e, net, tab, r, ctx, skip=1.):
    """kW at the wall for each use."""
    tps, u, v, W, t, p, b, _ = r; F_ = b*(v + .4); tok, seen, _ = L.route(tab)(896, 16, n, F_*n/p); m = KQ; o8, o4 = e.op16*.5, e.op16*.25; k = n*LOSS/1e3/t
    d = {'non-expert compute': 2*F_*m.dense_params/p*o8 + 2*b*v*VOCAB/p*o8, 'expert compute': 92*F_*n/p*16/n*2*EP*o4, 'history compute': b*v*SV.score_ops(m, ctx)*skip/p*o8,
         'expert reads': 92*seen*EB*e.hot, 'other memory': (m.dense_params + 2*b*m.state + b*m.history(ctx))/p*e.hot, 'chip idle': e.static*t, 'links': net.idle*t}
    d = {a: x*k for a, x in d.items()}; d['boards, host, cooling'] = LOSS*(FIXED + PER_MOD*n)/1e3; return d


def show(lab, res, cost, wallw=None):
    print(f'{lab:44s}', ' | '.join(f'{x[0]:6.0f} {x[1]:4d}u v{x[2]:.1f} {x[0]/cost*1e3:4.0f}/k$' + (f' {wall(x[3], wallw)/x[0]:.2f}J' if wallw else '') if x[0] else 'none' for x in res), flush=True)


def row(a):
    lab, n, clk, kw, short, trim, skip, noise, pop = a; c, e = ai(n, clk, **kw); net = link(n, short); tab = make(c, n, 'AI', pop)
    return lab, n, [best_('AI', c, n, e, net, tab, s, m, x, (6,), trim, skip, noise=noise) for _, s, m, x in CASES], a


def rubin(a):
    lab, k, trim, skip = a; tab = make(RB, 72, 'Rubin'); return lab, [best_('Rubin', RB, 72, NOCAP, gpu(k), tab, s, m, x, (2, 4, 8, 12, 24, 36), trim, skip, extra=72) for _, s, m, x in CASES]


if __name__ == '__main__':
    R = lambda lab, n=24, clk=1.5, kw={}, short=True, trim=True, skip=SKIP, noise=.8, pop=1.55: (lab, n, clk, kw, short, trim, skip, noise, pop)
    jobs = [R('LINK v1 design', short=False, trim=False, skip=1.), R('+ short-reach board links', trim=False, skip=1.), R('+ check only likely drafts', skip=1.), R('+ skip unimportant history')]
    jobs += [R(f'  {n} modules, {clk} GHz', n, clk) for n in (24, 30, 36, 42) for clk in (.9, 1.1, 1.3, 1.5)]
    print('tok/s, users, tokens checked per step, tok/s per k$, J per token at the wall, for:', ' | '.join(x[0] for x in CASES))
    with ProcessPoolExecutor() as p:
        a, r = p.map(row, jobs), p.map(rubin, [('Rubin today, no savings', 1., False, 1.), ('Rubin today, same savings', 1., True, SKIP), ('Rubin half delay, same savings', .5, True, SKIP)])
        for lab, n, z, q in a:
            show(lab, z, usd(n), n)
            if not lab.startswith('  '):
                c, e = ai(n, q[2]); tab = make(c, n, 'AI')
                for i in (0, 4): print('      ', CASES[i][0], {k: round(float(x), 1) for k, x in bill(c, n, e, link(n, q[4]), tab, z[i], CASES[i][3], q[6]).items()})
        for lab, z in r: show(lab, z, Rusd)
