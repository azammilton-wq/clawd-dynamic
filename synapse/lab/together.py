"""Several misses at once: does the box still beat Rubin per dollar on coding agents? Each trial draws every unmeasured number. Then: what each lab test adds."""
from limits import *
import cost as CO


def draw(i):
    r = np.random.default_rng(100 + i); t = lambda a, b, c: float(r.triangular(a, b, c)); k = dict(op=t(.85, 1.1, 1.8), mem=t(.7, 1., 2.2), bw=t(.7, 1., 1.15), clk=t(.8, .95, 1.05), eta=t(.82, .87, .90))
    s = CO.stack(dram=t(12e3, 29e3, 46e3), accept=t(.55, .82, .96), bond=t(.75, .92, .98), attach=t(15, 40, 120), probe=t(5, 12, 40), final=t(10, 25, 80))[0]; return k, s, speed(k)


if __name__ == '__main__':
    J = json.load(open(LAB_DIR + '/limits.json'))['rubin']; now = CO.in_box()
    with ProcessPoolExecutor(4) as p: R = list(p.map(draw, range(56)))
    v = np.array([t/(BOX + 96*(s - now))*1e3 for _, s, t in R]); op = np.array([k['op'] for k, _, _ in R]); mem = np.array([k['mem'] for k, _, _ in R]); h, d = J['Rubin, half delay'], J['Rubin today']
    print(f'56 trials: median {np.median(v):.1f} per $1,000, 10 to 90% {np.quantile(v, .1):.1f} to {np.quantile(v, .9):.1f}. Ahead of Rubin with halved delays in {np.mean(v > h)*100:.0f}%, of Rubin today in {np.mean(v > d)*100:.0f}%')
    for lab, m in (('compute energy at or below 1.25 times plan', op <= 1.25), ('above it', op > 1.25), ('compute below 1.25 and memory below 1.4', (op <= 1.25) & (mem <= 1.4))): print(f'  {lab}: {m.sum()} trials, ahead of halved delays in {np.mean(v[m] > h)*100:.0f}%')
    print('link with the result:', {n: round(float(np.corrcoef([k[n] for k, _, _ in R], v)[0, 1]), 2) for n in R[0][0]}, 'stack cost', round(float(np.corrcoef([s for _, s, _ in R], v)[0, 1]), 2))
