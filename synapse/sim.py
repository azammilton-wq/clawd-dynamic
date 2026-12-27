"""SYNAPSE decode simulator: one generation step, layer by layer, slowest rank sets the pace.
Labels: S sourced, A assumed, F fitted in calibrate(). Units: bytes, seconds, FLOP. See SIMULATOR.md."""
import functools
from dataclasses import dataclass, replace
import numpy as np


@dataclass(frozen=True)
class Model:                       # S: official config.json files
    name: str; h: int; layers: int; dense_first: int; dense_ffn: int
    nexp: int; topk: int; exp_in: int; exp_mid: int; shared: int
    mla: int; heads: int; qrank: int; kvrank: int; rope: int; vocab: int
    kda: int = 0; kda_heads: int = 0; hd: int = 128
    exp_bytes: float = 1.; dense_bytes: float = 2.; kv_bytes: float = 2.; state_bytes: float = 4.
    exp_ops: str = 'op8'; dense_ops: str = 'bf16'

    @property
    def expert(s): return 3*s.exp_in*s.exp_mid
    @property
    def moe_layers(s): return s.layers - s.dense_first
    @property
    def p_mla(s):
        gate = s.h*s.heads*s.hd if s.kda else 0
        return s.h*s.qrank + s.qrank*s.heads*(s.hd + 64) + s.h*(s.kvrank + s.rope) + s.kvrank*s.heads*2*s.hd + s.h*s.heads*s.hd + gate
    @property
    def p_kda(s): return 5*s.h*s.kda_heads*s.hd + 129*s.h + s.hd*s.kda_heads*s.hd if s.kda else 0
    @property
    def p_side(s): return 3*s.h*s.exp_mid*s.shared + s.h*s.nexp + (2*s.h*s.exp_in if s.exp_in != s.h else 0)
    @property
    def dense_params(s): return s.mla*s.p_mla + s.kda*s.p_kda + s.moe_layers*s.p_side + s.dense_first*3*s.h*s.dense_ffn
    @property
    def total(s): return s.dense_params + s.moe_layers*s.nexp*s.expert + 2*s.vocab*s.h
    @property
    def active(s): return s.dense_params + s.moe_layers*s.topk*s.expert + s.vocab*s.h
    @property
    def expert_total(s): return s.moe_layers*s.nexp*s.expert*s.exp_bytes
    @property
    def state(s): return s.kda*s.kda_heads*s.hd**2*s.state_bytes          # per user
    def history(s, ctx): return s.mla*(s.kvrank + s.rope)*ctx*s.kv_bytes  # per user


V3 = Model('DeepSeek-V3', 7168, 61, 3, 18432, 256, 8, 7168, 2048, 1, 61, 128, 1536, 512, 64, 129280, dense_bytes=1.)
K3 = Model('Kimi K3', 7168, 93, 1, 33792, 896, 16, 3584, 3072, 2, 24, 96, 1536, 512, 64, 163840,
           kda=69, kda_heads=96, exp_bytes=.53125, kv_bytes=1.)            # MXFP4: 4 bits + 1 byte per 32


@dataclass(frozen=True)
class Chip:
    name: str; op4: float; op8: float; bf16: float; bw: float; cap: float   # main (or only) memory
    link: float; lat: float                                                 # B/s each way, s per exchange
    attn: float = .38                                                       # share of peak ops reached in attention
    hot_bw: float = 0; hot_cap: float = 0; ovh: float = 0                   # ovh 0 = use fitted GPU value


T, P, G, U = 1e12, 1e15, 1e9, 1e-6
H100 = Chip('H100, network', 2*P, 2*P, 1*P, 3.35*T, 80*G, 50*G, 10*U, attn=.67)
GB200 = Chip('GB200', 10*P, 5*P, 2.5*P, 8*T, 186*G, 900*G, 3*U)
GB300 = Chip('GB300', 13.5*P, 4.5*P, 2.5*P, 8*T, 288*G, 900*G, 3*U)
RUBIN = Chip('Rubin', 50*P, 17*P, 8*P, 22*T, 288*G, 1800*G, 3*U)            # op8, bf16 A
# attn, S: DeepSeek FlashMLA README: 660 of 989 TFLOPS on H800, 950 of 2,500 on B200 when decoding.
# Matrix efficiency is scaled between chip generations by the same ratio (A).
MEM = .78                      # A: share of peak memory speed reached
FIT = dict(ops=.5, lap=.3, ovh=70*U)   # F: matrix efficiency, share of work that hides link traffic, delay per layer
SKEW, LINK_EFF = .5, .8                                                     # A


