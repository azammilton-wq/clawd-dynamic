"""Bond energy and silicon tension for the M-X stack: compute 0.1 mm, DRAM 1 0.04 mm, DRAM 2 0.05 to 0.7 mm, on a glass-core base. Uses scout/stress.py."""
import sys, math, os
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/../../scout')


def one(a):
    import stress as S
    side, top, tname, face = a; r = 1/math.sqrt(math.pi); o = (side - 12.24)*r; rd, rl, rs, rim = 12.24*r, 31*r, 35*r, (15.2, 16.3); S.RD, S.RL, S.RS, S.RIM = side*r, rl + o, rs + o, (rim[0] + o, rim[1] + o)
    T = {'25 C': 25, '-40 C': -40, 'hot': dict(si=67, bond=67, tim=60, cu=52, underfill=65, substrate=60)}[tname]; k = dict(mats=S.GLASS, radii=(S.RD, S.RL, S.RS), tim='polymer', h=.05, si=(.1, .04, top))
    s = S.summary(S.mesh_and_solve(T, **k)); g = S.bond_G(T, face, sizes=(.05, .2, .6), **k); return a, s['si_tension'], [x[0] for x in g], s['conv'] and all(x[2] for x in g)


if __name__ == '__main__':
    J = [(20., top, T, f) for top in (.05, .3, .7) for T in ('25 C', 'hot', '-40 C') for f in (3, 5)] + [(41., .3, T, 3) for T in ('25 C', 'hot', '-40 C')]
    with ProcessPoolExecutor() as e:
        for (d, top, T, f), t, g, ok in e.map(one, J): print(f'die {d:.0f} mm, DRAM 2 {top*1e3:3.0f} um, {T:6s} {"lower" if f == 3 else "upper"} bond: {[round(float(x), 2) for x in g]} J/m2 for cracks of 0.05, 0.2, 0.6 mm, silicon tension {t:.0f} MPa {"" if ok else "NOT CONVERGED"}')
