"""What must phase 2 (M-X memory) deliver for AI-1K v2 to beat Rubin on parts cost at 400 tok/s? 120 trials per case."""
import sys, k3_spec
from ai1k_check import *
k3_spec.GRID = sorted({int(round(1.1**i)) for i in range(84)})
CASE = {'today: bonds 85-96%, $20-60/GB': ((20, 60), (.85, .96), (.016, .06), (.5, 1.3)), 'bonds 97-99%': ((20, 60), (.97, .99), (.016, .06), (.5, 1.3)),
        'bonds 97-99%, $15-30/GB': ((15, 30), (.97, .99), (.016, .06), (.5, 1.3)), 'also memory 2-4 pJ/bit': ((15, 30), (.97, .99), (.016, .032), (.5, 1.3)),
        'M-X steps 1 to 3 (95-99%, 1-2.5 pJ/bit)': ((20, 60), (.95, .99), (.008, .020), (.5, 1.3)),
        'also arithmetic energy 30% lower': ((15, 30), (.97, .99), (.016, .032), (.4, .9))}
name = list(CASE)[int(sys.argv[1])]; g, y, h, o = CASE[name]; r = np.random.default_rng(11); base = {s: rub(s, KD(m)) for s, m in ((400, 4.73),)}[400]; v = []; w = []
for _ in range(120):
    x = result(400, 24, 2, 1.5, ovh=r.uniform(4, 20)*U, hot=r.uniform(.5, 1), eff=r.uniform(.35, .65), op=r.uniform(*o), hotj=r.uniform(*h)*1e-9, dens=r.uniform(.8, 1.4))
    v.append((x[0] if x else 0)/price(400, 24, 2, usd_gb=r.uniform(*g), by=r.uniform(*y), d0=r.uniform(.07, .15))*1e3); w.append(base*r.uniform(.7, 1.1))
mid = price(400, 24, 2, usd_gb=sum(g)/2, by=sum(y)/2); print(f'{name:36s} median {np.median(v):4.0f}/k$ (10-90%: {np.percentile(v, 10):.0f} to {np.percentile(v, 90):.0f}), box ${mid/1e3:.0f}k, ahead of Rubin in {np.mean(np.array(v) > np.array(w))*100:.0f}% of trials')
