"""Steady 3D heat model of the v1-XO package, heatsink and airflow. Needs numpy, scipy.

Finite volumes on the real floorplan: logic (active side down), XO 1, XO 2, TIM1, lid,
TIM2, finned sink. Heat into the board and lid rim is ignored, which reads slightly hot.
"""
import contextlib, io, math, sys
import numpy as np, scipy.sparse as sp
from scipy.sparse.linalg import splu
from dataclasses import replace
from model import best
import v1
with contextlib.redirect_stdout(io.StringIO()):
    sys.path.insert(0, "model3d"); from build import R as RECTS, S

LID, SINK = 31.0, 90.0
# mm2K/W. Bond: hybrid bond 0.6-2.2 measured + DRAM wiring ~1.4 (published). TIMs partly ASSUMED.
STACKS = {"good": dict(bond=2.0, tim1=2.5, tim2=8), "mid": dict(bond=2.6, tim1=12, tim2=15),
          "poor": dict(bond=4.5, tim1=20, tim2=25)}
SOLDER = dict(STACKS["mid"], tim1=3.0)
XO_IN_DRAM = .7                       # ASSUMED share of XO read energy spent inside the DRAM
REFRESH_W = 2.0                       # ASSUMED, taken from the static budget


def heatsink(cfm, W=90, L=90, H=35, t=.5, gap=2.0, base=5, k=200, inlet=35):
    """Aluminium plate fins, ducted. Teertstra Nusselt and developing laminar friction."""
    rho, mu, cp, ka = 1.11, 1.95e-5, 1007, .0274
    b, l, h_, tt = gap/1e3, L/1e3, H/1e3, t/1e3
    n = int((W + gap)/(gap + t)); ch = n - 1
    q = cfm*4.719e-4; V = q/(ch*b*h_); Pr = mu*cp/ka
    Rs = rho*V*b*b/(mu*l)
    Nu = ((Rs*Pr/2)**-3 + (.664*math.sqrt(Rs)*Pr**(1/3)*math.sqrt(1 + 3.65/math.sqrt(Rs)))**-3)**(-1/3)
    h = Nu*ka/b; m = math.sqrt(2*h/(k*tt)); eta = math.tanh(m*h_)/(m*h_)
    hA = h*(2*ch*h_*l*eta + ch*b*l); C = rho*q*cp
    Dh = 2*b*h_/(b + h_); Re = rho*V*Dh/mu; xp = l/(Dh*Re)
    f = math.sqrt((3.44/math.sqrt(xp))**2 + 24**2)/Re
    dp = (4*f*l/Dh + 1.5)*rho*V*V/2
    mass_J = ((W*L*base + n*t*H*L)/1e9)*2700*900
    return dict(R=1/(C*(1 - math.exp(-hA/C))), dp=dp, V=V, n=n, J=mass_J, Re=Re)


def power_map(w, users=8, skew=False, r=None):
    """Watts per block for a power limit w. skew: one half of the tiles does 75% of the work."""
    r = r or best(replace(v1.CHIP, tdp=w), users, 8192, ks=range(8))
    p, _ = v1.power(r, users, 8192); s = w/sum(p.values())      # scale up to exactly w (worst case)
    p = {k: x*s for k, x in p.items()}
    stat = p["Static, clock, refresh"] - REFRESH_W
    area = {k: sum(a*b for _, _, a, b in v) for k, v in RECTS.items()}; A = sum(area.values())
    logic = {k: stat*area[k]/A for k in area}
    logic["compute"] += p["arrays"]; logic["sram"] += p["SRAM"]
    nv = p["NoC and vector"]/(area["noc"] + area["vector"])
    logic["noc"] += nv*area["noc"]; logic["vector"] += nv*area["vector"]
    logic["xoif"] += p["XO RAM reads"]*(1 - XO_IN_DRAM)
    return logic, p["XO RAM reads"]*XO_IN_DRAM + REFRESH_W, skew


