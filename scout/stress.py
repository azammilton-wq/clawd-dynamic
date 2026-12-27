"""Thermal stress in the v1-XO package. Axisymmetric 8-node FEM, needs numpy and scipy.

Square parts are modelled as discs of equal area. The TIM yields (secant stiffness, J2);
everything else is elastic. All parts are taken as stress-free at 157 C, where indium freezes.
Corners of the square die see more strain than this model shows.
"""
import math
import numpy as np, scipy.sparse as sp
from scipy.sparse.linalg import splu

RD, RL, RS = (s/math.sqrt(math.pi) for s in (12.24, 31, 35))       # die, lid, substrate radii
RIM = (15.2, 16.3)                                                 # inner and outer edge of the lid seal ring
T0 = 157
#        E GPa, nu, CTE ppm/K, yield MPa.  Typical handbook-type values: ASSUMED unless noted
MAT = {"substrate": (22, .3, 15, None), "underfill": (8, .33, 28, None), "si": (165, .22, 2.8, None),
       "bond": (70, .2, 1.0, None), "cu": (120, .34, 17, None), "seal": (.01, .4, 150, None),
       "indium": (11, .45, 32, 2.0),                 # yield 1-3 MPa at 20 C, published
       "polymer": (.01, .45, 100, None), "hard": (69, .4, 16, None)}    # hard = gold-tin type


