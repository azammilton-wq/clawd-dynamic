"""M-X step 5, power delivery: currents, metal, conversion loss, and voltage dips when the rows start. One compute die = a quarter of a module.
S sourced, A assumed, C calculated. Compute rail 0.7 V (rows proven down to 0.63 V on slow silicon), DRAM rail 1.1 V."""
import numpy as np, os, re, subprocess, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
V, VD, VMIN = .7, 1.1, .63
ROWS_W, STATIC_W, MEMLOGIC_W, DRAM_W = 494., 163/4, 13e12*8*.62e-12, 13e12*8*.88e-12      # per die: rows all busy, idle, memory circuits on the compute die, both DRAM layers at full speed
BANKS, ROW_J = 640, 2048*8*.88e-12                                            # one bank row, opened, read and closed
# Path to one die. The regulator sits under the base. Values A, sized from geometry in parts().
FIRST = dict(rv=.03e-3, lv=20e-12, cb=400e-6, rb=.075e-3, lb=2.5e-12, rp=.03e-3, lp=1e-12, rd=.01e-3)      # 40 capacitors per die, slow regulator
PDN = dict(rv=.03e-3, lv=8e-12, cb=1500e-6, rb=.03e-3, lb=2e-12, rp=.03e-3, lp=1e-12, rd=.01e-3)          # 100 capacitors of 15 uF per die, regulator that reacts within about 1 us
SPARE_MV = (V - VMIN)*1e3 - 7 - 1 - 12                                         # 1% regulator accuracy, top metal, A: 12 mV in the fine metal inside the rows


def caps(kind):
    """Farads next to the rows. S: 1 to 10 fF/um2 for ordinary on-chip capacitors, 17 for a metal sandwich, 340 for trenches in silicon."""
    own = .3e-6                                                               # A: circuits that are not switching
    return {'none': own, 'plain, 100 mm2 empty area': own + 100*8e-9, 'plus metal sandwich, 300 mm2': own + 100*8e-9 + 300*17e-9, 'trench, 100 mm2': own + 100*340e-9}[kind]


def dip(i0, i1, ramp, cd, p=PDN, t_end=6e-6, dt=None, hold=None):
    """Lowest and highest die voltage relative to V when current goes i0 to i1 in 'ramp' seconds (and back after hold). Exact step response of the ladder."""
    from scipy.linalg import expm
    # states: current in regulator inductor, board capacitor voltage, its series current, package current, die capacitor voltage
    q = {**PDN, **p}; L1, Lb, Lp = q['lv'], q['lb'], q['lp']; Li = np.linalg.inv(np.array([[L1 + Lb, -Lb], [-Lb, Lb + Lp]]))                # mesh currents a (regulator), b (package); capacitor branch a-b
    R = np.array([[q['rv'] + q['rb'], -q['rb']], [-q['rb'], q['rb'] + q['rp'] + q['rd']]]); A = np.zeros((4, 4)); B = np.zeros((4, 2))
    A[:2, :2] = -Li@R; A[:2, 2] = Li@[-1, 1]; A[:2, 3] = Li@[0, -1]; A[2, 0], A[2, 1] = 1/q['cb'], -1/q['cb']; A[3, 1] = 1/cd
    B[3, 0] = -1/cd
    dt = dt or min(ramp/40 if ramp else 1e9, 2e-10*(cd/1e-6)**.5 + 1e-10, 2e-9); n = int(t_end/dt); X = np.zeros((6, 6)); X[:4, :4], X[:4, 4], X[4, 5] = A, B[:, 0], 1; E = expm(X*dt)
    t = np.arange(n + 1)*dt; I = np.interp(t, [0, ramp or 1e-15], [0, i1 - i0]) if hold is None else np.interp(t, [0, ramp, hold, hold + ramp], [0, i1 - i0, i1 - i0, 0]); s = (I[1:] - I[:-1])/dt; x = np.zeros(4); v = np.empty(n + 1); v[0] = 0
    for k in range(n): x = E[:4, :4]@x + E[:4, 4]*I[k] + E[:4, 5]*s[k]; v[k+1] = x[3]
    return v.min(), v.max(), t, v


def spice(i0, i1, ramp, cd, t_end=3e-6):
    q = PDN
    net = f"* pdn\nV1 a 0 0\nR1 a b {q['rv']}\nL1 b c {q['lv']}\nRb c d {q['rb']}\nLb d e {q['lb']}\nCb e 0 {q['cb']}\nR2 c f {q['rp'] + q['rd']}\nL2 f g {q['lp']}\nCd g 0 {cd}\nI1 g 0 pwl(0 0 {ramp} {i1 - i0} 1 {i1 - i0})\nI2 0 g 0\n.options method=gear reltol=1e-5\n.tran 0.2n {t_end} 0 0.2n uic\n.control\nrun\nmeas tran vmin min v(g)\nquit\n.endc\n.end\n"
    with tempfile.TemporaryDirectory() as t: open(t + '/a', 'w').write(net); o = subprocess.run(['ngspice', '-b', t + '/a'], capture_output=True, text=True).stdout
    return float(re.search(r'vmin\s*=\s*(\S+)', o).group(1))


