"""Circuit simulation (ngspice) of one M-X bitline pair: open the row, sense, restore, precharge.
Generic transistor models with ASSUMED strengths; a DRAM maker's own models must replace them."""
import subprocess, tempfile, os, re
VDD, VPP, VBLP = 1.1, 2.8, .55
CS, C_BL, C_SA, R_BL = 7., .04, 7., 20.        # fF, fF per cell, fF, ohm per cell. S: 6-7 fF, 0.04 fF/cell; A: C_SA, R_BL


def run(cells=512, cs=CS, v0=VDD, offset=0., weak=1., cbl=C_BL, wl_tau=1.5, sense_at=5.0, close_at=30., keep=False):
    """v0: voltage left in the cell. offset: V, acts against the correct answer. weak: access transistor resistance factor.
    Returns signal before sensing (mV), correct?, time to 90% split, time to restore 95%, precharge time (ns), fJ per bitline."""
    n = 8; one = v0 > VBLP; o = offset if one else -offset
    seg = ''.join(f'Rb{i} b{i} b{i+1} {R_BL*cells/n}\nCb{i} b{i+1} 0 {cbl*cells/n}f\nRr{i} r{i} r{i+1} {R_BL*cells/n}\nCr{i} r{i+1} 0 {cbl*cells/n}f\n' for i in range(n))
    ic = ' '.join(f'v(b{i})={VBLP} v(r{i})={VBLP}' for i in range(n + 1))
    net = f"""* M-X bitline
.model acc nmos(level=1 vto=0.9 kp={13e-6/weak} lambda=0.02)
.model sn nmos(level=1 vto=0.30 kp=250u lambda=0.05)
.model sp pmos(level=1 vto=-0.30 kp=110u lambda=0.05)
.model eq nmos(level=1 vto=0.35 kp=250u lambda=0.02)
{seg}Csa b0 0 {C_SA}f
Csb r0 0 {C_SA}f
* cell at the far end of the bitline, 30 kohm contact
Cs s 0 {cs}f
Rc s s1 {30e3*weak}
Ma b{n} wl s1 0 acc W=1u L=1u
Vwl wl0 0 pwl(0 0 1n 0 1.2n {VPP} {close_at}n {VPP} {close_at+.2}n 0)
Rwl wl0 wl1 {wl_tau*1e3/2}
Cwl wl1 0 1p
Ewl wl 0 wl1 0 1
* sense amplifier with input offset
Vo1 b0 g1 {o}
Mn1 b0 r0 san 0 sn W=3u L=1u
Mn2 r0 g1 san 0 sn W=3u L=1u
Mp1 b0 r0 sap sap sp W=3u L=1u
Mp2 r0 g1 sap sap sp W=3u L=1u
Vdd vdd 0 {VDD}
Vsep sepb 0 pwl(0 {VPP} {sense_at}n {VPP} {sense_at+.3}n 0 {close_at+3}n 0 {close_at+3.2}n {VPP})
Vsen sen 0 pwl(0 0 {sense_at}n 0 {sense_at+.3}n {VPP} {close_at+3}n {VPP} {close_at+3.2}n 0)
.model swp pmos(level=1 vto=-0.3 kp=110u)
.model swn nmos(level=1 vto=0.3 kp=250u)
Mtp sap sepb vdd vdd swp W=6u L=1u
Mtn san sen 0 0 swn W=3u L=1u
Csan san 0 1f
Csap sap 0 1f
* equaliser
Veq eq 0 pwl(0 {VPP} .5n {VPP} .7n 0 {close_at+3.5}n 0 {close_at+3.7}n {VPP})
Vblp vb 0 {VBLP}
Me1 b0 eq vb 0 eq W=2u L=1u
Me2 r0 eq vb 0 eq W=2u L=1u
Me3 b0 eq r0 0 eq W=2u L=1u
Me4 san eq vb 0 eq W=2u L=1u
Me5 sap eq vb 0 eq W=2u L=1u
.ic v(s)={v0} v(s1)={v0} {ic} v(san)={VBLP} v(sap)={VBLP}
.tran 0.02n {close_at+22}n uic
.control
run
wrdata OUT v(b0) v(r0) v(s) v(b{n}) i(Vdd) v(r{n})
quit
.endc
.end
"""
    with tempfile.TemporaryDirectory() as d:
        open(d + '/a.cir', 'w').write(net.replace('OUT', d + '/o'))
        r = subprocess.run(['ngspice', '-b', d + '/a.cir'], capture_output=True, text=True, timeout=50)
        if not os.path.exists(d + '/o'): raise RuntimeError(r.stdout[-800:] + r.stderr[-800:])
        x = [list(map(float, l.split())) for l in open(d + '/o')]
    t = [q[0]*1e9 for q in x]; b, rr, s, far, i, rf = ([q[2*k + 1] for q in x] for k in range(6))
    sg = 1 if one else -1; at = lambda T: min(range(len(t)), key=lambda k: abs(t[k] - T))
    sig = sg*(b[at(sense_at)] - rr[at(sense_at)])*1e3; end = at(close_at)
    ok = sg*(b[end] - rr[end]) > .8*VDD
    first = lambda f, lo, hi=len(t): next((t[k] for k in range(lo, hi) if f(k)), float('nan'))
    t90 = first(lambda k: sg*(b[k] - rr[k]) > .9*VDD, at(sense_at), end) - 1 if ok else float('nan')
    rest = first(lambda k: (s[k] > .95*VDD) if one else (s[k] < .05*VDD), at(sense_at), end) - 1 if ok else float('nan')
    pre = first(lambda k: abs(far[k] - VBLP) < .005 and abs(rf[k] - VBLP) < .005 and abs(b[k] - rr[k]) < .002, at(close_at + 3.7)) - close_at
    e = -sum((i[k] + i[k-1])/2*(t[k] - t[k-1])*1e-9 for k in range(1, len(t)))*VDD*1e15
    out = dict(sig=sig, ok=ok, t90=t90, restore=rest, pre=pre, fj=e)
    if keep: out['wave'] = (t, b, rr, s)
    return out


if __name__ == '__main__':
    print('cells/bitline | stored 1 fresh | stored 1 after 35% loss | hand formula mV | weak cell (3x resistance)')
    for n in (256, 512, 768, 1024):
        a, b, c = run(n), run(n, v0=.65*VDD + .0), run(n, weak=3.)
        f = lambda v: (v - VBLP)*CS/(CS + C_BL*n + C_SA)*1e3
        show = lambda z: f"{z['sig']:5.0f} mV {'ok ' if z['ok'] else 'BAD'} sense {z['t90']:4.1f} restore {z['restore']:4.1f} pre {z['pre']:4.1f} ns {z['fj']:4.1f} fJ"
        print(f'{n:5d} | {show(a)} | {show(b)} | {f(VDD):.0f} / {f(.65*VDD):.0f} | {show(c)}')