def mesh_and_solve(T, tim="indium", h=.2, si=(.10, .04, .04), lid=1.5, sy=None, layers=None, radii=None, nr=34, crack=None, mats=None):
    """T: single temperature or {material zone: T}. Returns stress/strain at Gauss points.
    crack: (layer index whose lower face is split, number of element columns split from the die edge)."""
    MAT = {**globals()["MAT"], **(mats or {})}
    layers = layers or [("substrate", 1.2, 4), ("underfill", .08, 2), ("si", si[0], 3), ("bond", .01, 1),
                        ("si", si[1], 2), ("bond", .01, 1), ("si", si[2], 2), ("tim", h, 3), ("cu", lid, 5)]
    rd, rl, rs = radii or (RD, RL, RS)
    u = np.linspace(0, 1, nr + 1); die = rd*(1 - (1 - u)**2.2)       # fine near the die edge
    re = list(die)
    if rl > rd: re += list(rd + (RIM[0] - rd)*np.linspace(0, 1, 13)[1:]**1.5) + [RIM[1], rl]
    if rs > rl: re += [rs]
    re = np.array(re); ze, lay = [0.], []
    for i, (m, t, n) in enumerate(layers):
        for _ in range(n): ze.append(ze[-1] + t/n); lay.append(i)
    ze = np.array(ze); NR, NZ = len(re) - 1, len(ze) - 1; name = [l[0] for l in layers]
    els = []
    for i in range(NR):
        rc = (re[i] + re[i+1])/2
        for j in range(NZ):
            l = lay[j]; m = name[l]
            if len(layers) == 9:
                if l == 0: pass
                elif l == 8: m = m if rc < rl else None
                elif rc > rd: m = None if rc < RIM[0] or rc > rl else ("seal" if l == 1 else "cu")
            if m: els.append((i, j, l, tim if m == "tim" else m))
    nid = {}; jc, ic = (lay.index(crack[0]), 2*(nr - crack[1])) if crack else (-1, 0)
    up = lambda a, b, j: int(crack is not None and b == 2*jc and j >= jc and a > ic)      # upper face copy
    node = lambda a, b, j: nid.setdefault((a, b, up(a, b, j)), len(nid))
    con = np.array([[node(2*i+a, 2*j+b, j) for a, b in ((0,0),(2,0),(2,2),(0,2),(1,0),(2,1),(1,2),(0,1))] for i, j, _, _ in els])
    R2 = np.interp(np.arange(2*NR+1)/2, np.arange(NR+1), re); Z2 = np.interp(np.arange(2*NZ+1)/2, np.arange(NZ+1), ze)
    xy = np.array([(R2[a], Z2[b]) for a, b, _ in nid]); X = xy[con]
    pair = [(nid[(a, b, 0)], n) for (a, b, u), n in nid.items() if u]; shut = np.zeros(len(pair), bool)
    E, nu, al, _ = (np.array([MAT[e[3]][k] if MAT[e[3]][k] is not None else 0 for e in els], float) for k in range(4))
    E = E*1e3; is_t = np.array([layers[e[2]][0] == "tim" for e in els])
    Tm = np.array([T.get(layers[e[2]][0], T["si"]) if isinstance(T, dict) else T for e in els])
    eth = al*1e-6*(Tm - T0)
    yld = (sy if sy is not None else MAT[tim][3]) if is_t.any() else None
    g = 1/math.sqrt(3); B, wt, pos = [], [], []
    for s, t in ((-g,-g),(g,-g),(g,g),(-g,g)):
        a = np.array([-1,1,1,-1]); b = np.array([-1,-1,1,1])
        N = np.r_[(1+s*a)*(1+t*b)*(s*a+t*b-1)/4, (1-s*s)*(1-t)/2, (1+s)*(1-t*t)/2, (1-s*s)*(1+t)/2, (1-s)*(1-t*t)/2]
        ds = np.r_[a*(1+t*b)*(2*s*a+t*b)/4, -s*(1-t), (1-t*t)/2, -s*(1+t), -(1-t*t)/2]
        dt = np.r_[b*(1+s*a)*(2*t*b+s*a)/4, -(1-s*s)/2, -t*(1+s), (1-s*s)/2, -t*(1-s)]
        J = np.stack([np.einsum("k,ekc->ec", d, X) for d in (ds, dt)], 1); det = np.linalg.det(J)
        dN = np.einsum("eab,bk->eak", np.linalg.inv(J), np.stack([ds, dt])); r = X[:, :, 0] @ N
        b_ = np.zeros((len(els), 4, 16)); b_[:, 0, ::2] = dN[:, 0]; b_[:, 1, 1::2] = dN[:, 1]
        b_[:, 2, ::2] = N/r[:, None]; b_[:, 3, ::2] = dN[:, 1]; b_[:, 3, 1::2] = dN[:, 0]
        B.append(b_); wt.append(det*r*2*math.pi); pos.append(np.c_[r, X[:, :, 1] @ N])
    B, wt, pos = np.stack(B, 1), np.stack(wt, 1), np.stack(pos, 1)
    K0 = (E/3/(1-2*nu))[:, None]*np.ones(4); G0 = (E/2/(1+nu))[:, None]*np.ones(4); G = G0.copy()
    dof = np.stack([2*con, 2*con+1], 2).reshape(len(els), 16); nd = 2*len(xy)
    I, Jx = np.repeat(dof, 16, 1).ravel(), np.tile(dof, (1, 16)).ravel()
    fix = [2*n for (a, b, _), n in nid.items() if a == 0] + [2*nid[(0, 0, 0)] + 1]; free = np.setdiff1d(np.arange(nd), fix)
    P = np.zeros((4, 4)); P[:3, :3] = 1; D = np.diag([2, 2, 2, 1.]) - 2/3*P
    e0 = eth[:, None, None]*np.array([1, 1, 1, 0.])
    for it in range(250):
        C = K0[..., None, None]*P + G[..., None, None]*D
        BC = np.einsum("egia,egij->egaj", B, C)*wt[..., None, None]
        Ke = np.einsum("egaj,egjb->eab", BC, B); fe = np.einsum("egaj,egj->ea", BC, np.broadcast_to(e0, B.shape[:2] + (4,)))
        K = sp.coo_matrix((Ke.ravel(), (I, Jx)), (nd, nd)).tocsc(); f = np.bincount(dof.ravel(), fe.ravel(), nd)
        if shut.any():                                    # crack faces may press together but not overlap
            q = np.array(pair)[shut]*2 + 1; pen = np.full(len(q), 1e8)
            K = K + sp.coo_matrix((np.r_[pen, pen, -pen, -pen], (np.r_[q[:, 0], q[:, 1], q[:, 0], q[:, 1]],
                                   np.r_[q[:, 0], q[:, 1], q[:, 1], q[:, 0]])), (nd, nd)).tocsc()
        U = np.zeros(nd); U[free] = splu(K[free][:, free]).solve(f[free])
        ee = np.einsum("egia,ea->egi", B, U[dof]) - e0; sig = np.einsum("egij,egj->egi", C, ee)
        d = ee[..., :3] - ee[..., :3].mean(-1, keepdims=True)
        eq = np.sqrt(2/3*((d**2).sum(-1) + ee[..., 3]**2/2))
        now = np.array([U[2*b+1] - U[2*a+1] < (1e-9 if c else 0) for (a, b), c in zip(pair, shut)], bool)
        done = it > 0 and (now == shut).all() if pair else True; shut = now
        if yld:
            new = np.where(is_t[:, None], np.minimum(G0, yld/3/np.maximum(eq, 1e-12)), G0)
            done = done and np.abs(new/G - 1)[is_t].max() < .005; G = new
        if done: break
    lin = K0/2*ee[..., :3].sum(-1)**2 + 1.5*G0*eq**2           # energy density; yielded TIM is capped
    if yld: lin = np.where(is_t[:, None] & (3*G0*eq > yld), K0/2*ee[..., :3].sum(-1)**2 + yld*eq - yld**2/6/G0, lin)
    energy = float((lin*wt).sum())                              # N mm
    s1 = (sig[..., 0]+sig[..., 1])/2 + np.hypot((sig[..., 0]-sig[..., 1])/2, sig[..., 3])
    layer = np.array([e[2] for e in els]); mat = np.array([e[3] for e in els])
    uz = {k[:2]: U[2*n+1] for k, n in nid.items() if not k[2]}
    return dict(sig=sig, p1=np.maximum(s1, sig[..., 2]), eq=eq, pos=pos, w=wt, layer=layer, mat=mat, uz=uz, R2=R2, Z2=Z2,
                it=it, conv=bool(done), energy=energy, re=re, open=float((~shut).mean()) if pair else 0, resid=np.abs(K @ U - f)[free].max())


