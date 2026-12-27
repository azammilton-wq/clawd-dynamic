"""Real part counts for the capacity memory and disks. Prices: S for DDR5 server modules ($30/GB, best new offer, December 2026) and disks ($750/TB); LPDDR5X stays at the plan's 15.2 (A)."""
import sessions as S_
from sessions import *
WEIGHTS = 1.56
OPT = {'plan so far: 3 TB LPDDR5X on modules, half for weights': (1536, 0, 15.2, 3072), 'LPDDR5X on modules 1.5 TB, 12 disks': (1536, 12, 15.2, 1536),
       'host 768 GB, 12 disks': (768, 12, 30, 768), 'host 1.5 TB, 8 disks': (1536, 8, 30, 1536), 'host 1.5 TB, 12 disks': (1536, 12, 30, 1536), 'host 1.5 TB, no chats on disk': (1536, 0, 30, 1536)}


def pick(a):
    lab, (use, n, usd, buy), mix, k = a; k = dict(k); x = make(5000, MIX[mix], k.pop('seed', 6), k.pop('scale', 1.)); x['out'] = x['out']*k.pop('long', 1.); old = S_.STATE; S_.STATE = k.pop('state', old); usd *= k.pop('ram', 1); ssd = 750*k.pop('disk', 1); tb = 6.4*n
    z = steady(x, use*1e9*.92, max(0, tb - 2*WEIGHTS)*1e12*.9 if n else 0, **k); S_.STATE = old; cost = BASE + buy*usd + (tb or 3)*ssd; return lab, mix, z, cost, z['disk_write']*86400/1e12/tb if n else 0


if __name__ == '__main__':
    J = [(l, o, m, {}) for l, o in OPT.items() for m in MIX]
    B = 'host 768 GB, 12 disks'; T = (('memory price doubles', dict(ram=2)), ('disk price doubles', dict(disk=2)), ('first prompt twice as long', dict(scale=2.)), ('outputs three times longer', dict(long=3.)), ('state kept at 16 bits', dict(state=.217e9)), ('other random sessions', dict(seed=11)))
    with ProcessPoolExecutor(4) as p:
        for lab, m, z, c, w in p.map(pick, J): print(f"{lab:55s} {m:8s} ${c/1e3:.0f}k {z['out']:6.0f} tok/s {z['out']/c*1e3:5.1f} per $1k | lost {z['miss']*100:4.2f}% | disk {z['disk_write']*86400/1e12:4.0f} TB/day = {w:.1f} full writes a day, {5*3/max(w, 1e-9):.0f} years" if w else f"{lab:55s} {m:8s} ${c/1e3:.0f}k {z['out']:6.0f} tok/s {z['out']/c*1e3:5.1f} per $1k | lost {z['miss']*100:4.2f}%")
        print('\nchosen:', B)
        for (n, _), r in zip([(n, m) for n, _ in T for m in MIX], p.map(pick, [(B, OPT[B], m, k) for _, k in T for m in MIX])): print(f"  {n:28s} {r[1]:8s} {r[2]['out']:6.0f} tok/s {r[2]['out']/r[3]*1e3:5.1f} per $1k, lost {r[2]['miss']*100:.2f}%, {r[4]:.1f} full writes a day")
