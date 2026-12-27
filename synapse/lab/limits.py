"""How wrong can each unmeasured number be before the box loses to Rubin? Coding-agent sessions, output per dollar of parts. Writes limits.json.
Each number is made worse step by step with everything else at plan."""
import json, os, sys
LAB_DIR = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, LAB_DIR + '/../capacity'); sys.path.insert(0, LAB_DIR)
import passes as PA, sessions as SE
from passes import *
BOX = 285.8e3                                                                    # step 6: host 768 GB and 12 disks


def fit(k):
    """Box seconds per pass, output and prompt, with some inputs changed: op, link, mem = energy factors; bw, clk = speed factors; eta = conversion."""
    k = dict(k); f = lambda n, d=1.: k.get(n, d); o = {'output': [], 'prompt': []}; X = (65536, 100000, 160000)
    for x in X:
        c, e = chip(clk=f('clk'), hot=1.5*f('mem')); e = replace(e, op16=e.op16*f('op'), cap=((STEADY/LOSS - FIXED)/24 - BOARD)*f('eta', .88)); c = replace(c, hot_bw=c.hot_bw*f('bw')); net = link(24, True); net = replace(net, stage=net.stage + 150e-9)
        r = best_('AI', c, 24, e, net, make(c, 24, 'AI'), 400, 3.23, x, (6,), True, SKIP); p = prompt('AI', c, 24, e, net, make(c, 24, 'AI'), x, (6,))
        if not r[0] or not p[0]: return None
        o['output'].append(r[4]/(r[1]*(r[2] + .4))); o['prompt'].append(1/p[0])
    return {n: [float(z) for z in np.polyfit(X, v, 1)[::-1]] for n, v in o.items()}


def speed(k):
    p = fit(k); x = SE.make(1500, SE.MIX['TraceLab'], 6)
    if not p: return 0.
    old = SE.P_.get('AI'); SE.P_['AI'] = p; t = .92/SE.work(x, 0).mean()*x['out'].mean(); SE.P_['AI'] = old; return float(t)


SWEEP = {'Compute energy': ('op', (1.5, 2., 3.)), 'Memory energy, from 1.5 pJ/bit': ('mem', (1.5, 2., 3.)), 'Memory speed': ('bw', (.8, .6, .4)), 'Clock': ('clk', (.8, .6)), 'Power conversion, 88% planned': ('eta', (.84, .80, .75))}
JOBS = [('plan', {})] + [(n, {k: v}) for n, (k, vs) in SWEEP.items() for v in vs]

if __name__ == '__main__':
    with ProcessPoolExecutor(4) as p: R = list(p.map(speed, [k for _, k in JOBS]))
    x = SE.make(1500, SE.MIX['TraceLab'], 6); rub = {w: .92/SE.work(x, 0, w).mean()*x['out'].mean()/SE.P_['Rubin cost']*1e3 for w in ('Rubin today', 'Rubin, half delay')}
    print('Rubin per $1,000:', {k: round(v, 1) for k, v in rub.items()}); out = dict(rubin=rub, plan=R[0], rows=[])
    for (n, k), t in zip(JOBS, R): print(f"{n:32s} {list(k.values())[0] if k else '':>5} {t:7.0f} tok/s {t/BOX*1e3:5.1f} per $1,000; the box may cost ${t/rub['Rubin, half delay']:.0f}k before Rubin at half delay wins"); out['rows'].append((n, list(k.values()), t))
    json.dump(out, open(LAB_DIR + '/limits.json', 'w'), indent=0)
