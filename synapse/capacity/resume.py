"""How long a paused chat takes to come back, and which connection is enough. Each chat belongs to one board (its history is split over that board's 6 modules)."""
from sessions import *
# GB/s usable each way per board. S: PCIe 5.0 x16 is 63 before overheads, 6.0 doubles it, one x32 LPDDR5X package is 38. A: 80% usable.
LINK = {'host memory, PCIe 5.0 x8 per board': 25, 'host memory, PCIe 5.0 x16 per board': 50, 'host memory, PCIe 6.0 x16 per board': 100, 'LPDDR5X, 1 package per module': 6*38.4*.8, 'LPDDR5X, 2 packages per module': 6*76.8*.8}
DISK, SETUP = 12*10e9, 100e-6                                                   # S: about 12 GB/s a disk, 10 used; A: 0.1 ms to start


def queue(x, lam, T1, bw, boards=4, seed=3, dead=0, slow=1.):
    """First come, first served on each board's link. Returns seconds from the tool answer to the chat being back."""
    r = np.random.default_rng(seed); q = np.flatnonzero(~x['begin'] & np.isfinite(x['gap'])); m = 40000; i = r.choice(q, m); t = np.cumsum(r.exponential(1/(lam*(~x['begin']).mean()), m)); b = r.integers(0, boards - dead, m)
    s = size(x['ctx'][i]); disk = x['gap'][i] > T1; serve = np.maximum(s/(bw*1e9*slow), disk*s/DISK) + SETUP; out = np.zeros(m); free = np.zeros(boards)
    for k in range(m): st = max(t[k], free[b[k]]); free[b[k]] = st + serve[k]; out[k] = free[b[k]] - t[k]
    return out, (serve.sum()/(boards - dead)/t[-1])


if __name__ == '__main__':
    for mix in MIX:
        x = make(6000, MIX[mix], 4); z = steady(x, 768e9*.92, (12*6.4 - 3.1)*1e12*.9); step = np.mean(x['out'])/400; sz = size(x['ctx'][~x['begin']])
        print(f"{mix}: {z['steps']:.1f} model calls/s, paused chat {np.median(sz)/1e9:.1f} GB median, {np.quantile(sz, .95)/1e9:.1f} at 95%; a call writes for {step:.1f} s on average")
        for n, bw in LINK.items():
            o, u = queue(x, z['steps'], z['T1'], bw); print(f'  {n:38s} link busy {u*100:3.0f}%, back in {np.median(o)*1e3:4.0f} ms median, {np.quantile(o, .95)*1e3:5.0f} at 95%, {np.quantile(o, .99)*1e3:5.0f} at 99%; adds {o.mean()/step*100:.1f}% to a call, holds {z["steps"]*o.mean():.1f} chat slots')
        for lab, k in (('twice the calls', dict(lam=2)), ('one board out, same calls', dict(dead=1)), ('link at half speed', dict(slow=.5))):
            f = k.pop('lam', 1); o, u = queue(x, z['steps']*f, z['T1'], 50, **k); print(f'    x16, {lab:28s} busy {u*100:3.0f}%, median {np.median(o)*1e3:.0f} ms, 95% {np.quantile(o, .95)*1e3:.0f}, 99% {np.quantile(o, .99)*1e3:.0f}')
    w = 1.56e12; print(f'start-up: {w/1e12:.2f} TB of weights from 12 disks in {w/min(DISK, 200e9):.0f} s; whole host lost: {z["live"]:.0f} chats read again would take the box {z["live"]*work(x, True).mean()/60 - z["live"]*work(x, False).mean()/60:.0f} minutes')