class Package:
    def __init__(self, stack, n=40):
        side = lambda a, b, m: np.linspace(a, b, m + 1)[1:]
        half = np.concatenate([side(S/2, LID/2, 6), side(LID/2, SINK/2, 7)])
        e = np.concatenate([-half[::-1], np.linspace(-S/2, S/2, n + 1), half]); self.e = e
        self.d = np.diff(e); c = (e[1:] + e[:-1])/2; N = len(c); self.N, self.n, self.o = N, n, len(half)
        r = np.maximum(*np.meshgrid(abs(c), abs(c), indexing="ij"))
        z = [("logic", .045, 110, S)]*2 + [("bond", .01, .01/stack["bond"]*1e3, S), ("xo1", .04, 110, S),
             ("bond", .01, .01/stack["bond"]*1e3, S), ("xo2", .04, 110, S), ("tim1", .05, .05/stack["tim1"]*1e3, S)]
        z += [("lid", .5, 385, LID)]*3 + [("tim2", .05, .05/stack["tim2"]*1e3, LID)] + [("sink", 1.25, 200, SINK)]*4
        self.z = z; M = len(z)
        k = np.array([np.where(r < s/2, kk, .03) for _, _, kk, s in z])/1e3     # W/mmK
        dz = np.array([t for _, t, _, _ in z]); d = self.d
        idx = np.arange(M*N*N).reshape(M, N, N); I, J, G = [], [], []
        def link(a, b, g): I.append(a.ravel()); J.append(b.ravel()); G.append(g.ravel())
        DZ = dz[:, None, None]
        rx = d[None, :, None]/2/k
        link(idx[:, :-1], idx[:, 1:], DZ*d[None, None, :]/(rx[:, :-1] + rx[:, 1:]))
        ry = d[None, None, :]/2/k
        link(idx[:, :, :-1], idx[:, :, 1:], DZ*d[None, :, None]/(ry[:, :, :-1] + ry[:, :, 1:]))
        self.A = np.outer(d, d); rz = DZ/2/k
        link(idx[:-1], idx[1:], self.A[None]/(rz[:-1] + rz[1:]))
        I, J, G = map(np.concatenate, (I, J, G)); T = M*N*N
        L = sp.coo_matrix((np.r_[-G, -G], (np.r_[I, J], np.r_[J, I])), (T, T)).tocsc()
        self.L = L + sp.diags(-np.asarray(L.sum(1)).ravel()); self.idx, self.M = idx, M; self.lu = {}

    def solve(self, pm, Rsink, amb):
        if Rsink not in self.lu:
            g = np.zeros(self.idx.size); g[self.idx[-1].ravel()] = (self.A/SINK**2/Rsink).ravel()
            self.lu[Rsink] = splu((self.L + sp.diags(g)).tocsc())
        logic, dram, skew = pm; e = self.e; q = np.zeros((self.M, self.N, self.N))
        for k, rs in RECTS.items():
            a = sum(w*h for _, _, w, h in rs); m = np.zeros((self.N, self.N))
            for x, y, w, h in rs:
                ox = np.clip(np.minimum(e[1:], x + w - S/2) - np.maximum(e[:-1], x - S/2), 0, None)
                oy = np.clip(np.minimum(e[1:], y + h - S/2) - np.maximum(e[:-1], y - S/2), 0, None)
                m += np.outer(ox, oy)
            q[0] += logic[k]*m/a
        s = slice(self.o, self.o + self.n)
        for l in (3, 5): q[l, s, s] = dram/2*self.A[s, s]/S**2
        if skew:
            tot = q.sum(); half = self.o + self.n//2
            q[:, :half] *= 1.5; q[:, half:] *= .5; q *= tot/q.sum()
        t = self.lu[Rsink].solve(q.ravel()).reshape(q.shape) + amb
        out = {n: t[i, s, s] for n, i in (("logic", 0), ("xo1", 3), ("xo2", 5))}
        out["sink"] = float((t[-4]*self.A).sum()/SINK**2); out["map"] = t[:, s, s]; out["bal"] = q.sum()
        return out


if __name__ == "__main__":
    print("HEATSINK 90x90x40 mm, aluminium, 0.5 mm fins, 2 mm gaps")
    for c in (10, 15, 20, 30, 40):
        h = heatsink(c); print(f"  {c:2d} CFM ({c*1.699:.0f} m3/h): {h['R']:.3f} K/W, {h['dp']:.0f} Pa, {h['V']:.1f} m/s, {h['n']} fins, Re {h['Re']:.0f}")
    CFM = 20; h = heatsink(CFM); pk = {k: Package(v) for k, v in {**STACKS, "mid+solder": SOLDER}.items()}
    print(f"\nPEAK C at {CFM} CFM   logic / XO1 / XO2 / sink")
    for amb in (35, 45):
        for n, p in pk.items():
            print(f"  air {amb} {n:11s}", "  ".join(
                f"{w}W {o['logic'].max():5.1f} {o['xo1'].max():5.1f} {o['xo2'].max():5.1f} {o['sink']:5.1f}"
                for w in (65, 75, 100) for o in [p.solve(power_map(w), h["R"], amb)]))
    p = pk["mid"]; o = p.solve(power_map(75), h["R"], 35)
    print("\nMEAN LAYER C, 75 W mid:", [(z[0], round(float(o["map"][i].mean()), 1)) for i, z in enumerate(p.z)])
    print("uneven load 75 W: XO1 peak", {n: round(pk[n].solve(power_map(75, skew=True), h["R"], 35)["xo1"].max(), 1) for n in pk})
    print("AIRFLOW, XO1 peak, 35 C air:", {n: {c: [round(pk[n].solve(power_map(w), heatsink(c)["R"], 35)["xo1"].max(), 1)
          for w in (65, 75)] for c in (10, 20, 30)} for n in ("mid", "mid+solder")})
    # transients: chip and lid settle in seconds; the sink sets the slow part
    for n in ("mid", "mid+solder"):
        a, b = (pk[n].solve(power_map(w), h["R"], 35) for w in (65, 100)); tau = h["R"]*h["J"]
        gap = b["xo1"].max() - 85; slow = b["sink"] - a["sink"]
        burst = "no limit" if gap <= 0 else ("0 s" if gap >= slow else f"{-tau*math.log(gap/slow):.0f} s")
        print(f"{n}: 100 W burst from 65 W before 85 C: {burst} (sink time constant {tau:.0f} s);"
              f" fan failure at 65 W, no cooling: {(85 - a['xo1'].max())*h['J']/65:.0f} s to 85 C")
