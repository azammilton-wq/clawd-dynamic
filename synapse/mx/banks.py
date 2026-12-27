"""Bank-level timing of expert reads on one compute die: every bank streams its own rows; the slowest bank sets the pace."""
import numpy as np
NB, OPEN, REFGAP, REFT, GUARD = 1194, 188e-9, 16e-3/8320, 48e-9, .02        # banks in use, s per 2 KB row, refresh spacing, stall, guard chance
EXPERT = 3*3584*3072*.53125
PEAK = NB*2048/OPEN                                                          # B/s per die
def read(k, parts=1, packed=True, trials=60, seed=0):
    """Time to read k experts one after another, each cut into `parts` over that many dies. Returns share of peak reached."""
    r = np.random.default_rng(seed); pg = EXPERT/parts/2048; T = []
    for _ in range(trials):
        n = np.zeros(NB)
        for _ in range(k):
            s = r.integers(NB) if packed else 0; whole, rest = divmod(int(np.ceil(pg)) + (1 if packed else 0), NB); n += whole; n[(s + np.arange(rest)) % NB] += 1
        t = n*OPEN; t += (np.floor(t/REFGAP + r.uniform(0, 1, NB)) + r.binomial(n.astype(int), GUARD))*REFT; T.append(t.max())
    return k*EXPERT/parts/PEAK/np.mean(T)
if __name__ == '__main__':
    print(f'peak with 597 banks per layer: {PEAK/1e12:.1f} TB/s per die, {4*PEAK/1e12:.0f} per module')
    for k in (1, 2, 4, 8, 16): print(f'  {k:2d} experts in a row: whole expert on one die, packed {read(k)*100:.0f}%, each starting at bank 0 {read(k, packed=False)*100:.0f}% | cut over 4 dies, packed {read(k, 4)*100:.0f}%, bank 0 {read(k, 4, False)*100:.0f}%')
