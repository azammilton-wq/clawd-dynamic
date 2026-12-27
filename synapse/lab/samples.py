"""How many bonded parts a lab needs, so that a pass means something. Counts, chance of a wrong verdict. C calculated."""
import numpy as np
from scipy.stats import beta, binom, chi2
from scipy.optimize import brentq


def lower(good, n, conf=.9): return 0. if good == 0 else float(beta.ppf(1 - conf, good, n - good + 1))      # true yield is at least this
def need(target, conf=.9, bad=0): return next(n for n in range(bad + 1, 5000) if lower(n - bad, n, conf) >= target)


def voids_upper(found, area, conf=.9): return chi2.ppf(conf, 2*(found + 1))/2/area                          # defects per cm2


if __name__ == '__main__':
    print('Whole parts of 400 mm2: bonded parts needed to show a yield per bond with 90% confidence'); 
    for t in (.75, .8, .85, .92): print(f'  {t:.2f}: {need(t)} with no failures, {need(t, bad=1)} with one, {need(t, bad=3)} with three')
    print('Void counts use every cm2 instead. Upper limit on voids per cm2 at 90%:')
    for n in (5, 10, 20, 40): a = n*2*4.; print(f'  {n} stacks, {a:.0f} cm2 of bonds: 0.1 a cm2 expected finds {a*.1:.0f}, shows below {voids_upper(round(a*.1), a):.2f}')
    n = 20
    for real in (.70, .80, .92, .97):
        p = binom.sf(2*n - 7 - 1, 2*n, real); print(f'  rule "at most 7 bad of {2*n} bonds" passes a process whose true yield is {real:.2f} in {p*100:.1f}% of cases')
    print('Bond wires: a chain test of', n, 'stacks x 2 bonds x 200,000 wires =', f'{n*2*2e5:,.0f}', 'wires; none open shows under', f'{chi2.ppf(.9, 2)/2/(n*2*2e5):.1e}', 'open per wire; the design allows 1e-3')
    print('Retention: weak cells at 85 C, 16 ms: 32,457 expected in 10.7 GB. On 16 GB of bought DRAM we expect', round(32457*16/10.74), 'so counting error is under 1%')
