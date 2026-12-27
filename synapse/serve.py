"""SYNAPSE serving simulator: live requests, mixed prompt and answer steps, speculative decoding, power.
Built on sim.py; its three fitted values are reused unchanged. S sourced, A assumed, F fitted, C calculated."""
import math
from dataclasses import dataclass, replace
import numpy as np
import sim
from sim import Model, Chip, V3, K3, GB300, RUBIN, T, P, G, U


@dataclass(frozen=True)
class Sparse(Model):
    """DeepSeek-V4.1-Flash, S: config.json and technical report (arXiv 2609.19969)."""
    @property
    def attn_params(s): return s.h*s.qrank + s.qrank*64*512 + s.h*512 + 8*4096*1024 + 8192*s.h
    @property
    def dense_params(s): return s.layers*(s.attn_params + 3*s.h*s.exp_mid + s.h*s.nexp)
    def history(s, ctx): return 890.*ctx + 40*128*512          # stored per user: global + 128-token window (8 bit)


V41 = Sparse('DeepSeek V4.1 Flash', 5120, 40, 0, 0, 384, 6, 5120, 2304, 1, 40, 64, 1280, 512, 64, 129280,
             exp_bytes=.53125, dense_bytes=1., kv_bytes=.53, exp_ops='op4', dense_ops='op8')
KQ = replace(K3, dense_bytes=1., dense_ops='op8')
PREFILL_SHARE = {V41.name: .5}                                  # S: prompts use only the 20 encoder layers


def score_ops(m, ctx):
    """Attention arithmetic for one token over all layers."""
    if isinstance(m, Sparse):                                   # 128 window + 512 selected, plus the index search
        near = 40*64*min(ctx, 640)*2*2*512
        return near + (3*ctx/2 + ctx + 4*min(ctx, 16384))*32*128*2
    return 2*m.mla*m.heads*ctx*(2*m.kvrank + m.rope)


def hist_read(m, ctx, v):
    """History bytes read for one user in a step that checks v tokens."""
    if isinstance(m, Sparse): return v*(40*min(ctx, 640)*512*.5625 + (2.5*ctx + 4*min(ctx, 16384))*128*.5)
    return m.history(ctx)


@dataclass(frozen=True)
class Draft:
    name: str; k: int; mean: float; delay: float; work: float   # drafted tokens, mean tokens kept per step, extra layer delays, share of a full token's work
    @property
    def q(s):
        lo, hi = 0., 1.
        for _ in range(50):
            q = (lo + hi)/2
            if sum(q**i for i in range(s.k + 1)) < s.mean: lo = q
            else: hi = q
        return q


NONE = Draft('none', 0, 1., 0, 0)
# V4.1: 3 small draft blocks on a 40-layer model (S). Kept tokens: 19%, 12% of 5 on random text (S), 4.72 on real text (S).
DS = lambda mean: Draft(f'DSpark {mean:.2f}', 5, mean, 3, 3/40)
# K3: 7 drafted, 4.73 kept on code, 2.61 on creative text (S). Delay F: 118 -> 370 tok/s means steps 1.51x longer.
KD = lambda mean: Draft(f'DSpark {mean:.2f}', 7, mean, 76, .05)


@dataclass(frozen=True)
class Energy:
    static: float; weight: float; kv: float; op16: float; link: float; cap: float; other: float
    hot: float = 0                                              # J/B in fast memory


# S: GB300 token-energy fit (arXiv 2610.28576): 200 W + 0.117 J/GB weights + 0.19 J/GB history; c term = 0.6 pJ per 16-bit op.
# 8-bit counts 0.5 and 4-bit 0.25 of a 16-bit op (DeepSeek's weighting). Links 10 pJ/bit A. 1.1 kW cap, 0.8 kW per chip for the rest, S.
EGPU = Energy(200, .117e-9, .19e-9, .6e-12, 80e-12, 1100, 800)
EAI = Energy(75, .19e-9, .19e-9, .6e-12, 80e-12, 400, 100, hot=.024e-9)   # A: 3 pJ/bit stacked, 24 cold, 100 W per die


