"""SYNAPSE feasibility numbers. First-order limits, stdlib only. S = sourced, A = assumed, C = calculated.
Workload: DeepSeek-R1 class MoE, 671B weights / 37B active, 4-bit weights, 8K context."""
W = 671e9*.5                    # weight bytes
DENSE, NEXP, TOP = .03, 256, 8  # A: share of weights outside experts; experts per layer; used per token
KV = 61*576*1.0                 # bytes per context token, latent attention at 8 bit
CTX, OPS = 8192, 2*37e9
EFF = .6                        # A: share of peak bandwidth reached
CEFF = .4                       # A: share of peak compute reached


def touched(B): return W*(DENSE + (1 - DENSE)*(1 - (1 - TOP/NEXP)**B))


def speed(m, step=.05):
    """Largest batch whose step stays under `step` s (20 tok/s per user). Weights in hot tier if present."""
    best = (0, 0)
    for B in range(1, 200000):
        kv = B*CTX*KV
        if W + kv > m['cap'] or (m['hot_bw'] and W > m['hot_cap']): break
        # hot tier holds all weights, then as many users' history as fit; the rest is read from the cold tier
        if m['hot_bw']:
            hotkv = min(kv, m['hot_cap'] - W)
            t = max((touched(B) + hotkv)/(m['hot_bw']*EFF), (kv - hotkv)/(m['bw']*EFF))
        else:
            t = (touched(B) + kv)/(m['bw']*EFF)
        t = max(t, B*OPS/(m['ops']*CEFF))
        if t <= step: best = (B/t, B)
    return best


def dies(area, d0=.10, wafer=19000):
    import math
    n = math.pi*150**2/area - math.pi*300/math.sqrt(2*area)
    a = area/100*d0; return wafer/(n*((1 - math.exp(-a))/a)**2)


TB, P = 1e12, 1e15
USD = dict(hbm=12.5, dram=15.2, stacked=30.)   # S: HBM3E, S: DRAM average, A: stacked premium 2x
REST = 60e3                                     # A: CPU, host memory, network, storage, board, chassis, PSU
def box(n, chip, watts, **k): return dict(chips=n*chip, watts=n*watts + 2000, **k)   # A: 2 kW for the rest
hbm_chip = 900 + 1100 + 1000 + 288*USD['hbm']   # S (Epoch B200 items) with B300 memory
xo = 4*((dies(150) + 7.5*USD['stacked'] + 20)/.81)
BOX = {
 'B300 server (8)': box(8, hbm_chip, 1500, cap=8*288e9, bw=64*TB, hot_cap=0, hot_bw=0, ops=108*P),
 '1 HBM chiplets (8)': box(8, 4*dies(300) + 1100 + 700 + 288*USD['hbm'], 1200, cap=8*288e9, bw=64*TB, hot_cap=0, hot_bw=0, ops=60*P),
 '2 stacked + LPDDR (16)': box(16, xo + 128*USD['dram'] + 400, 300 + 1.2*8*24, cap=16*158e9, bw=16*1.2*TB, hot_cap=16*30e9, hot_bw=16*20*TB, ops=40*P),
 '3 LPDDR only (16)': box(16, dies(400) + 144*USD['dram'] + 150, 150 + 1.2*8*24, cap=16*144e9, bw=16*1.2*TB, hot_cap=0, hot_bw=0, ops=40*P),
}
# everything uncertain about design 2 worse at once: half the stacked speed, stacked price x2, bond yield .8 per layer
_x = 4*((dies(150) + 7.5*60 + 50)/.64)
BOX['2 pessimistic (16)'] = dict(BOX['2 stacked + LPDDR (16)'], hot_bw=16*10*TB, chips=16*(_x + 128*USD['dram'] + 400))
# check: NVIDIA's record, 2.5M tok/s on 288 GPUs, is 69k per 8 GPUs; the model must land within 2x
assert .5 < speed(BOX['B300 server (8)'], .05)[0]/(2.5e6/36) < 2

if __name__ == '__main__':
    for step in (.05, .02, .01, .005):
        print(f'\nstep limit {step*1e3:.0f} ms ({1/step:.0f} tok/s per user)'); base = None
        for k, m in BOX.items():
            s, B = speed(m, step); c = m['chips'] + REST; r = (s/c, s/m['watts']); base = base or r
            print(f"{k:24s} users {B:5d} tok/s {s:8.0f} W {m['watts']:6.0f} chips ${m['chips']:7.0f} box ${c:7.0f}  tok/$ x{r[0]/base[0]:.2f} tok/J x{r[1]/base[1]:.2f}")
    b = BOX['B300 server (8)']; cost = b['chips'] + REST
    print('\nB300 production estimate', round(cost), '| 25% of it', round(cost/4), '| memory at 2.3 TB', round(2304*USD['hbm']), 'HBM', round(2304*USD['dram']), 'commodity')
    for p in (4e5, 5.5e5): print(f'25% of ${p:.0f} buyer price: {p/4:.0f}')
    for h in (.73, .83): print(f'hardware share {h}: with -75% hardware, running cost must fall {100*(1-(.35-.25*h)/(1-h)):.0f}% for -65% total; hardware cut alone saves {75*h:.0f}%')
    print('memory W at 8 TB/s:', {k: round(64*v) for k, v in dict(HBM_A100=13.1, GDDR7=18.5, LPDDR5X=24).items()})
    print('data pins for 8 TB/s: HBM3E 8x1024 =', 8192, '| GDDR7 at 32 Gb/s', 64000/32, '=', 64000/32/32, 'devices | LPDDR5X at 9.6', round(64000/9.6))
    print('NVIDIA record per GPU', round(2.5e6/288), 'tok/s =', round(2.5e6/288*OPS/13.5e15*100, 1), '% of peak FP4')
    for nre in (3e8, 1e9, 2e9): print(f'R&D ${nre/1e6:.0f}M per box at 1k/10k/100k boxes:', [round(nre/n) for n in (1e3, 1e4, 1e5)])
    print('\nAgainst racks: tok/s per $ and per W of estimated production cost, B300-class rack = 1')
    def scale(m, k): return {a: v*k for a, v in m.items()}
    rack = scale(BOX['B300 server (8)'], 9)      # GB300 NVL72 class: 72 GPUs sharing one copy of the weights
    rubin = dict(rack, cap=72*288e9, bw=72*22*TB, ops=72*50*P, chips=72*(hbm_chip + 288*3.5 + 1500), watts=72*2300 + 18000)  # S: memory, speed, FP4; A: cost, power
    for step in (.05, .02, .01, .005):
        base = None
        for k, m, n in (('B300 rack', rack, 9), ('Rubin rack', rubin, 9), ('design 2, 1 box', BOX['2 stacked + LPDDR (16)'], 1), ('design 2, 9 boxes linked', scale(BOX['2 stacked + LPDDR (16)'], 9), 9), ('2 pessimistic, 9 linked', scale(BOX['2 pessimistic (16)'], 9), 9)):
            s, B = speed(m, step); r = (s/(m['chips'] + n*REST), s/m['watts']); base = base or r
            print(f"{1/step:4.0f} tok/s/user {k:26s} tok/s {s:10.0f} tok/$ x{r[0]/base[0]:.2f} tok/J x{r[1]/base[1]:.2f}")
