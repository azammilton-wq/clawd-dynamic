"""The chosen M-X bank and layer, attacked. S sourced, A assumed, C calculated."""
import math, sys, numpy as np
from concurrent.futures import ThreadPoolExecutor
import array_model as M
from circuit import run, VDD, VPP, CS, C_BL, C_SA
WLS, SUBS, MATS, ECCM, ROWS = 640, 13, 16, 1, 8192            # 13 x 640 = 8,320 rows, 128 of them spare
GRID, REF, STEP, LOSS32 = (20, 32), 16., 2.5, .35
PHYS = WLS*SUBS; BANKS = GRID[0]*GRID[1]; BYTES = MATS*128


def size(proc='1z'):
    _, wp, bp = M.PROC[proc]
    w = (MATS + ECCM)*(1024*bp/1e3 + M.WL_STRIPE) + M.WL_STRIPE + M.ROW_DEC
    return w, SUBS*(WLS*wp/1e3 + M.SA_STRIPE) + M.SA_STRIPE + M.COL_STRIP


def fits(proc='1z'):
    """Die area used by 640 banks once spine, through-vias and the calibrated unexplained loss are added."""
    w, h = size(proc); return w*h/1e6/(1 - M.SPINE)/(1 - M.TSV)/M.FUDGE*BANKS


def speed(step=STEP, ref=REF, rcd=M.RCD, rp=M.RP):
    f = PHYS*(rcd + 20 + rp)*1e-6/ref
    return BYTES/(rcd + 64*step + rp)*(1 - f)*BANKS/1e3, f        # TB/s per layer, share of time refreshing


def energy(proc='1z'):
    """pJ per useful bit when whole rows are read. Wires 0.2 fF/um (A)."""
    w, h = size(proc); over = (MATS + ECCM)/MATS; u = 1e-3
    return {'bitlines and cells': run(WLS)['fj']*u*over,
            'wordlines': (1024*.10 + 40)*1e-15*VPP**2/.6/1024*1e12*over,                     # A: 0.10 fF per cell, 60% pump efficiency
            'row and column control': .03,                                                       # A
            'data lines in the bank': (.2*h/2 + 40)*1e-15*VDD**2*1e12*over,                       # A: differential, one line swings every bit
            'run to the bond, driver': (.2*400 + 60)*1e-15*VDD**2*.5*1e12*over}                   # A: 400 um, 60 fF via, bond and receiver


def worst(loss=LOSS32*REF/32, z=5.):
    s = run(WLS, v0=VDD*(1 - loss)); o = (z*M.OFF + M.NOISE)/1e3
    return s, run(WLS, v0=VDD*(1 - loss), cs=CS*(1 - 2*M.CS_SIG), offset=o), run(WLS, v0=VDD*(1 - loss), offset=.095)


def trial(seed):
    r = np.random.default_rng(seed)
    x = run(WLS, v0=VDD*(1 - r.uniform(0, LOSS32*REF/32)) if seed % 2 else r.uniform(0, .05)*VDD, cs=CS*r.normal(1, M.CS_SIG),
            offset=r.normal(0, M.OFF)/1e3 + M.NOISE/1e3, weak=float(np.exp(r.normal(0, .3))), cbl=C_BL*r.normal(1, .05))
    return x['ok'], x['t90'], x['restore'], x['pre']


if __name__ == '__main__':
    for p in M.PROC:
        w, h = size(p); a = fits(p); print(f"{p}: bank {w:.0f} x {h:.0f} um, {BANKS} banks need {a:.0f} mm2 of 400 -> {'fits' if a <= 392 else 'does not fit; ' + str(int(BANKS*392/a)) + ' banks, ' + format(int(BANKS*392/a)*2**24/1e9, '.1f') + ' GB'}")
    print(f'capacity {BANKS*2**24/1e9:.2f} GB per layer after ECC and spares')
    for lab, k in (('design', {}), ('column step 3.33 ns', dict(step=3.33)), ('refresh 8 ms', dict(ref=8.)), ('both', dict(step=3.33, ref=8.)), ('refresh 32 ms', dict(ref=32.))):
        s, f = speed(**k); print(f'  {lab:20s} {s:.2f} TB/s per layer, {2*s:.1f} per stack, refresh {f*100:.1f}% of time')
    e = energy(); print('energy pJ/bit', {k: round(v, 3) for k, v in e.items()}, 'total', round(sum(e.values()), 2))
    ro = PHYS*BANKS/(REF*1e-3)*(MATS + 1)*1024*(e['bitlines and cells'] + e['wordlines'] + .03)*1e-12
    print(f'at 5 TB/s one layer uses {40*sum(e.values()):.0f} W (our model) or {40*.88:.0f} W (published 0.88 pJ/bit), refresh {ro:.1f} W')
    a, b, c = worst(); print(f"worst stored 1: {a['sig']:.0f} mV; 5-sigma offset, small cell, noise: {'reads correctly' if b['ok'] else 'FAILS'}; offset larger than signal (must fail): {'fails as expected' if not c['ok'] else 'PROBLEM'}")
    for l in (.2, .35, .5, .6): s, z = M.signal(WLS, l*REF/32); print(f'  worst cell loses {l*100:.0f}% in 32 ms: at {REF:.0f} ms {s:.0f} mV, {z:.1f} sigma; at 8 ms {M.signal(WLS, l*8/32)[1]:.1f}')
    print('  no offset cancelling (28 mV sigma):', round((M.signal(WLS, LOSS32*REF/32)[0] - M.NOISE)/28, 1), 'sigma')
    n = 2000
    with ThreadPoolExecutor(4) as p: r = np.array(list(p.map(trial, range(n))), float)
    print(f"{n} random circuits: {int(n - r[:, 0].sum())} wrong; slowest sense {np.nanmax(r[:, 1]):.1f} ns, restore {np.nanmax(r[:, 2]):.1f} ns, precharge {np.nanmax(r[:, 3]):.1f} ns")
    pads = (MATS + 1)*16 + 40; print(f'bonds per bank {pads}, per layer {pads*BANKS:,}; sites on 400 mm2 at 3 um {400e6/9:,.0f}, at 9 um {400e6/81:,.0f}')
