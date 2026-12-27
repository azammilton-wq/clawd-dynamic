"""Coding-agent sessions on one box: how much idle chat to keep, where, and what a lost chat costs. S sourced, A assumed.
Step = one model call. Prompt text and output of a step both pass through the model; a lost chat passes through it again in full."""
import json, math, os, sys
import numpy as np
from concurrent.futures import ProcessPoolExecutor
D = os.path.dirname(os.path.abspath(__file__)); P_ = json.load(open(D + '/passes.json'))      # machine seconds per pass = a + b*tokens in the chat, for output and for prompt text
STATE, TOK = .434e9, 24*576.                                                   # bytes per chat (recurrent state, 32-bit) and per token (8-bit history)
SHARED = 20000                                                                # A: system prompt and tool list, one copy for everybody, never lost
START, LIMIT, KEEP = 25000, 200000, 40000                                      # A: tokens at the first call; summarise at LIMIT down to KEEP
BASE = 251.6e3 - 24*128*15.2                                                  # box parts cost without capacity memory
# medians and log spreads. S: steps per turn 3 / P90 16, turns 3 / 19 (Copilot); output 215 / 1.3K, new text 800 / 3.7K, tool 0.3 s / 13.6 s (TraceLab).
MIX = {'TraceLab': dict(user=84., us=2.1), 'Copilot': dict(user=442., us=2.0)}  # S: user pause, median 1.4 and 7.4 min


def make(n, mix, seed=1, scale=1.):
    """n sessions as arrays, one row per step: session, pause before it, new tokens, output, chat length before the step."""
    r = np.random.default_rng(seed); ln = lambda med, s, k: med*np.exp(s*r.standard_normal(k)); turns = np.maximum(1, np.round(ln(3, 1.39, n))).astype(int).clip(max=400); tsess = np.repeat(np.arange(n), turns)
    steps = np.maximum(1, np.round(ln(3, 1.3, turns.sum()))).astype(int).clip(max=300); s = np.repeat(tsess, steps); N = len(s); first = np.zeros(N, bool); first[np.r_[0, np.cumsum(steps)[:-1]]] = True
    gap = np.where(first, ln(mix['user'], mix['us'], N), np.minimum(ln(.3, 2.98, N), 3600)); begin = np.r_[True, s[1:] != s[:-1]]; gap[begin] = np.inf
    new = np.minimum(ln(800, 1.2, N), 50000); out = np.minimum(ln(215, 1.37, N), 16000); new[begin] = START*scale*np.exp(.6*r.standard_normal(begin.sum())); ctx = np.zeros(N); redo = np.zeros(N)
    c = 0.
    for i in range(N):
        if begin[i]: c = 0.
        elif c + new[i] + out[i] > LIMIT: redo[i] = c; c = KEEP
        ctx[i] = c; c += new[i] + out[i]
    last = np.r_[begin[1:], True]; return dict(s=s, gap=gap, new=new, out=out, ctx=ctx, begin=begin, last=last, redo=redo)


def work(x, miss, who='AI'):
    """Machine seconds per step. A lost chat reads its whole prompt again at half its final length on average."""
    (ao, bo), (ap, bp) = P_[who]['output'], P_[who]['prompt']; end = x['ctx'] + x['new']; lost = np.maximum(0, x['ctx'] - SHARED)
    return x['new']*(ap + bp*(x['ctx'] + x['new']/2)) + x['out']*1.45*(ao + bo*(end + x['out']/2)) + miss*lost*(ap + bp*(x['ctx'] + SHARED)/2)      # 1.45: passes per output token with drafting


def size(c): return STATE + TOK*np.maximum(0, c - SHARED)


def steady(x, c1, c2=0., busy=.92, load=None):
    """Least-recently-used memory of c1 bytes and disk of c2 bytes. Finds the steps/s the box can sustain. Returns a dict."""
    nxt = np.r_[x['gap'][1:], np.inf]; nxt[x['last']] = np.inf; full = size(x['ctx'] + x['new'] + x['out']); serve = x['out']/600 + .1; N = len(nxt)
    def keep(T): return np.mean(full*(np.minimum(nxt, T) + serve))             # byte-seconds held per step
    T1 = T2 = 0.
    def solve(lam, cap, a=0.):
        if cap <= 0: return a
        f = lambda T: lam*(keep(T) - (keep(a) if a else 0)); l, h = max(a, 1e-3), 1e7
        if f(h) < cap: return h
        for _ in range(45): m = math.sqrt(l*h); l, h = (m, h) if f(m) < cap else (l, m)
        return l
    lam = 20.
    for _ in range(40):
        T1 = solve(lam, c1); T2 = solve(lam, c2, T1) if c2 else T1; miss = (x['gap'] > T2) & ~x['begin']; w = work(x, miss).mean(); z = load or busy/w; lam = math.sqrt(lam*z)
    disk = (x['gap'] > T1) & (x['gap'] <= T2) & ~x['begin']; read = lam*np.mean(size(x['ctx'])*~miss*~x['begin']); grown = x['new'] + x['out']
    write = lam*np.mean(STATE + TOK*grown); moved = lam*np.mean(((nxt > T1) & (T2 > T1))*(STATE + TOK*np.minimum(x['ctx'] + grown, 7*np.mean(grown[~x['begin']]))))      # to disk: state and what the last turn added
    return dict(steps=lam, out=lam*x['out'].mean(), miss=miss.sum()/(~x['begin']).sum(), T1=T1, T2=T2, live=lam*(np.where(np.isfinite(nxt), np.minimum(nxt, 3600), 0) + serve).mean(), read=read, write=write, disk_write=moved, disk_hits=disk.sum()/(~x['begin']).sum(), ctx=np.average(x['ctx']), used=w*lam)