def cost(m, c, n, tp, b, v, p, ctx, pctx=None, d=NONE, e=EGPU, f=None, mem=None, detail=False):
    """One step: b users per group each checking v tokens, plus p prompt tokens per group. Returns seconds, joules per chip."""
    f = f or sim.FIT; me = mem or sim.MEM; groups = n//tp; ovh = c.ovh or f['ovh']; ps = PREFILL_SHARE.get(m.name, 1.)
    dense = m.dense_params*m.dense_bytes/tp; stored = m.expert_total/n*1.02
    state, hist = b*m.state/tp, b*m.history(ctx)/tp
    left, hot = c.hot_cap*.95, {}
    for k, x in (('state', state), ('dense', dense), ('hist', hist), ('exp', stored)):
        hot[k] = min(1, left/x) if x and c.hot_bw else 0; left = max(0, left - x*hot[k])
    if dense + stored + state + hist > .92*(c.cap + c.hot_cap): return None
    joule = 0
    def read(k, x, j):
        nonlocal joule
        joule += x*((1 - hot[k])*j + hot[k]*e.hot)
        a = x*(1 - hot[k])/(c.bw*me); return max(a, x*hot[k]/(c.hot_bw*me)) if c.hot_bw else a
    def ops(x, kind, eff):
        nonlocal joule
        joule += x*e.op16*{'bf16': 1, 'op8': .5, 'op4': .25}[kind]
        return x/(getattr(c, kind)*eff)
    mat = f['ops']*c.attn/.67; full = b*v*(1 + d.work) + p*ps
    tok, seen, *peak = quick_route(m.nexp, m.topk, n, full*groups); ml = m.moe_layers     # peak: link load of the busiest chip
    mean_tok = full*groups*m.topk/n
    o = {}
    o['dense'] = max(read('dense', dense, e.weight), ops(2*full*m.dense_params/tp, m.dense_ops, mat))
    o['state'] = read('state', 2*state, e.kv) if state else 0
    o['history'] = max(read('hist', b*hist_read(m, ctx, v)/tp, e.kv),
                       ops((b*v*score_ops(m, ctx) + p*ps*score_ops(m, (pctx or ctx)/2))/tp, m.dense_ops, c.attn))
    o['experts'] = ml*max(read('exp', seen*m.expert*m.exp_bytes*1., e.weight), ops(2*tok*m.expert, m.exp_ops, mat))
    joule += (ml - 1)*seen*m.expert*m.exp_bytes*((1 - hot['exp'])*e.weight + hot['exp']*e.hot) + (ml*mean_tok - tok)*2*m.expert*e.op16*{'op4': .25, 'op8': .5}[m.exp_ops]
    vol = ml*(full/tp)*min(m.topk, n)*m.exp_in*3*(1 - 1/n); wire = vol/(c.link*sim.LINK_EFF)*(peak[0] if peak else 1); joule += vol*e.link
    sync = 2*m.layers*(c.lat + 2*full*m.h*2*(1 - 1/tp)/(c.link*sim.LINK_EFF)) if tp > 1 else 0    # every chip sends 2M(p-1)/p bytes
    work = sum(o.values()); o['links'] = max(0, wire - f['lap']*work) + sync + 2*ml*c.lat*(n > tp)
    o['overhead'] = (m.layers + d.delay)*ovh
    t = sum(o.values())
    if e.static + joule/t > e.cap: t2 = joule/(e.cap - e.static); o['power limit'] = t2 - t; t = t2
    joule += e.static*t
    return (t, joule, o) if detail else (t, joule)


def quick_route(nexp, topk, n, tokens):
    x = max(1, tokens); s = 1.08**round(math.log(x, 1.08)); a, r = sim.routing(nexp, topk, n, max(1, int(round(s))))
    return a*x/max(1, round(s)), r


