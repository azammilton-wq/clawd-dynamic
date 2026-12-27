"""M-X step 5, heat. Steady 3D conduction from the compute die, through both DRAM layers, to water. W, mm, K. S sourced, A assumed.
Sides and bottom lose no heat (slightly pessimistic at the die edge)."""
import numpy as np, scipy.sparse as sp
from concurrent.futures import ProcessPoolExecutor
from scipy.sparse.linalg import splu
TX, TY = 2.0, 1.25                                                              # one tile, under 2 x 2 bank slots
AREA = {'compute': .914, 'other': .775, 'blank': .811}                          # mm2 per tile, from tile.py
# mm2K/W. a: compute wiring + bond + DRAM 1 wiring; b: bond + DRAM 2 wiring; tim: paste. S for bonds (0.6 to 2.2) and DRAM wiring (1.4), A for compute wiring and paste.
STACK = {'good': dict(a=3.0, b=2.0, tim=3.), 'mid': dict(a=4.6, b=2.6, tim=12.), 'poor': dict(a=7.0, b=4.5, tim=20.)}
PLATE = 43.                                                                     # S: measured chip to coolant, paste included
WATER, KSI = 40., 110.
# W per compute die: rows, other logic (idle, memory interface), DRAM 1, DRAM 2. From the box model; filled by load()


def load(case=None, module=None, hot=1.):
    """Split of one die's power. Memory energy: 0.88 of 1.5 pJ/bit is spent in the DRAM. Links are on separate chips."""
    c = dict(code=dict(rows=326, mem=185, idle=175), long=dict(rows=380, mem=247, idle=175))[case or 'long']; f = 1.
    if module: f = (module - 49 - c['idle'])/(c['rows'] + c['mem'])
    m, i = c['mem']*f*hot, c['idle'] - 12; d = (m*.88/1.5 + 12)/2/4
    area = AREA['compute'] + AREA['other']; return dict(rows=(c['rows']*f*hot + i*AREA['compute']/area)/4, other=(i*AREA['other']/area + m*.62/1.5)/4, d1=d, d2=d)


class Stack:
    def __init__(self, lx, ly, nx, ny, a=4.6, b=2.6, tim=12., thick=.3, die=.1, plate=PLATE, void=None):
        self.lx, self.ly, self.nx, self.ny = lx, ly, nx, ny; dx, dy = lx/nx, ly/ny; cu = 3.; film = plate - 12 - cu/.385; self.film = film
        z = [('si', die/2)]*2 + [('d1', .04)] + [('d2', thick/2)]*2 + [('cu', cu/3)]*3; gap = {1: a, 2: b, 4: tim}        # resistance added above layer i
        M = len(z); k = np.array([(KSI if n != 'cu' else 385.)/1e3 for n, _ in z]); t = np.array([x for _, x in z]); idx = np.arange(M*nx*ny).reshape(M, nx, ny); I, J, G = [], [], []
        def link(p, q, g): I.append(p.ravel()); J.append(q.ravel()); G.append(np.broadcast_to(g, p.shape).ravel())
        g3 = (k*t)[:, None, None]; link(idx[:, :-1], idx[:, 1:], g3*dy/dx); link(idx[:, :, :-1], idx[:, :, 1:], g3*dx/dy)
        x, y = np.meshgrid((np.arange(nx) + .5)*dx, (np.arange(ny) + .5)*dy, indexing='ij'); self.x, self.y = x, y
        for i in range(M - 1):
            r = np.full((nx, ny), t[i]/2/k[i] + t[i+1]/2/k[i+1] + gap.get(i, 0))
            if void and i == (void[3] if len(void) > 3 else 1): r = r + np.where(np.hypot(x - void[0], y - void[1]) < void[2], 40., 0)                    # A: 1 um air gap
            link(idx[i], idx[i+1], dx*dy/r)
        I, J, G = map(np.concatenate, (I, J, G)); T = M*nx*ny; L = sp.coo_matrix((np.r_[-G, -G], (np.r_[I, J], np.r_[J, I])), (T, T)).tocsc(); top = np.zeros(T); top[idx[-1].ravel()] = dx*dy/(film + t[-1]/2/k[-1])
        self.lu = splu((L + sp.diags(-np.asarray(L.sum(1)).ravel() + top)).tocsc()); self.shape = M, nx, ny; self.top = top; self.dA = dx*dy; self.cap = np.repeat(t*np.array([1.66 if n != 'cu' else 3.45 for n, _ in z])*dx*dy, nx*ny)*1e-3

    def solve(self, q1, qd1, qd2, water=WATER):
        """W per cell in the top of the compute die, DRAM 1 and DRAM 2. Returns the temperature field."""
        q = np.zeros(self.shape); q[1], q[2], q[3] = q1, qd1, qd2; self.q = q; return self.lu.solve(q.ravel()).reshape(self.shape) + water


