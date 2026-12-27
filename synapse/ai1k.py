"""AI-1K v2: choose die size, module count, DRAM layers and clock under 25 kW steady and 28.5 kW burst.
Target: Kimi K3, 8K chats, 400 tok/s per user, 4.73 tokens kept per step. S sourced, A assumed, C calculated."""
import itertools, sys
from k3_spec import *
STEADY, BURST = 25e3, 28.5e3
LOSS, FIXED, PER_MOD = 1.06, 1500, 60         # A: power supply loss; host, fans and pumps W; board and regulators per module W
COLDPLATE = 43.                               # S: 0.43 K cm2/W chip to coolant, measured, thermal paste included
WATER = 40.                                   # A: supply temperature


def die(area, clk=1.2, tb=10., sram_mb=64):
    """Floorplan of one die, mm2. Compute gets what is left. Compute and XO densities from Synapse-Core v1."""
    f = {'SRAM': sram_mb/3.2, 'XO interface': 1.6*tb, 'Vector, 16-bit': .035*area, 'On-chip network': .04*area,
         'Die links': 4., 'Module links': 7., 'Control, host': 6., 'Clock, power, test': .05*area}
    f['Compute'] = area - sum(f.values()); return f


def machine(area, n, layers, clk=1.2, tb=10., nd=4, eff=.5, ovh=5*U, hot=1., link=800*G, dens=1.):
    x = die(area, clk, tb)['Compute']*nd/39.3*314.5e12*clk/1.2*dens       # 4x8-bit ops: v1 is 314.5 TOPS in 39.3 mm2
    return Chip('AI-1K v2', x, x/2, .035*area*nd*3e12, 1.2*T, 128*G, link, 1*U, attn=eff, hot_bw=nd*tb*T*hot,
                hot_cap=.025*G*area*layers*nd, ovh=ovh)


def energy(area, n, wall, clk=1.2, nd=4, op=1., hot=.024e-9):
    cap = (wall/LOSS - FIXED)/n - PER_MOD
    return Energy(.12*area*nd, .19e-9, .19e-9, .6e-12*clk/1.2*op, 80e-12, cap, 0, hot=hot)


def price(area, n, layers, nd=4, usd_gb=30, by=.90, d0=.10):
    d = F.dies(area, d0); y = by**(area/150*layers)                        # bond yield falls with area
    one = (d + layers*(area*.025*usd_gb + 10*area/150))/y
    return n*(nd*one + 128*15.2 + 700) + (1 + n/64)*F.REST + 10e3          # 700: base, socket, cold plate; 10k: 25 kW supply and pumps


def wall(x, n): return LOSS*(x*n + FIXED + PER_MOD*n)
def dram_temp(flux, layers, water=WATER, plate=COLDPLATE, tim=12., peak=1.3):
    """Hottest DRAM layer, C. Local flux W/mm2 straight up: cold plate, paste, then DRAM layers and bonds (v1 values)."""
    return water + flux*plate + flux*peak*(tim + .3 + layers*(2.6 + .4))


def result(area, n, layers, clk=1.2, speed=400, d=KD(4.73), w=STEADY, ctx=8192, **k):
    en = {a: k.pop(a) for a in ('op', 'hotj') if a in k}; c = machine(area, n, layers, clk, **k)
    e = energy(area, n, w, clk, op=en.get('op', 1.), hot=en.get('hotj', .024e-9))
    if e.cap < e.static*1.3: return None
    x = best(c, n, speed, d, e, ctx)
    return (*x[:3], wall(x[3]/n, n)) if x[0] else None


if __name__ == '__main__':
    rub = lambda s, d: best(M[1], 72, s, d, EGPU)[0]/M[3]*1e3
    M = ('', replace(RUBIN, ovh=ov/1.57), 72, (gb + 2508)*72 + 9*rest)
    rows = []
    for area, n, L, clk in itertools.product((150, 200, 250, 300, 400, 500, 600), (16, 24, 32, 48, 64), (1, 2, 3, 4), (.8, 1., 1.2, 1.5)):
        if .95*n*4*area*.025*L < 1560*1.02: continue                        # whole model in fast memory
        r = result(area, n, L, clk)
        if r: rows.append((r[0]/price(area, n, L)*1e3, area, n, L, clk, r, price(area, n, L)))
    rows.sort(key=lambda r: -r[0]); print('Rubin tok/s per k$ at 400:', round(rub(400, KD(4.73))), '\nbest designs at 25 kW: tok/s per k$, die mm2, modules, layers, GHz')
    for v, a, n, L, clk, r, p in rows[:12]:
        fl = (r[3]/LOSS - FIXED - PER_MOD*n)/n/(4*a)
        print(f'{v:5.0f} | {a} mm2 x{4*n} dies, {n} mod, {L} layers, {clk} GHz | {r[0]:7.0f} tok/s {r[1]} users | ${p/1e3:.0f}k | {r[3]/1e3:.1f} kW | {fl:.2f} W/mm2, DRAM {dram_temp(fl, L):.0f} C | fast memory {n*4*a*.025*L/1e3:.2f} TB')
    print('best for each die size:')
    for a in (150, 200, 250, 300, 400, 500, 600):
        z = [r for r in rows if r[1] == a]
        if z: v, _, n, L, clk, r, p = z[0]; print(f'  {a}: {v:.0f}/k$, {n} modules, {L} layers, {clk} GHz, ${p/1e3:.0f}k, {r[0]:.0f} tok/s, {r[3]/1e3:.1f} kW')
