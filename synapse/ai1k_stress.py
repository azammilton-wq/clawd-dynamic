"""Bond energy and silicon tension when the die grows from 150 to 300 and 400 mm2. Uses scout/stress.py."""
import sys, math; sys.path.insert(0, '../scout')
import stress as S
side, tim = float(sys.argv[1]), sys.argv[2]
S.RD = side/math.sqrt(math.pi); extra = S.RD - 12.24/math.sqrt(math.pi)
S.RL += extra; S.RS += extra; S.RIM = (S.RIM[0] + extra, S.RIM[1] + extra)
k = dict(mats=S.GLASS, radii=(S.RD, S.RL, S.RS), **(dict(h=.2) if tim == 'indium' else dict(tim='polymer', h=.05)))
for n, T in (('25 C', 25), ('hot', S.HOT)):
    s = S.summary(S.mesh_and_solve(T, **k)); g = S.bond_G(T, 3, sizes=(.05, .2), **k)
    print(f"die {side:5.2f} mm {tim:8s}{n:5s} Si tension {s['si_tension']:4.0f} MPa, warp {s['die_warp_um']:3.0f} um, bond {[round(x[0], 2) for x in g]} J/m2 {'ok' if all(x[2] for x in g) and s['conv'] else 'NOT CONVERGED'}", flush=True)