def replay(x, lam, c1, seed=2):
    """Event by event check of the formula. Sessions start at random times on a loop of length H, so long chats are neither cut off nor missing."""
    from collections import OrderedDict
    r = np.random.default_rng(seed); S = x['s'][-1] + 1; H = len(x['s'])/lam; serve = x['out']/600 + .1; dt = np.where(x['begin'], 0, x['gap']) + np.r_[0, serve[:-1]]*~x['begin']; cs = np.cumsum(dt)
    t = r.uniform(0, H, S)[x['s']] + cs - cs[x['begin']][x['s']]; full = size(x['ctx'] + x['new'] + x['out']); T = []; I = []; K = []
    for k in range(-int(t.max()/H) - 1, 2): u = t + k*H; m = (u >= -H) & (u < 2*H); T.append(u[m]); I.append(np.flatnonzero(m)); K.append(np.full(m.sum(), k))
    T, I, K = map(np.concatenate, (T, I, K)); lru = OrderedDict(); used = 0.; h = miss = 0
    for q in np.argsort(T):
        i = I[q]; k = (x['s'][i], K[q]); inside = T[q] > H and not x['begin'][i]
        if k in lru: used -= lru.pop(k); h += inside
        else: miss += inside
        lru[k] = full[i]; used += full[i]
        while used > c1: used -= lru.popitem(last=False)[1]
    return miss/(h + miss)


DWPD, BACKUP = 3., 3.                                                          # S-type rating: full writes per day for five years; TB: two copies of the weights on disk


def cost(gb, tb=0, usd=15.2, ssd=750): return BASE + gb*usd + tb*ssd


def row(a):
    """One configuration. tb: disk for chats. Disk bought is that plus the weights, or more if wear needs it."""
    lab, mix, gb, tb, k = a; k = dict(k); global STATE; old = STATE; STATE = k.pop('state', STATE); x = make(k.pop('n', 3000), MIX[mix], scale=k.pop('scale', 1.)); x['out'] = x['out']*k.pop('long', 1.); usd, ssd = k.pop('usd', 15.2), k.pop('ssd', 750)
    z = steady(x, gb*1e9*.92, tb*1e12*.9, **k); STATE = old; buy = max(tb + BACKUP, z['disk_write']*86400/1e12/DWPD) if tb else (BACKUP if gb < 3000 or lab != 'old plan' else 0); return lab, mix, gb, tb, z, cost(gb, buy, usd, ssd), buy


def show(r):
    lab, mix, gb, tb, z, c, buy = r; f = lambda s: 'none' if s < .01 else (f'{s:.0f} s' if s < 120 else f'{s/60:.0f} min' if s < 7200 else f'{s/3600:.0f} h')
    print(f"{lab:30s} {mix:8s} {gb/1e3:4.1f} TB + {buy:4.0f} TB disk ${c/1e3:.0f}k | {z['steps']:5.1f} steps/s {z['out']:6.0f} out tok/s {z['out']/c*1e3:5.1f}/k$ | lost {z['miss']*100:5.2f}% kept {f(z['T1'])}, {f(z['T2'])} | {z['live']:5.0f} open chats | read {z['read']/1e9:3.0f} write {z['write']/1e9:3.0f} GB/s, disk {z['disk_write']*86400/1e12:4.0f} TB/day, hits {z['disk_hits']*100:4.1f}%", flush=True)


if __name__ == '__main__':
    x = make(6000, MIX['TraceLab']); q = ~x['begin']; print('steps', len(x['s']), 'mean output', x['out'].mean().round(), 'mean new text', x['new'][q].mean().round(), 'chat length median, mean', np.median(x['ctx']).round(), x['ctx'].mean().round())
    J = [('old plan: 3 TB, half weights', m, 1572, 0, {}) for m in MIX] + [('memory only', m, g, 0, {}) for m in MIX for g in (0, 1536, 3072, 6144, 9216)] + [('memory and disk', m, g, d, {}) for m in MIX for g in (768, 1536, 3072, 6144) for d in (28, 58)]
    B = (1536, 58); J += [(l, m, *B, k) for l, k in (('state kept at 16 bits', dict(state=.217e9)), ('disk price doubled', dict(ssd=1500)), ('memory at $30/GB', dict(usd=30)), ('memory at $8/GB', dict(usd=8)), ('first prompt twice as long', dict(scale=2.)), ('outputs three times longer', dict(long=3.)), ('box 50% loaded', dict(busy=.46))) for m in MIX]
    with ProcessPoolExecutor(4) as p:
        for r in p.map(row, J): show(r)
    for m in MIX:                                                             # Rubin never loses a chat here (its rack memory is taken as large enough and already in its price)
        x = make(3000, MIX[m])
        for w in ('Rubin today', 'Rubin, half delay'): lam = .92/work(x, 0, w).mean(); print(f"{w:18s} {m}: {lam:.1f} steps/s, {lam*x['out'].mean():.0f} out tok/s, {lam*x['out'].mean()/P_['Rubin cost']*1e3:.1f}/k$")
