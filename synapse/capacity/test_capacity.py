"""Checks for step 6. Run with python3 test_capacity.py"""
import sys
from sessions import *
from resume import queue
from choose import OPT, pick


def replay_ok(a):
    m, g = a; x = make(6000, MIX[m], 3); z = steady(x, g); r = replay(x, z['steps'], g); assert abs(z['miss'] - r) < .15*r, (m, z['miss'], r); return m, round(z['miss']*100, 2), round(r*100, 2)


if __name__ == '__main__':
    x = make(3000, MIX['TraceLab'])
    # by hand: a K3 chat of 100,000 tokens with a 20,000 shared start: 434 MB of state and 13,824 bytes a token
    assert abs(size(100000) - (434e6 + 80000*13824)) < 1
    n = x['new'] + x['out']; same = (~x['begin']) & (x['redo'] == 0); i = np.flatnonzero(same); assert np.allclose(x['ctx'][i], x['ctx'][i-1] + n[i-1])
    med = lambda v: np.median(v); assert abs(med(x['out']) - 215) < 6 and abs(med(x['new'][~x['begin']]) - 800) < 20
    a, b = steady(x, 1.4e12), steady(x, 5e12); assert a['miss'] > b['miss'] and a['steps'] < b['steps'] and abs(a['used'] - .92) < 1e-3
    assert steady(x, 0)['miss'] > .99
    # queue against the textbook answer for a single server with random arrivals
    k = dict(x); k['ctx'] = np.full(len(x['s']), 100000.); lam = 5.; o, u = queue(k, lam/(~x['begin']).mean(), 1e9, 50, boards=1); s = size(100000)/50e9 + 1e-4; w = s + lam*s*s/2/(1 - lam*s); assert abs(o.mean()/w - 1) < .04, (o.mean(), w)
    with ProcessPoolExecutor(3) as p:
        print('lost chats %, formula and event replay:', list(p.map(replay_ok, [('TraceLab', 1.4e12), ('Copilot', 1.4e12), ('Copilot', 5e12)])))
        o = 'plan so far: 3 TB LPDDR5X on modules, half for weights'; r = list(p.map(pick, [(l, OPT[l], m, {}) for m in MIX for l in (o, 'host 768 GB, 12 disks')]))
    for q in (0, 2): assert r[q+1][2]['out']/r[q+1][3] > 1.15*r[q][2]['out']/r[q][3]
    assert all(q[4] <= 4.3 for q in r); print('capacity tests passed')