def blocks(x, y, pieces=4):
    """Where a tile's rows sit. pieces 1: one block; 4: one quarter of the rows under each bank slot."""
    u, v = np.mod(x, TX), np.mod(y, TY)
    if pieces == 4: u, v, sx, sy = np.mod(u, TX/2), np.mod(v, TY/2), TX/2, TY/2
    else: sx, sy = TX, TY
    f = (AREA['compute']/TX/TY)**.5; return (abs(u - sx/2) < sx*f/2 + 1e-9) & (abs(v - sy/2) < sy*f/2 + 1e-9)


def cell(p, pieces=4, n=40, tiles=1, weight=None, **k):
    """Tile by tile picture. p: watts of one die from load(). weight: factor on power per position."""
    nx, ny = n*tiles, int(n*TY/TX)*tiles; s = Stack(TX*tiles, TY*tiles, nx, ny, **k); m = blocks(s.x, s.y, pieces); N = tiles**2
    q = p['rows']/160*N*m/m.sum() + p['other']/160*N*(~m)/(~m).sum(); u = N/160/m.size; w = 1 if weight is None else weight(s.x, s.y)
    return s, q*w, p['d1']*u*np.ones_like(q)*w, p['d2']*u*np.ones_like(q)*w


def peak(p, water=WATER, **k):
    s, *q = cell(p, **k); t = s.solve(*q, water); return dict(compute=t[1].max(), dram1=t[2].max(), dram2=t[3].max(), mean1=t[2].mean())


def die(p, half=1., water=WATER, n=(80, 80), **k):
    """Whole die, rows spread evenly; one half of the die does 'half' times its share."""
    s = Stack(20, 20, *n, **k); w = np.where(s.x < 10, half, 2 - half); u = w/w.size; t = s.solve((p['rows'] + p['other'])*u, p['d1']*u, p['d2']*u, water); return dict(compute=t[1].max(), dram1=t[2].max())


def one(a): f, p, k = a; return (peak if f == 'peak' else die)(p, **k)
fmt = lambda r: ' '.join(f'{a} {v:.1f}' for a, v in r.items())

if __name__ == '__main__':
    J = []; add = lambda lab, f, p, **k: J.append((lab, (f, p, k)))
    for lab, p in (('code, 746 W', load('code')), ('100K chats, 856 W', load('long')), ('burst, 998 W', load('long', 998))):
        for n, s in STACK.items(): add(f'{lab}, {n} stack', 'peak', p, **s)
    p = load('long'); add('856 W: rows in one block per tile', 'peak', p, pieces=1); add('burst, rows in one block', 'peak', load('long', 998), pieces=1)
    for t in (.05, .1, .2, .5, .7): add(f'856 W: DRAM 2 {t*1e3:.0f} um thick', 'peak', p, thick=t)
    for d in (.05, .2): add(f'856 W: compute die {d*1e3:.0f} um thick', 'peak', p, die=d)
    for w in (30, 45, 50): add(f'856 W, {w} C water', 'peak', p, water=w)
    add('856 W, plate 30% worse', 'peak', p, plate=PLATE*1.3); add('burst, plate 30% worse, poor stack', 'peak', load('long', 998), plate=PLATE*1.3, **STACK['poor'])
    for h in (1., 1.2, 1.5): add(f'856 W, half the die at {h}x', 'die', p, half=h)
    for r in (.15, .4, .8): add(f'856 W, bubble radius {r*1e3:.0f} um over a row block', 'peak', p, tiles=2, n=50, void=(1.5, .9375, r))
    add('856 W, bubble 800 um between the DRAM layers', 'peak', p, tiles=2, n=50, void=(1.5, .9375, .8, 2))
    add('all rows always busy, 2.6 kW module', 'peak', dict(rows=494 + 22, other=19 + 65, d1=47, d2=47))
    with ProcessPoolExecutor() as e:
        for (lab, _), r in zip(J, e.map(one, [j for _, j in J])): print(f'{lab:52s}', fmt(r), flush=True)
    s, *q = cell(p); t = s.solve(*q)                                            # pump stops: no heat leaves
    P = s.q.sum(); C = s.cap.sum(); print(f'energy check: in {P:.4f} W, out {((t[-1].ravel() - WATER)*s.top[-t[-1].size:]).sum():.4f} W'); print(f'pump stops: {P/C:.0f} K/s, {(95 - t[2].max())/(P/C)*1e3:.0f} ms from {t[2].max():.0f} to 95 C')
    q1 = 494/160/AREA['compute']*1e6                                            # full speed for a short time: silicon as a half space
    for us in (5, 20, 100, 1000): print(f'all rows busy for {us} us: +{2*q1/KSI*(KSI/1.66e6*us*1e-6/np.pi)**.5:.1f} K in the compute die')
