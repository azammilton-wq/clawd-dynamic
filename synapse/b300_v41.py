"""DeepSeek V4.1 Flash on one 8x B300 server, against independent measurements."""
from serve import *
def dev(mean): return DS(mean)
r1, r8 = 1 + .19*5, 1 + .12*5                 # S: random-text draft acceptance at 1K and 8K
CASES = [(128, 1024, r1, 64990, 24.8), (1024, 1024, r1, 54985, 28.8), (8192, 1024, r8, 29500, 52.8), (2048, 128, r1, 19753, 74.4)]
if __name__ == '__main__':
    print(f'V4.1 Flash: total {V41.total/1e9:.0f}B, active {V41.active/1e9:.1f}B'); err = []
    for i, o, a, real, tp in CASES:
        s = serve(V41, B300, 8, 1, 2048, i, o, dev(a), steps=1500)
        lo, hi = band(lambda f, mm: serve(V41, B300, 8, 1, 2048, i, o, dev(a), steps=250, f=f, mem=mm)['out'], 16)
        err.append(s['out']/real - 1)
        print(f"{i:5d}->{o:4d} out sim {s['out']:7.0f} [{lo:.0f} to {hi:.0f}] real {real} {100*err[-1]:+.0f}% | ms/token {s['tpot']*1e3:.1f} real {tp} | {s['watts']:.0f} W/GPU, {s['system']/1e3:.1f} kW, {s['j_tok']:.2f} J/token, step {s['step']*1e3:.0f} ms")
    print('\nSame settings, copying the benchmark: all requests sent at once, timed to the last (number of waves unknown, A)')
    for i, o, a, real, tp in CASES:
        x = [serve(V41, B300, 8, 1, 2048, i, o, dev(a), waves=w) for w in (2, 4, 8)]
        print(f'{i:5d}->{o:4d} real {real} {tp} ms |', ' | '.join(f"{w} waves {s['out']:.0f} {100*(s['out']/real - 1):+.0f}% {s['tpot']*1e3:.1f} ms" for w, s in zip((2, 4, 8), x)))
    s = serve(V41, B300, 8, 1, 64, 8192, 1, NONE, steps=300); print(f"prompt only 8K: sim {s['prompt']:.0f} real 658000 {100*(s['prompt']/658e3 - 1):+.0f}%")
    t, j, o = cost(V41, B300, 8, 1, 256, 6, 500, 1500, 1024, dev(r1), detail=True); print('1K->1K step, ms:', {k: round(float(x)*1e3, 1) for k, x in o.items()})
