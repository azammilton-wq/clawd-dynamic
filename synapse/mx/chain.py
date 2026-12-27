"""LINK and control path: time of one Kimi K3 step from the real dependency chain, for AI-1K and Rubin with the same code.
Tokens move through a layer in chunks. Three resources per chip (matrix units, memory, links) each do one job at a time.
Order in a layer: attention, exchange, router and down-projection, router vote, dispatch, experts, return, up-projection, exchange."""
import math, os, sys
import numpy as np
from dataclasses import dataclass, replace
from place import *
VOCAB = KQ.vocab*KQ.h


@dataclass(frozen=True)
class Net:
    hop: float = 200e-9        # one message, sender memory to receiver memory
    near: float = 0            # B/s each way to group members; 0 = one shared pool through a switch
    far: float = 640e9         # B/s each way to everyone else (or the shared pool)
    stage: float = 175e-9      # start, pipeline drain and finish check of one operation
    route: float = 300e-9      # pick 16 of 896, choose copies, build the read lists
    serial: float = 240e-9     # 8 drafted tokens pass through the recurrent state one after another
    layer: float = 0           # extra delay per layer (GPU software)
    idle: float = 0            # W per module, links are always on
    draft: float = 30e-6       # drafting and choosing tokens, once per step
    pj: float = 48e-12         # J/B


def hop_ns(fec=50, noc=27, serdes=40, d2d=5, wire=8, margin=30): return 2*noc + 2*d2d + serdes + fec + wire + margin


def step(c, n, p, b, tab, net, me, exp_kind, eff_exp, v=8, ctx=8192, work=.05, chunks=6, sram=256e6, names=False):
    """Seconds for one step. b users per group of p chips; n chips. tab(tokens) gives (compute, reads, busiest/mean) of the busiest chip."""
    m = KQ; F_ = b*v*(1 + work); U_ = F_*n/p; C = chunks; mem = (c.hot_bw or c.bw)*me; mat = c.op8*sim.FIT['ops']*c.attn/.67
    tok, seen, peak = tab(m.nexp, m.topk, n, U_); Te = max(seen*EB/mem, 2*tok*EP/(getattr(c, exp_kind)*eff_exp))
    router, down, shared = m.h*m.nexp, m.h*m.exp_in, 3*m.h*m.exp_mid*m.shared
    M = F_*m.h*2; ex = M*(p - 1)/p/(net.near or net.far)                          # one half of an exchange, all chunks
    pair = U_*m.topk/n; mods = 1 - (1 - 1/n)**m.topk; uniq = U_*mods              # tokens that visit one chip
    lam = pair/uniq; ks = np.arange(1, 9); w = np.array([lam**k/math.factorial(k) for k in ks]); w /= w.sum()
    disp = F_*(m.exp_in/p)*n*mods*(1 - 1/n)/net.far*peak; ret = uniq*m.exp_in*2*(1 - 1/n)/net.far*peak
    ts = np.linspace(0, 1, 21); rel = (w[None]*ts[:, None]**ks).sum(1)
    T = dict(mat=0., link=0., farl=0.); fl = 'farl' if net.near else 'link'; inp = np.zeros(C); marks = []; busy = dict(att=0., exp=0., wait=0.)
    held = (m.p_kda + m.p_side)/p <= sram
    for L in range(8):
        mla = L % 4 == 3; par = m.p_mla if mla else m.p_kda
        extra = b*m.history(ctx)/m.mla/p if mla else 2*b*m.state/m.kda/p
        o = 2*F_*par/p/mat + (b*v*SV.score_ops(m, ctx)/m.mla/p/(c.op8*c.attn) if mla else 0); rd = par/p/mem
        def job(res, ready, dur): t = max(T[res], ready) + dur; T[res] = t; return t
        def swap(done):
            if p == 1: return done + net.stage
            z = np.empty(C)
            a = [job('link', x, ex/C) + net.hop + net.stage for x in done]          # sum my rows, then normalise them
            for i in range(C): z[i] = job('link', a[i], ex/C) + net.hop
            return z
        x = np.array([job('mat', inp[i], max(o/C, (rd if i == 0 or not held else 0) + extra/mem/C)) + net.stage + (0 if mla else net.serial) for i in range(C)]); x = swap(x)
        s1, rs = 2*F_*(router + down)/p/mat, (router + down)/p/mem
        s = np.array([job('mat', x[i], max(s1/C, rs if i == 0 or not held else 0)) + net.stage + (net.hop if p > 1 else 0) for i in range(C)])   # with the router vote
        sh = job('mat', T['mat'], max(2*F_*shared/p/mat, shared/p/mem))
        lists = s[-1] + net.hop + net.route                                       # chip counts swapped so every chip makes the same choice of copies
        d = [job(fl, s[i] if i < C - 1 else lists, disp/C) + net.hop for i in range(C)]
        t0 = max(lists, d[0], sh); end = max(t0 + Te, d[-1] + Te*.03); T['mat'] = end
        r = max(max(T[fl], t0 + q*(end - t0)) + (1 - g)*ret for q, g in zip(ts, rel)); T[fl] = r; r = max(r, end) + net.hop + net.stage
        u, ru = 2*F_*down/p/mat, down/p/mem
        y = np.array([job('mat', r, max(u/C, ru if i == 0 or not held else 0)) + net.stage for i in range(C)]); inp = swap(y) + net.layer
        marks.append(inp[-1])
    lay = (marks[-1] - marks[3])/4
    head = 2*U_*VOCAB/n/mat + 4*net.hop
    t = m.layers*lay + head + net.draft
    return (t, dict(layer=lay, attention=o, expert=Te, exchange=4*ex, dispatch=disp, ret=ret, head=head, bytes=(4*ex*(net.near or net.far) + (disp + ret)*net.far/peak))) if names else t


