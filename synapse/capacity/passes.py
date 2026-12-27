"""Machine time for one token pass, at several chat lengths, on AI-1K and Rubin: output passes (400 tok/s per user) and prompt passes (blocks of text, no speed rule per user). Writes passes.json."""
import json, os, sys
CAP_DIR = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, CAP_DIR + '/../power')
from box import *
CTX = (32768, 65536, 100000, 160000, 256000); LONGEST = {'AI': 5e-3, 'Rubin': 10e-3}      # A: longest step carrying prompt text. 5 ms plus a 3 ms output step keeps others at 400 tok/s; Rubin gets 10 because its delay does not fit in 5


def prompt(name, c, n, e, net, tab, ctx, ps, loss=1.):
    """Best passes/s for prompt text: b chats per group, v tokens each."""
    is_ai = name == 'AI'; me = .82 if is_ai else sim.MEM; old = SV.quick_route, SV.score_ops; f = L.route(tab); SV.quick_route = f; SV.score_ops = lambda m, x: old[1](m, x)*SKIP; out = (0,)
    try:
        for p in ps:
            for b in (1, 2, 4, 8):
                for v in (32, 64, 128, 256, 512, 1024, 2048):
                    q = SV.cost(MODEL[name], replace(c, hot_cap=c.hot_cap*1.05) if is_ai else c, n, p, b, v, 0, ctx, e=e, mem=me)
                    if q is None: continue
                    z = min(step(c, n, p, b, f, net, me, 'op4' if is_ai else 'op8', sim.FIT['ops']*c.attn/.67, v=v, ctx=ctx, work=0., chunks=k, names=True)[0] for k in (2, 6, 12)); J = q[1] - e.static*q[0]; t = max(z, J/(e.cap - e.static - net.idle))
                    if t < LONGEST[name] and b*(n//p)*v/t > out[0]: out = (b*(n//p)*v/t, p, b, v, t)
    finally: SV.quick_route, SV.score_ops = old
    return out


def one(a):
    who, x = a
    if who == 'AI':
        c, e = chip(); e = replace(e, cap=((STEADY/LOSS - FIXED)/24 - BOARD)*.88); net = link(24, True); net = replace(net, stage=net.stage + 150e-9); n, ps, ex = 24, (6,), 36
    else: c, e, net, n, ps, ex = RB, NOCAP, gpu(1. if who == 'Rubin today' else .5), 72, (4, 8, 12, 24, 36), 72
    name = 'AI' if who == 'AI' else 'Rubin'; tab = make(c, n, name); r = best_(name, c, n, e, net, tab, 400, 3.23, x, ps, True, SKIP, extra=ex)
    return who, x, r[1]*(r[2] + .4)/r[4] if r[0] else 0, prompt(name, c, n, e, net, tab, x, ps)


if __name__ == '__main__':
    out = {}
    with ProcessPoolExecutor() as p: R = list(p.map(one, [(w, x) for w in ('AI', 'Rubin today', 'Rubin, half delay') for x in CTX]))
    for w in ('AI', 'Rubin today', 'Rubin, half delay'):
        r = [q for q in R if q[0] == w and q[2]]; x = np.array([q[1] for q in r], float); f = lambda y: [float(z) for z in np.polyfit(x, 1/np.array(y), 1)[::-1]]; out[w] = dict(output=f([q[2] for q in r]), prompt=f([q[3][0] for q in r]))
        for q in r: print(f'{w:18s} {q[1]:7d} tokens: output {q[2]:8.0f} passes/s, prompt {q[3][0]:8.0f} (groups of {q[3][1]}, {q[3][2]} x {q[3][3]} tokens, {q[3][4]*1e3:.1f} ms)  fit {1/(out[w]["output"][0] + out[w]["output"][1]*q[1]):.0f} {1/(out[w]["prompt"][0] + out[w]["prompt"][1]*q[1]):.0f}')
    out['Rubin cost'] = float(Rusd); json.dump(out, open(CAP_DIR + '/passes.json', 'w'), indent=1)
