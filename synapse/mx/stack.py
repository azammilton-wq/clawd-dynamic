"""M-X step 2: vias, bonds, second layer and the path into the compute die. S sourced, A assumed, C calculated."""
import math, os, subprocess, sys, tempfile
import numpy as np
import bank as B, array_model as M
SLOT = 1000*625.                                  # um2 of die per bank
DATA, CMD, SPARE = 272, 40, 8                     # wires per bank before serialising
PITCH, SERIAL = 9., 2                             # um; bits sent per wire per 2.5 ns column step
MUX_UM2 = 30.                                     # A: DRAM-process 2:1 serialiser per output wire
I_VIA = .020                                      # A per 5 um copper via (A: 1e5 A/cm2)
WIRES = DATA//SERIAL + CMD + SPARE


def vias(serial, pitch, p_layer=35., volts=1.1):
    """Vias per bank in layer 1 for layer 2's signals and power; share of the slot lost; die area needed, mm2."""
    sig = DATA//serial + CMD + SPARE
    pw = 2*math.ceil(1.5*p_layer/volts/I_VIA/B.BANKS) + 4                    # supply and ground, 50% margin, 4 for wordline supply
    lost = ((sig + pw)*pitch**2 + (DATA//serial*MUX_UM2 if serial > 1 else 0))/SLOT
    return sig, pw, lost, B.fits()*(1 - M.TSV)/(1 - lost)


def link(layer=2, rate=.8, rdrv=500., weak=1., bits=40, v=.75, seed=1):
    """ngspice: DRAM driver to logic receiver. Returns worst eye opening (share of swing) sampled mid-bit, delay ns, pJ/bit."""
    r = np.random.default_rng(seed); d = r.integers(0, 2, bits); T = 1/rate; tr = .1; p = ['0 0']; last = 0
    for i, x in enumerate(d):
        if x != last: p += [f'{(i+1)*T}n {last*v}', f'{(i+1)*T+tr}n {x*v}']
        last = x
    rd = rdrv*weak
    # A: 40 fF pad and ESD each side, 100 um of DRAM metal at 0.2 fF/um and 1 ohm/um; S: via 86 fF, 47 mohm; bond about 1 fF
    via = 'Rm x0 x1 100\nCm x1 0 20f\nRb2 x1 x2 .1\nCb2 x2 0 41f\nRv x2 x3 .047\nCv x3 0 86f\nRl x3 x4 100\nCl x4 0 20f\n' if layer == 2 else 'Rm x0 x4 100\nCm x4 0 20f\n'
    net = f"* link\nVs s 0 pwl({' '.join(p)})\nRd s x0 {rd}\nCp x0 0 40f\n{via}Rb x4 rx .1\nCr rx 0 51f\n.tran 0.01n {(bits+2)*T}n\n.control\nrun\nwrdata OUT v(rx) i(Vs)\nquit\n.endc\n.end\n"
    with tempfile.TemporaryDirectory() as t:
        open(t + '/a', 'w').write(net.replace('OUT', t + '/o')); subprocess.run(['ngspice', '-b', t + '/a'], capture_output=True, timeout=40)
        x = np.loadtxt(t + '/o')
    tt, vr = x[:, 0]*1e9, x[:, 1]; at = lambda q: np.interp(q, tt, vr)
    eye = min((at((i + 1.6)*T) if b else v - at((i + 1.6)*T)) for i, b in enumerate(d))/v*2 - 1
    k = next(i for i in range(1, bits) if d[i] and not d[i-1]); t0 = (k + 1)*T; w = tt >= t0
    delay = tt[w][np.argmax(vr[w] > v/2)] - t0 - tr/2
    ctot = (40 + 20 + 51 + (41 + 86 + 20 if layer == 2 else 0))*1e-15
    return eye, delay, ctot*v*1.1*np.mean(np.abs(np.diff(np.r_[0, d])))/2*1e12       # 0.75 V swing supplied from 1.1 V


def voids(dens, n=4000, med=150., seed=5, need=10.):
    """Particle voids at the two bonding faces. A bank dies if a void touches its bond field. Returns yield of the pair, mean dead banks."""
    r = np.random.default_rng(seed); spare = B.BANKS - math.ceil(need*1e9/2**24); ok = none = 0; dead = []
    fx, fy = 46*PITCH/2, 8*PITCH/2; cx = (np.arange(20) + .5)*1000; cy = np.arange(32)*625 + 58.
    X, Y = np.meshgrid(cx, cy, indexing='ij')
    for _ in range(n):
        lost = []
        for f in range(2):                                    # face 0: logic to layer 1; face 1: layer 1 to layer 2
            m = np.zeros(X.shape, bool)
            for _ in range(r.poisson(dens*4)):
                x, y, R = r.uniform(0, 2e4), r.uniform(0, 2e4), med*math.exp(r.normal(0, .8))
                m |= np.hypot(np.maximum(abs(X - x) - fx, 0), np.maximum(abs(Y - y) - fy, 0)) < R
            lost.append(m)
        a, b = lost[0].sum(), (lost[0] | lost[1]).sum(); dead.append(b); ok += a <= spare and b <= spare; none += b == 0
    return ok/n, none/n, float(np.mean(dead)), spare


def wires(p):
    """Chance that every bank of both layers keeps its wires if each bond fails at random with probability p."""
    from scipy.stats import binom
    bank = binom.cdf(SPARE, WIRES, p)*binom.cdf(SPARE, WIRES, 2*p); return bank**B.BANKS, (1 - p)**(WIRES*3*B.BANKS)


TILES = 160                                        # each under 2 x 2 bank slots, 8 banks over two layers
def tile():
    bw = B.speed()[0]*2e3/TILES; ops = 11.9e15/4/TILES
    a = {'receivers and drivers': WIRES*2/2*15., 'two row buffers, 4 KB': 4/1024/3.2*1e6, 'error correction': 500., 'bank control': 2000.}
    e = {'clock crossing and buffers': .10, 'error correction': .01, 'wire to compute, 0.8 mm': .2e-15*800*.75**2*.5*1e12}
    return bw, ops, a, e


if __name__ == '__main__':
    print('VIAS IN LAYER 1 (die has 392 mm2 usable)')
    for s, p in ((1, 6.), (1, 9.), (1, 10.), (2, 6.), (2, 9.), (2, 10.), (4, 9.)):
        a, w, l, mm = vias(s, p); print(f'  {s} bit/wire/step, {p:.0f} um pitch: {a} signal + {w} power vias per bank, {l*100:.1f}% of area, die needs {mm:.0f} mm2 {"ok" if mm <= 392 else "TOO BIG"}')
    print(f'  signal bonds per die {WIRES*2*B.BANKS:,}, share of 9 um sites {WIRES*2*81/SLOT*100:.1f}%')
    print('LINK, 0.75 V, 0.8 Gb/s per wire')
    for L in (1, 2):
        for w in (1., 3.): e, d, j = link(L, weak=w); print(f'  layer {L}, driver {"normal" if w == 1 else "3x weak"}: eye {e*100:.0f}% of swing, delay {d:.2f} ns, {j:.3f} pJ/bit')
    print('  layer 2 with a 1 kohm driver, 3x weak: eye', round(link(2, rdrv=1e3, weak=3.)[0]*100), '% -> rejected, 500 ohm chosen')
    print('  speed left if all 43 spare banks are used, TB/s per layer:', round(B.speed()[0]*597/640, 2), 'design,', round(B.speed(step=3.33)[0]*597/640, 2), 'slow columns,', round(B.speed(step=3.33, ref=8.)[0]*597/640, 2), 'slow columns and 8 ms refresh')
    print('BOND VOIDS (43 of 640 banks per layer are spare)')
    for med in (150., 400.):
        for d in (.1, .5, 1., 3.): y, n, m, s = voids(d, 1500, med); print(f'  {d}/cm2, median radius {med:.0f} um: pair yield {y*100:.1f}% with spare banks, {n*100:.0f}% without, {m:.1f} banks lost on average')
    print('SINGLE BOND FAILURES:', {p: [f'{x*100:.1f}%' for x in wires(p)] for p in (1e-6, 1e-5, 1e-4, 1e-3)}, '(with 8 spare wires, without)')
    bw, ops, a, e = tile(); print(f'TILE: {TILES} per die, {bw:.0f} GB/s, {ops/1e12:.1f} TOPS, interface {sum(a.values()):.0f} um2 per bank position, {sum(a.values())*1280/1e6:.1f} mm2 per die (16 budgeted)')
    for lab, x in (('our model', sum(B.energy().values()) - .09 + link(2)[2]), ('published 0.88', .88)): print(f'  energy, memory to compute, {lab}: {x + sum(e.values()):.2f} pJ/bit')
    ex = 3*3584*3072*.53125
    for nd in (1, 4): rows = ex/nd/1280/2048; print(f'  one Kimi K3 expert, {ex/1e6:.1f} MB over {nd} die(s): {rows:.2f} rows per bank, {rows/math.ceil(rows)*100:.0f}% of the rows read are used, {math.ceil(rows)*188/1e3:.2f} us')
    flux = .5375; amp = 215/.75
    print(f'ORDER: logic at the bottom, DRAM peak 76 C. Logic on top: about {40 + flux*43 + flux*1.3*12.3:.0f} C, but {amp:.0f} A and all outside links must cross both DRAM layers: {2*amp/I_VIA:.0f} vias, {2*amp/I_VIA*81e-6/4:.2f}% of each layer')
    lg, dr, yl, yd, yb = 19000/(math.pi*150**2/400 - math.pi*300/math.sqrt(800)), 300., math.exp(-.4), .85, .97**(400/150)
    d2w = (lg/yl + 2*dr + 2*27)/yb**2; w2w = (lg + 2*dr*yd + 2*8)/(yl*yd**2*yb**2)
    print(f'ASSEMBLY per good stack: tested dies placed one by one ${d2w:.0f}, whole wafers bonded ${w2w:.0f} (logic yield {yl:.2f}, DRAM {yd}, bond {yb:.2f} per layer)')
