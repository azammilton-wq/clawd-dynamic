"""What power delivery does to the box: real conversion loss, gentle starts and spread-out row openings."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/../tile')
from tile import *
BOARD = 15.                                                                     # W per module for the rest of the board, A


def meter(x, eta, n=24): return LOSS*(n*(x/eta + BOARD) + FIXED)                # LOSS: rack supply; eta: 48 V to the chip, wiring in the base included


def one(a):
    i, case, o = a; o = {**dict(eta=.88, ramp=200e-9, spread=100e-9, w=STEADY, volt=1.), **o}; k = {x: o[x] for x in o if x not in ('eta', 'ramp', 'spread', 'volt')}; c, e = chip(**k); e = replace(e, op16=e.op16*o['volt']**2, static=(e.static - IDLE)*o['volt']**2 + IDLE)
    if o['eta']: e = replace(e, cap=((o['w']/LOSS - FIXED)/24 - BOARD)*o['eta'])
    net = link(24, True); net = replace(net, stage=net.stage + o['ramp']/2 + o['spread']/2); _, s, m, x = CASES[case]; r = best_('AI', c, 24, e, net, make(c, 24, 'AI'), s, m, x, (6,), True, SKIP)
    return i, case, r, meter(r[3], o['eta']) if o['eta'] else wall(r[3], 24)


V = [('Tile plan, before this step', dict(eta=0, ramp=0, spread=0)), ('Real conversion loss, 88%', dict(ramp=0, spread=0)), ('Plan: and gentle starts', {}), ('25 mV more on the compute rail', dict(volt=.725/.7)), ('Conversion 84%', dict(eta=.84)), ('Conversion 92%', dict(eta=.92)), ('Starts and openings take 400 ns', dict(ramp=4e-7, spread=4e-7)),
     ('Burst, 28.5 kW', dict(w=BURST)), ('Wires, movement, idle all bad', BAD), ('360 rows', dict(rows=360)), ('216 rows', dict(rows=216))]

if __name__ == '__main__':
    with ProcessPoolExecutor() as p: R = {(i, j): (r, w) for i, j, r, w in p.map(one, [(i, j, o) for i, (_, o) in enumerate(V) for j in range(5)])}
    print('tok/s, W per module, J per token, kW:', ' | '.join(x[0] for x in CASES))
    for i, (lab, _) in enumerate(V): print(f'{lab:34s}', ' | '.join(f'{r[0]:6.0f} {r[3]:4.0f}W {w/r[0]:.2f}J {w/1e3:.1f}kW' for r, w in (R[i, j] for j in range(5))))