def summary(o):
    """Silicon tension away from the 20 um corner zone, TIM strain, warpage."""
    r = o["pos"][..., 0]; ok = r < RD - .02; out = {}
    si = [2, 4, 6]
    out["si_tension"] = max(o["p1"][o["layer"] == l][ok[o["layer"] == l]].max() for l in si)
    out["si_inplane"] = [round(float(np.average(o["sig"][o["layer"] == l][..., 0][r[o["layer"] == l] < 3], weights=o["w"][o["layer"] == l][r[o["layer"] == l] < 3]))) for l in si]
    b = o["layer"] == 3; near = ok & (r > RD - .5)
    out["bond_peel"] = o["sig"][b][..., 1][near[b]].max()
    t = o["layer"] == 7; edge = r[t] > RD - 1
    out["tim_edge_strain"] = float(np.average(o["eq"][t][edge], weights=o["w"][t][edge]))
    top = [(o["R2"][a], z) for (a, b_), z in o["uz"].items() if b_ == 2*6 and o["R2"][a] <= RD + 1e-9]   # die underside
    out["die_warp_um"] = 1e3*(max(z for _, z in top) - min(z for _, z in top))
    out["conv"] = o["conv"]
    return out


def bond_G(T, face, sizes=(.05, .2, .6), nr=34, **kw):
    """Energy released per area (J/m2) as an edge crack under layer `face` grows, for several lengths in mm."""
    re = RD*(1 - (1 - np.linspace(0, 1, nr + 1))**2.2); out = []
    for a in sizes:
        n = int(np.argmin(abs((RD - re[::-1][:nr]) - a))); n = max(n, 1)
        o = [mesh_and_solve(T, nr=nr, crack=(face, m), **kw) for m in (n, n + 1)]
        area = math.pi*(re[nr - n]**2 - re[nr - n - 1]**2)
        out.append(((o[0]["energy"] - o[1]["energy"])/area*1e3, o[0]["open"], all(x["conv"] for x in o)))
    return out


HOT = dict(si=80, tim=75, cu=68, underfill=78, substrate=65, bond=80)    # from thermal.py, ~75 W
LOWCTE = {"substrate": (22, .3, 8, None)}                   # low-expansion organic, ASSUMED
GLASS = {"substrate": (50, .25, 5, None)}                   # glass-core base, ASSUMED effective values
CASES = [("indium 0.05", dict(h=.05)), ("indium 0.2", dict(h=.2)), ("indium 0.2, yield 6", dict(sy=6)), ("polymer 0.05", dict(tim="polymer", h=.05)),
         ("gold-tin 0.05", dict(tim="hard", h=.05)), ("indium 0.2, 0.3 mm cap", dict(si=(.10, .04, .30))),
         ("indium 0.2, low-CTE base", dict(mats=LOWCTE)), ("polymer, low-CTE base", dict(tim="polymer", h=.05, mats=LOWCTE)),
         ("indium 0.2, glass base", dict(mats=GLASS)), ("polymer, glass base", dict(tim="polymer", h=.05, mats=GLASS))]


def report(case):
    name, kw = case; lines = []
    for T in (25, -40, HOT):
        k = dict(kw)
        if T == -40 and "indium" in name: k["sy"] = 6            # ASSUMED cold yield
        s = summary(mesh_and_solve(T, **k)); g = [bond_G(T, l, **k) for l in (3, 5)]
        lines.append(f"{name:25s}{'hot' if isinstance(T, dict) else T:>4}  Si tension {s['si_tension']:4.0f}  in-plane {s['si_inplane']}  TIM strain {s['tim_edge_strain']:.4f}"
                     f"  warp {s['die_warp_um']:3.0f} um  G J/m2 logic-XO1 {[round(x[0], 2) for x in g[0]]} XO1-XO2 {[round(x[0], 2) for x in g[1]]}"
                     f"  open {[round(x[1], 1) for x in g[0]]}  {'' if s['conv'] and all(x[2] for y in g for x in y) else 'NOT CONVERGED'}")
    return lines


if __name__ == "__main__":
    import sys
    from multiprocessing import Pool
    CASES = [c for c in CASES if len(sys.argv) < 2 or sys.argv[1] in c[0]]         # optional name filter
    with Pool(4) as p:
        for l in p.imap(report, CASES, chunksize=1): print(*l, sep="\n", flush=True)