@functools.lru_cache(None)
def routing(nexp, topk, ranks, tokens, seed=0):
    """Busiest rank: tokens handled, and experts it must read. Greedy placement by popularity, then random traffic."""
    r = np.random.default_rng(seed); pop = np.exp(r.normal(0, SKEW, nexp)); pop /= pop.sum()
    where = np.zeros(nexp, int); load = np.zeros(ranks); cnt = np.zeros(ranks); room = -(-nexp//ranks)
    for e in np.argsort(-pop):
        i = np.argmin(np.where(cnt < room, load, 9)); where[e] = i; load[i] += pop[e]; cnt[i] += 1
    p = np.minimum(1, pop*topk); hi, rd = [], []
    for _ in range(12):
        n = r.binomial(tokens, p); hi.append(np.bincount(where, n, ranks).max())
        rd.append(np.bincount(where, n > 0, ranks).max())
    return float(np.mean(hi)), float(np.mean(rd))


def step(m, c, n, tp, b, ctx, fit=None, detail=False):
    """Seconds for one token per user. n chips in groups of tp; b users per group. None = does not fit."""
    f = fit or FIT; groups = n//tp; ovh = c.ovh or f['ovh']
    me, oe = MEM, f['ops']
    dense = m.dense_params*m.dense_bytes/tp; experts = m.expert_total/n*1.02
    state, hist = b*m.state/tp, b*m.history(ctx)/tp
    # placement, most-read bytes first: user state, dense weights, history, experts
    left, hot = c.hot_cap*.95, {}
    for k, v in (('state', state), ('dense', dense), ('hist', hist), ('exp', experts)):
        hot[k] = min(1, left/v) if v and c.hot_bw else 0; left = max(0, left - v*hot[k])
    if (dense + experts + state + hist) > .92*(c.cap + c.hot_cap): return None
    def read(k, v):                                           # both memories work at the same time
        a = v*(1 - hot[k])/(c.bw*me)
        return max(a, v*hot[k]/(c.hot_bw*me)) if c.hot_bw else a
    op = lambda k: getattr(c, k)*oe*c.attn/.67
    tok, seen = routing(m.nexp, m.topk, n, b*groups)
    L = m.layers; out = {}
    out['dense'] = max(read('dense', dense), 2*b*m.dense_params/tp/op(m.dense_ops))
    out['state'] = read('state', 2*state) if state else 0     # read and written back
    out['history'] = max(read('hist', hist), 2*b*m.mla*m.heads*ctx*(2*m.kvrank + m.rope)/tp/(getattr(c, m.dense_ops)*c.attn))
    out['experts'] = m.moe_layers*max(read('exp', seen*m.expert*m.exp_bytes), 2*tok*m.expert/op(m.exp_ops))
    wire = m.moe_layers*(b/tp)*min(m.topk, n)*m.exp_in*3*(1 - 1/n)/(c.link*LINK_EFF)   # 8-bit out, 16-bit back
    sync = 0
    if tp > 1: sync = 2*L*(c.lat + 2*b*m.h*2/tp*(1 - 1/tp)/(c.link*LINK_EFF))
    work = sum(out.values()); out['links'] = max(0, wire - f['lap']*work) + sync + 2*m.moe_layers*c.lat*(n > tp)
    out['overhead'] = L*ovh
    t = sum(out.values()); return (t, out, hot) if detail else t


# published decode results: model, chip, chips, tp, users per group, context, tokens/s per user
FITTED = [('SGLang 72 H100', V3, H100, 72, 1, 256, 2050, 2785/256),
          ('SGLang 48 GB200', replace(V3, exp_bytes=.5625, dense_bytes=1., exp_ops='op4', dense_ops='op8', kv_bytes=1.), GB200, 48, 1, 1408, 2050, 13386/1408),
          ('vLLM K3 8 GB300', K3, GB300, 8, 8, 1, 8700, 111)]
HELD = [('vLLM K3 16 GB300', K3, GB300, 16, 16, 1, 8700, 118),
        ('SGLang 48 GB200, 768 users', FITTED[1][1], GB200, 48, 1, 768, 2050, .9*13386/768),
        ('DeepSeek profile 128 H800', V3, H100, 128, 1, 128, 4096, 18598/8/128),
        ('DeepSeek production 144 H800', V3, H100, 144, 1, 88, 4989, 21)]
# Not used: vLLM's 13 to 16 ms K3.1 step on Rubin, because it includes verifying drafted tokens.


def calibrate():
    from scipy.optimize import least_squares
    def err(x):
        f = dict(ops=x[0], lap=x[1], ovh=x[2]*U)
        return [np.log(1/step(*r[1:7], fit=f)/r[7]) for r in FITTED]
    s = least_squares(err, (.4, .3, 60), bounds=((.1, 0, 5), (.95, 1, 150)))
    FIT.update(ops=s.x[0], lap=s.x[1], ovh=s.x[2]*U); return s


calibrate()
if __name__ == '__main__':
    for m in (V3, K3):
        print(f'{m.name}: total {m.total/1e9:.0f}B active {m.active/1e9:.0f}B experts {m.expert_total/1e12:.2f} TB '
              f'state/user {m.state/1e6:.0f} MB history/user 8K {m.history(8192)/1e6:.0f} MB')
    print({k: round(float(v), 7) for k, v in FIT.items()})
    for lab, rows in (('fitted', FITTED), ('held out', HELD)):
        for r in rows:
            t, d, _ = step(*r[1:7], detail=True)
            print(f'{lab:9s}{r[0]:32s} sim {1/t:6.1f} real {r[7]:6.1f} tok/s/user  error {100*(1/t/r[7] - 1):+4.0f}%  ms', {k: round(float(v)*1e3, 1) for k, v in d.items()})
