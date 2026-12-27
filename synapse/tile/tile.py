"""The compute tile: energy per operation, area, idle power, and what they do to the box. 7nm-class logic, 0.7 V, 1.0 GHz, no scaling to 5nm."""
import json, os, sys
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D + '/../mx')
from energy import *
import energy as M
GATE = json.load(open(D + '/gates.json')); TILES, LANES = 640, 64
WIRE, SRAM = 80, 40                               # A: fJ per bit per mm; fJ per bit read or written, small arrays (published 5nm range 17 to 55)
FILL = .65                                        # A: share of placed area that is cells
PLAN = dict(rows=288, gate='plan', move=1., sram=1., idle=.15, use=28, over=.15)


def budget(rows=288, gate='plan', move=1., sram=1., idle=.15, use=28, over=.15):
    """fJ per multiply-accumulate, for 4x8 and 8x8 bits. use: tokens per loaded expert weight; other weights serve 32, the size of the totals store, and reload from tile SRAM."""
    g = GATE[gate]; side = (rows*LANES*GATE['area']/FILL)**.5/1e3; out = {}
    for name, ks, u, bits in (('4x8', ('fp4',), use, 4.25), ('8x8', ('hi', 'lo'), 32, 8)):
        r = rows/len(ks); d = {'row: multiply, add, keep totals': sum(g[k]['mac'] for k in ks), 'load weights into the row': sum(g[k]['load'] for k in ks)/u + bits*((side + .5)*WIRE*move + (SRAM*sram if bits == 8 else 0))/u,
             'signals: SRAM read, spread over the rows': 8*(SRAM*sram + side*WIRE*move + 2*(side/.1))/r,          # 2 fJ per bit for a register every 0.1 mm
             'totals out to SRAM and back': 32*2*SRAM*sram/(LANES*6), 'between tiles and dies': 32*move}           # a total leaves after about 6 blocks; 32 from LINK floorplan distances
        d['control, vector work, clock wiring'] = over*sum(d.values()); out[name] = d
    return out


def area(rows=288):
    """mm2 of a 400 mm2 die that hold circuits. Items other than compute: the 5nm floorplan, enlarged for 7nm."""
    return {'compute': 160*rows*LANES*GATE['area']/FILL/1e6, 'SRAM, 64 MB': 27, 'vector': 21, 'on-chip network': 21, 'memory interface': 16, 'die and module links': 11, 'control': 9, 'clock, power, test': 20}


def chip(n=24, w=STEADY, hot=1.5, clk=1.0, eff=1., **k):
    k = {**PLAN, **k}; b = {a: sum(x.values()) for a, x in budget(**k).items()}; op16 = max(b['8x8'], 2*b['4x8'])*1e-15         # one 8x8 MAC is two operations at half of op16
    c, e = ai(n, 1.5, hot=hot, w=w); x = TILES*k['rows']*LANES*2*clk*1e9; return replace(c, op4=x, op8=x/2, attn=c.attn*eff), replace(e, op16=op16, static=k['idle']*4*sum(area(k['rows']).values()) + IDLE)


def cost(n=24, wafer=10e3, by=.97):                                             # S: about $10,000 a 7nm wafer against $16,000 to $19,000
    return usd(n) - n*4*(M.F.dies(400) - M.F.dies(400, wafer=wafer))/by**(400/150*2)


def one(a):
    i, case, k, kw = a; c, e = chip(**k); net = link(24, True); _, s, m, x = CASES[case]; tab = make(c, 24, 'AI', kw.get('pop', 1.55)); r = best_('AI', c, 24, e, net, tab, s, m, x, (6,), True, SKIP)
    return i, case, r, bill(c, 24, e, net, tab, r, x, SKIP) if r[0] else {}


BAD = dict(gate='wires x2', move=2., sram=2., idle=.25)
V = [('Plan, 288 rows', {}), ('96 rows', dict(rows=96)), ('144 rows', dict(rows=144)), ('216 rows', dict(rows=216)), ('360 rows', dict(rows=360)), ('Gate wires twice as long', dict(gate='wires x2')), ('Movement and SRAM doubled', dict(move=2., sram=2.)),
     ('Idle power 0.25 W/mm2', dict(idle=.25)), ('All three together', BAD), ('All three, 144 rows', dict(rows=144, **BAD)), ('10 tokens per loaded weight', dict(use=10)), ('Clock 0.8 GHz', dict(clk=.8)), ('Useful share of rows 35% lower', dict(eff=.65)), ('Burst, 28.5 kW', dict(w=BURST))]


if __name__ == '__main__':
    for r in (288,):
        for a, x in budget(r).items(): print(r, a, {k: round(v, 1) for k, v in x.items()}, 'total fJ/MAC', round(sum(x.values())), 'TOPS/W', round(2e3/sum(x.values()), 1))
    for r in (96, 144, 216, 288, 360): c, e = chip(rows=r); print(f'{r} rows: compute {area(r)["compute"]:.0f}, circuits {sum(area(r).values()):.0f} of 400 mm2, {c.op4/1e15:.1f} POPS, op16 {e.op16*1e12:.2f} pJ, idle {e.static:.0f} W')
    print('box cost', round(cost()), 'was', round(usd(24))); best = {}
    with ProcessPoolExecutor() as p:
        for i, case, r, b in p.map(one, [(i, j, k, {}) for i, (_, k) in enumerate(V) for j in range(5)]): best[i, case] = r, b
    print('tok/s, users, tok/s per k$, J per token:', ' | '.join(x[0] for x in CASES))
    for i, (lab, _) in enumerate(V): print(f'{lab:31s}', ' | '.join(f'{r[0]:6.0f} {r[1]:3d}u {r[0]/cost()*1e3:4.0f}/k$ {wall(r[3], 24)/r[0]:.2f}J {wall(r[3], 24)/1e3:.1f}kW' if r[0] else 'none' for r in (best[i, j][0] for j in range(5))))
    for j in (0, 4): print(CASES[j][0], {k: round(float(v), 1) for k, v in best[0, j][1].items()})