def current(share): return (ROWS_W*share + STATIC_W + MEMLOGIC_W)/V           # A per die while a share of the rows is busy


def parts(share=.5):
    """Bumps, vias and metal per die for the peak current. Limits: 50 mA per bump, 40 mA per 10 um through-silicon via (A)."""
    I = current(share); mean = 807/4*.8/V; bump = 2e4**2/130**2; o = {}
    o['peak / average A'] = I, mean; o['bumps on the die, needed for 0.7 V and ground'] = bump, 2*I/.05; o['vias through the compute die'] = 2*I/.04; o['their area with 20 um spacing, mm2'] = 2*I/.04*400e-6
    J = I/146; Rs = 17e-3/3/.35                                                # A/mm2 inside the rows; ohm per square of 3 um copper, 35% filled per net
    for p in (100, 150, 250): o[f'drop in the top metal, vias every {p} um, mV'] = 2*J*1e-6*p**2*Rs*.11*1e3    # .11: square grid of point feeds
    d2 = DRAM_W/2/VD; o['layer 2 supply: A needed, A allowed by its vias'] = d2, 4*BANKS*.02; o['drop in those vias, mV'] = d2/4/BANKS*.047*2e3
    return o


def opening(spread):
    """Peak W of one DRAM layer if all 640 banks start together, half of a row's energy in 10 ns, or are spread over a time (s)."""
    return BANKS*ROW_J*.5/max(10e-9, spread)


def job(a): c, share, r, p = a; i = dip(STATIC_W/V, current(share), r, caps(c), PDN if p == 'final' else FIRST); return a, i[0]*1e3


if __name__ == '__main__':
    for s in (1., .5): print(f'rows {s:.0%} busy: {current(s):.0f} A per die, {4*current(s):.0f} A per module, {4*current(s)*V:.0f} W')
    for k, x in parts().items(): print('  ', k, np.round(x, 1))
    print('DRAM layer, W while rows open: together', round(opening(0)), '| spread over 50, 100, 188 ns', [round(opening(x*1e-9)) for x in (50, 100, 188)])
    for r in (1e-8, 1e-7): print(f'check, {r*1e9:.0f} ns: own solver {dip(100, 500, r, 6e-6)[0]*1e3:.2f} mV, ngspice {spice(100, 500, r, 6e-6)*1e3:.2f} mV')
    K = ('none', 'plain, 100 mm2 empty area', 'plus metal sandwich, 300 mm2', 'trench, 100 mm2'); R = (1e-9, 1e-8, 3e-8, 1e-7, 2e-7, 4e-7, 1e-6)
    J = [(k, s, r, p) for p in ('first', 'final') for k in K for s in (.5, 1.) for r in R]
    with ProcessPoolExecutor() as e: res = dict(e.map(job, J))
    print(f'Dip in mV when the rows start in 1, 10, 30, 100, 200, 400, 1000 ns; {SPARE_MV:.0f} mV may be used')
    for p in ('first', 'final'):
        for s in (.5, 1.):
            for k in K: print(f'  {p} supply, {s:.0%} of rows, {k:30s}', ' '.join(f'{-res[k, s, r, p]:6.0f}' for r in R))
    b = dip(STATIC_W/V, current(.5), 1e-7, caps(K[2]), t_end=1.2e-5, hold=5e-6); print(f'start, run 5 us, stop: {b[0]*1e3:.0f} to {b[1]*1e3:+.0f} mV')
    worst = min((dip(STATIC_W/V, current(.5), 1e-7, caps(K[2]), t_end=1.2e-5, hold=h)[0]*1e3, h) for h in np.geomspace(2e-7, 5e-6, 12)); print('worst single pulse length', worst)
    def train(T, n=12, ramp=1e-7):                                                        # repeated start and stop at the supply's own rhythm
        lo, hi, t, v = dip(STATIC_W/V, current(.5), ramp, caps(K[2]), t_end=n*T + 2e-6, hold=T/2); s = np.zeros_like(v)
        for k in range(n): d = int(round(k*T/(t[1] - t[0]))); s[d:] += v[:len(v) - d]
        return s.min()*1e3
    for lab, ch in (('30% fewer capacitors', dict(cb=1.05e-3, rb=.043e-3, lb=2.9e-12)), ('regulator half as fast', dict(lv=16e-12)), ('base wiring twice as long', dict(lp=2e-12, rp=.06e-3)), ('all three', dict(cb=1.05e-3, rb=.043e-3, lb=2.9e-12, lv=16e-12, lp=2e-12, rp=.06e-3))):
        print(f'  weaker supply, {lab:26s} dip for 100, 200, 400 ns starts at 50% of rows, then at 35%:', [round(-dip(STATIC_W/V, current(h), r, caps(K[2]), p=ch)[0]*1e3) for h in (.5, .35) for r in (1e-7, 2e-7, 4e-7)])
    for ramp in (1e-7, 2e-7): TT = np.geomspace(3e-7 if ramp < 2e-7 else 5e-7, 8e-6, 40); w = [train(T, ramp=ramp) for T in TT]; print(f'worst repeating pattern, {ramp*1e9:.0f} ns starts: {min(w):.0f} mV at {TT[int(np.argmin(w))]*1e9:.0f} ns')
