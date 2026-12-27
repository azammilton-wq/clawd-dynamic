"""Expert traffic: uneven popularity, users with their own tastes, placement, copies. S sourced, A assumed, C calculated.
Two spreads (sigma of log-normal): POP across experts for all users together, TASTE for one user against the average (A)."""
import functools, math, sys
import numpy as np
TASTE = .7
STALE = .5                                     # placement works from popularity that is out of date by this much; set to match 1.22x


def chances(w, k):
    """Chance that each expert is among the k picked by one token. w: rows are users."""
    c = np.full((len(w), 1), float(k)); w = w/w.sum(1, keepdims=True)
    for _ in range(9):
        p = 1 - np.exp(-c*w); c *= (k/p.sum(1, keepdims=True))**1.5
    return 1 - np.exp(-c*w)


class Layer:
    """One model layer: long-run popularity, and where copies of the experts are kept."""
    def __init__(s, r, E, k, pop, ranks, extra, a, b, tokens, aware=True):
        s.r, s.E, s.k = r, E, k; s.log = r.normal(0, pop, E); s.a, s.b = a, b
        s.avg = chances(np.exp(s.log + r.normal(0, TASTE, (80, E))), k).mean(0); s.ranks = ranks
        n = np.ones(E, int); known = s.avg*np.exp(r.normal(0, STALE, E)); use = b*np.minimum(1, known*k/known.sum())*tokens   # seconds of work, as believed
        for _ in range(extra):
            e = np.argmax(np.where(n < ranks, use/n, -1)); n[e] += 1
        room = np.full(ranks, -(-(E + extra)//ranks)); t = np.zeros(ranks); s.where = [None]*E
        for e in (np.argsort(-use/n) if aware else range(E)):
            free = room > 0
            if aware: pick = np.argsort(np.where(free, t, 1e9))[:n[e]]
            else: pick = [e*ranks//E]
            pick = [q for q in pick if room[q] > 0]; s.where[e] = np.array(pick); room[pick] -= 1; t[pick] += a*min(1, use[e]/b) + use[e]/len(pick)

    def step(s, users, v):
        """One step. Returns tokens and expert reads per rank."""
        v, users = v*max(1, users/120), min(users, 120)                   # beyond 120 users, taste averages out
        p = chances(np.exp(s.log + s.r.normal(0, TASTE, (users, s.E))), s.k); cnt = s.r.binomial(max(1, round(v)), p).sum(0)*(v/max(1, round(v)))
        tok, rd = np.zeros(s.ranks), np.zeros(s.ranks)
        for e in sorted(np.nonzero(cnt)[0], key=lambda e: (len(s.where[e]) > 1, -cnt[e])):
            w = s.where[e]
            if len(w) == 1: tok[w[0]] += cnt[e]; rd[w[0]] += 1; continue
            o = w[np.argsort(np.maximum(s.a*(rd[w] + 1), s.b*tok[w]))]; pick = None         # use as many copies as finish soonest
            for j in range(1, len(o) + 1):
                q = o[:j]; top = max((tok[q].sum() + cnt[e])/j, tok[q].max()); end = max(s.b*top, s.a*(rd[q].max() + 1))
                if pick is None or end < pick[0]*.999: pick = (end, q)
            q = pick[1]; tok[q] += (tok[q].sum() + cnt[e])/len(q) - tok[q] if (tok[q].sum() + cnt[e])/len(q) >= tok[q].max() else cnt[e]/len(q); rd[q] += 1
        return tok, rd, cnt


def layer_time(E, k, pop, ranks, extra, a, b, users, v, layers=8, steps=2, seed=0, aware=True, group=1):
    """Mean over layers of the slowest rank's time; a: seconds per expert read, b: seconds per token. Also mean reads per rank, busiest/mean tokens."""
    r = np.random.default_rng(seed); T, R, I = [], [], []
    for _ in range(layers):
        L = Layer(r, E, k, pop, ranks, extra, a, b, users*v, aware)
        for _ in range(steps): t, d, _ = L.step(users, v); T.append(np.maximum(a*d, b*t).max()); R.append(d.mean()); t = t.reshape(-1, group).sum(1); I.append(t.max()/t.mean())
    return float(np.mean(T)), float(np.mean(R)), float(np.mean(I))


def v4_flash(pop, extra=0, aware=False, layers=43):
    """DeepSeek-V4-Flash: 256 experts, 6 picked, 16 ranks. Returns hottest/mean expert, share of the top 8, busiest/mean rank."""
    r = np.random.default_rng(1); q = []
    for _ in range(layers):
        L = Layer(r, 256, 6, pop, 16, extra, 0, 1, 1000, aware); t, d, c = L.step(400, 8); q.append((L.avg.max()/L.avg.mean(), np.sort(L.avg)[-8:].sum()/L.avg.sum(), t.max()/t.mean()))
    return np.mean(q, 0)


if __name__ == '__main__':
    print('V4-Flash measured: hottest 19.2x mean, top 8 take 31.3%, busiest rank 2.15x, 1.22x with 32 copies')
    for s in (.5, 1., 1.55, 2.): a = v4_flash(s); b = v4_flash(s, 32, True); print(f'  spread {s}: hottest {a[0]:.1f}x, top 8 {a[1]*100:.1f}%, busiest rank {a[2]:.2f}x, with 32 copies {b[2]:.2f}x')