def cap(c, e, t, joule, extra): J = joule + extra; return max(t, J/(e.cap - e.static))


def score(name, tab, speed, mean, net, ps, dram=2, ctx=8192, c=None, e=None, w=STEADY, extra=36, chunks=(2, 6, 12), detail=False, op=1.):
    """Most tokens/s with every user at or above speed."""
    ai = name == 'AI'; c = c or MACH[name][0]; n = MACH[name][1]; me = .82 if ai else sim.MEM; kind = 'op4' if ai else 'op8'
    e = e or (energy(400, 24, w, 1.5, hot=1.5*8e-12, op=op) if ai else NOCAP); f = route(tab); best_ = (0,)
    old = SV.quick_route; SV.quick_route = f; hotc = c.hot_cap*dram/2 if ai else 0
    try:
        for p in ps:
            for b in GR:
                need = KQ.dense_params/p + (KQ.expert_total + extra*92*EB + VOCAB)/n + b*(KQ.state + KQ.history(ctx))/p
                if need > (.98*hotc if ai else .92*c.cap): break
                # joules: arithmetic and memory from serve.py, plus the real exchange bytes
                q = SV.cost(MODEL[name], replace(c, hot_cap=max(hotc, c.hot_cap)*1.05) if ai else c, n, p, b, 8, 0, ctx, d=KD(mean), e=e, mem=me)
                if q is None: break
                t = None
                for k in chunks:
                    z = step(c, n, p, b, f, net, me, kind, sim.FIT['ops']*c.attn/.67, ctx=ctx, chunks=k, names=True)
                    if t is None or z[0] < t[0]: t = z
                J = q[1] - e.static*q[0] + (0 if net.idle else 93*t[1]['bytes']*net.pj); tt = max(t[0], J/(e.cap - e.static - net.idle)); 
                if mean/tt < speed: break
                best_ = max(best_, (b*(n//p)*mean/tt, b*(n//p), p, n*(J/tt + e.static + net.idle), mean/tt, t[1]), key=lambda x: x[0])
    finally: SV.quick_route = old
    return best_


def gpu(k=1., hop=2.30e-6): return Net(hop=hop*k, far=RB.link*sim.LINK_EFF, stage=0, route=0, serial=0, layer=RB.ovh*k, draft=76*RB.ovh*k, pj=80e-12)
NOCAP = replace(EGPU, cap=1e6)  # Rubin runs with no power limit here. Earlier pages held it to 1,100 W, the GB300 figure, which was unfair to it.
GPU = gpu()                    # hop set so that one user gets the real 885 tok/s
# LINK v1: 96 lanes per module at 112 Gb/s (12.5 GB/s each way after coding). 5 board neighbours x 12 lanes, 18 far modules x 2 lanes.
def mesh(near=12, far=2, peers=5, n=24, lane=12.5e9, eff=.8, pjb=6., **k):
    lanes = peers*near + (n - 1 - peers)*far; return Net(idle=lanes*112e9*pjb*1e-12, near=peers*near*lane*eff, far=(n - 1)*far*lane*eff, **k)
LINK = mesh()
CASE3 = (('code 400', 400, 4.73), ('code 800', 800, 4.73), ('creative 400', 400, 2.61))

if __name__ == '__main__':
    PR = {'AI': price(400, 24, 2, by=.97) + 24*150 + 3000, 'Rubin': Rusd}                    # A: I/O chiplets 150 per module, boards and backplane 3,000
    print(f'hop {hop_ns():.0f} ns with 50 ns error correction, {hop_ns(fec=125):.0f} with Ethernet-class; near {LINK.near/1e9:.0f} GB/s, far {LINK.far/1e9:.0f}')
    ja, jr = ('AI', 'cut4', 1.55, 36, .7, .5), ('Rubin', 'gpu', 1.55, 72, .7, .5); tabs = tables([ja, jr]); P6 = (6,)
    tiny = lambda *a: (1.6, 1.6, 1)
    solo = lambda nt, **k: 4.73/step(AIC, 24, 6, 1, tiny, nt, .82, 'op4', .373, chunks=1, **k)
    print('Rubin, one user:', round(4.73/step(RB, 72, 8, 1, tiny, GPU, sim.MEM, 'op8', .373, chunks=1)), 'tok/s (real 885)'); print('AI-1K, one user, code:', round(solo(LINK)), 'tok/s')
    z = replace(LINK, hop=0, stage=0, route=0, serial=0, draft=0)
    print('fixed delay per step, one user, ms:', round((4.73/solo(LINK) - 4.73/solo(z))*1e3, 2), '| per layer us:', round((4.73/solo(LINK) - 4.73/solo(z) - 30e-6)/93*1e6, 2))
    def show(lab, nm, tab, net, ps, **k):
        q = [score(nm, tabs[tab], s, m, net, ps, **k) for _, s, m in CASE3]
        print(f'{lab:46s}', ' | '.join(f'{x[0]:7.0f} {x[1]:4d}u p{x[2]} {x[0]/PR[nm]*1e3:4.0f}/k$' + (f' {wall(x[3]/24, 24)/1e3:4.1f}kW' if nm == 'AI' else '') if x[0] else 'none' for x in q)); return q
    print('tok/s, users, group size, tok/s per k$ at: code 400 | code 800 | creative 400'); allp = (1, 2, 4, 8, 12, 24, 36, 72)
    show('Rubin, today (885 one user)', 'Rubin', jr, GPU, allp); show('Rubin, all delays halved', 'Rubin', jr, gpu(.5), allp); show('Rubin, all delays a quarter', 'Rubin', jr, gpu(.25), allp)
    q = show('AI-1K, LINK v1 mesh', 'AI', ja, LINK, P6)
    print('      layer parts, us:', {k: round(float(x)*1e6, 1) for k, x in q[0][5].items() if k != 'bytes'}, '| link power per module W', round(LINK.idle))
    for lab, net, k in (('128 lanes through a switch, +250 ns', Net(far=1.28e12, hop=450e-9, idle=128*112e9*6e-12*2), {}), ('mesh, 1 far lane', mesh(far=1), {}), ('mesh, 9 near lanes', mesh(near=9), {}), ('mesh, 18 near lanes', mesh(near=18), {}), ('mesh, 14 near lanes', mesh(near=14), {}), ('mesh, 24 near lanes', mesh(near=24), {}), ('mesh, 3 far lanes', mesh(far=3), {}), ('no streaming (1 chunk)', LINK, dict(chunks=(1,))),
            ('groups of 4, board of 4', mesh(near=19, peers=3), dict(ps=(4,))), ('groups of 8, board of 8', mesh(near=9, peers=7), dict(ps=(8,))), ('hop 400 ns', replace(LINK, hop=400e-9), {}), ('hop 1 us', replace(LINK, hop=1e-6), {}), ('hop 2 us', replace(LINK, hop=2e-6), {}), ('every stage start/finish 1 us', replace(LINK, stage=1e-6), {}),
            ('software in the loop, +5 us per layer', replace(LINK, layer=5e-6), {}), ('software in the loop, +10 us', replace(LINK, layer=1e-5), {}), ('software in the loop, +20 us', replace(LINK, layer=2e-5), {}), ('drafting 200 us', replace(LINK, draft=2e-4), {}), ('links at 10 pJ/bit', mesh(pjb=10), {}), ('burst 28.5 kW', LINK, dict(w=BURST))):
        show(lab, 'AI', ja, net, k.pop('ps', P6), **k)
    show('100K chats: AI-1K', 'AI', ja, LINK, P6, ctx=100000); show('100K chats: Rubin', 'Rubin', jr, GPU, allp, ctx=100000)
    # error correction: light code with resends against a stronger code without
    r = np.random.default_rng(0); per = 23*24
    for size in (1e6, 5e6, 13e6):
        k = r.poisson(size/23/256*5e-6, (20000, per)); print(f'light code, {size/1e6:.0f} MB per module: exchange hit by a resend {np.mean(k.max(1) > 0)*100:.0f}%, mean loss {np.mean(k.max(1))*2*hop_ns(fec=3):.0f} ns; stronger code costs 47 ns every time')
