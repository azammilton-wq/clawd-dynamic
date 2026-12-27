"""AI-1 on Kimi K3, 8K context, no speculative decoding. Uses sim.py; prices from feasibility.py."""
from dataclasses import replace
from sim import *
import feasibility as F
KQ = replace(K3, dense_bytes=1., dense_ops='op8')     # non-expert weights at 8 bits on every machine
CTX = 8192


def module(layers=2, compute=1., ovh=5*U, link=200*G, hot=1., cold=1.2, eff=.5):
    """4 dies of 150 mm2. v1: 629 TOPS INT4 per die, halved for 8-bit activations, quartered for 8x8 bit."""
    return Chip('AI-1', 1.26*P*compute, .63*P*compute, .05*P, cold*T, 128*G, link, 1*U, attn=eff,
                hot_bw=20*T*hot, hot_cap=15*G*layers, ovh=ovh)


def mod_cost(layers=2, compute=1.):
    return 4*(F.dies(150)*compute + layers*(3.75*30 + 10))/.9**layers + 128*15.2 + 400


GRID = sorted({int(round(1.18**i)) for i in range(48)})
def best(c, n, speed, ctx=CTX, m=KQ):
    """Highest total tokens/s with every user at or above `speed`. Returns total, users, tp."""
    r = (0, 0, 0)
    for tp in (1, 2, 4, 8, 16, 32, 64):
        if n % tp: continue
        for b in GRID:
            t = step(m, c, n, tp, b, ctx)
            if t is None or 1/t < speed: break
            r = max(r, (b*n/tp/t, b*n//tp, tp))
    return r


NEW = replace(GB300, ovh=FIT['ovh']/1.9)              # S: NVIDIA's later K3 kernel, 1.3 to 1.9x faster
RB = replace(RUBIN, ovh=FIT['ovh']/1.9)
if __name__ == '__main__':
    gb = F.BOX['B300 server (8)']['chips']/8; rest = F.REST
    rows = [('GB300 x8', NEW, 8, gb*8 + rest), ('GB300 x72', NEW, 72, gb*72 + 9*rest), ('Rubin x72', RB, 72, (gb + 2508)*72 + 9*rest),
            ('AI-1 as planned, 16 mod', module(), 16, 16*mod_cost() + rest),
            ('AI-1 four boxes, 64 mod', module(), 64, 64*mod_cost() + 4*rest),
            ('AI-1K 16 mod, 8 layers', module(8), 16, 16*mod_cost(8) + rest),
            ('AI-1K 32 mod, 4 layers', module(4), 32, 32*mod_cost(4) + 1.5*rest),
            ('  same, compute x3', module(4, 3), 32, 32*mod_cost(4, 3) + 1.5*rest),
            ('  same, compute x3, link x4', module(4, 3, link=800*G), 32, 32*mod_cost(4, 3) + 1.5*rest)]
    print('total tok/s (users, tp) at minimum speed per user; $k = parts cost, 3.75 GB per die per layer')
    for name, c, n, usd in rows:
        cells = []
        for s in (20, 50, 100, 200, 400):
            x, u, tp = best(c, n, s); cells.append(f'{x:8.0f} ({u},{tp})'.ljust(18) + f'{x/usd*1e3:6.0f}/k$')
        t1 = min((step(KQ, c, n, tp, 1, CTX) or 9) for tp in (1, 2, 4, 8, 16, 32) if n % tp == 0)
        print(f'{name:28s}${usd/1e3:5.0f}k one user {1/t1:5.0f} |', ' | '.join(cells))
    print('\nAI-1 as planned, where the time goes, ms (tp 16):')
    for b in (1, 16, 64):
        t, d, h = step(KQ, module(), 16, 16, b, CTX, detail=True)
        print(b, 'users', round(1/t), 'tok/s each', {k: round(float(v)*1e3, 2) for k, v in d.items()}, 'share in fast memory', {k: round(float(v), 2) for k, v in h.items()})
    print('32 modules, 4 layers, 3x compute, 100 users:', {k: round(float(v)*1e3, 2) for k, v in step(KQ, module(4, 3, link=800*G), 32, 8, 25, CTX, detail=True)[1].items()})
    print('\nSensitivity, AI-1K 32 modules 4 layers 3x compute link x4: total at 100 and 200 tok/s, one user')
    for lab, k in (('base', {}), ('delay per layer 20 us', dict(ovh=20*U)), ('delay per layer 50 us', dict(ovh=50*U)), ('stacked memory half speed', dict(hot=.5)), ('efficiency .38 like GPU', dict(eff=.38)), ('links 200 GB/s', dict(link=200*G))):
        c = module(4, 3, **{'link': 800*G, **k}); print(f'  {lab:28s}', [round(best(c, 32, s)[0]) for s in (100, 200)], round(1/min(step(KQ, c, 32, tp, 1, CTX) for tp in (8, 16, 32))))
    print('\nAttack: faster NVIDIA software (S: Rubin decode step another 1.57x faster) and 100K context, tok/s per $1k of parts')
    ai = module(4, 3, link=800*G); usd = 32*mod_cost(4, 3) + 1.5*rest; rusd = (gb + 2508)*72 + 9*rest
    fast = replace(RUBIN, ovh=FIT['ovh']/1.9/1.57)
    for ctx in (8192, 100000):
        for name, c, n, d in (('Rubin x72', RB, 72, rusd), ('Rubin x72, faster software', fast, 72, rusd), ('AI-1K', ai, 32, usd), ('AI-1K, slow case', module(4, 3, ovh=20*U, hot=.5, eff=.38), 32, usd)):
            print(f'{ctx:7d} {name:28s}', [round(best(c, n, s, ctx)[0]/d*1e3) for s in (50, 100, 200, 400)], 'one user', round(1/min(step(KQ, c, n, tp, 1, ctx) or 9 for tp in (8, 16, 32) if n % tp == 0)))