def serve(m, c, n, tp, users, inp, out, d, e=EGPU, steps=2500, budget=8192, seed=0, f=None, mem=None, pad=True, waves=0):
    """Closed loop: a finished user is replaced at once. Each step gives every active user its drafted tokens and spends
    what is left of the token budget on waiting prompts. All groups wait for the busiest one.
    waves > 0 copies a benchmark run: waves x users requests, all sent at the start, timed until the last one ends."""
    r = np.random.default_rng(seed); g = n//tp; b = max(1, users//g); q = d.q
    need = np.zeros((g, b)); done = r.uniform(0, out, (g, b)); born = np.zeros((g, b)); first = np.full((g, b), -1.)
    clock = 0; made = 0; prompt = 0; J = 0; ttft, tpot, tm = [], [], []; start = steps//5; t0 = 0
    if waves: need[:] = inp; done[:] = 0; start = -1; steps = 10**6; queue = np.full(g, (waves - 1)*b)
    for s in range(steps):
        if s == start: t0 = clock; made = prompt = J = 0; ttft, tpot, tm = [], [], []
        active = need <= 0; nact = active.sum(1); room = np.maximum(0, budget - nact*(d.k + 1))
        # prompts first come, first served
        fed = np.zeros(g)
        for i in range(g):
            for j in np.argsort(born[i]):
                if 0 < need[i, j] < np.inf and room[i] > 0:
                    x = min(need[i, j], room[i]); need[i, j] -= x; room[i] -= x; fed[i] += x
                    if need[i, j] <= 0: first[i, j] = 1
        p = fed.max() if pad else fed.mean()
        bb = max(1, int(nact.max())); ctx = inp + (done[active].mean() if active.any() else 0)
        res = cost(m, c, n, tp, bb, d.k + 1 if active.any() else 0, p, ctx, inp, d, e, f, mem)
        if res is None: return None
        t, j = res; clock += t; J += j*n; tm.append(t); prompt += fed.sum()
        new = first == 1
        if new.any(): ttft += list(clock - born[new]); born[new] = clock; first[new] = -1; done[new] = 1; made += new.sum()
        k = 1 + (np.cumprod(r.random((g, b, d.k)) < q, 2).sum(2) if d.k else 0)
        k = np.minimum(k*active, np.maximum(0, out - done)); done += k; made += k.sum()
        fin = active & (done >= out)
        if fin.any():
            if out > 1: tpot += list((clock - born[fin])/(out - 1))
            need[fin] = inp; done[fin] = 0; born[fin] = clock
            if waves:
                for i in range(g):
                    j = np.where(fin[i])[0]; extra = j[int(queue[i]):]; queue[i] = max(0, queue[i] - len(j)); need[i, extra] = np.inf
                if np.isinf(need).all(): break
    dt = clock - t0; w = J/dt
    good = [x for x in tpot if x > 0][0 if waves else len(tpot)//5:]
    return dict(out=made/dt, total=(made + prompt)/dt, prompt=prompt/dt, tpot=np.median(good) if good else 0, p90=np.percentile(good, 90) if good else 0,
                ttft=np.median(ttft) if ttft else 0, watts=w/n, system=w + n*e.other, j_tok=(w + n*e.other)/(made/dt), step=np.mean(tm))


def band(fn, runs=40, seed=1):
    """10% to 90% range when the uncertain GPU inputs move together at random."""
    r = np.random.default_rng(seed); x = []
    for _ in range(runs):
        f = dict(ops=sim.FIT['ops']*r.uniform(.8, 1.2), lap=min(1, sim.FIT['lap']*r.uniform(.6, 1.4)), ovh=sim.FIT['ovh']*r.uniform(.6, 1.3))
        x.append(fn(f, sim.MEM*r.uniform(.85, 1.1)))
    return np.percentile(x, [10, 90])


B300 = replace(GB300, name='B300', cap=275*G)
