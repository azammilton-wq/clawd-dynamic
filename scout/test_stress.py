"""Bilayer disc against the exact Timoshenko curvature; uniform material must be stress-free."""
from stress import *
def bil(m1, t1, m2, t2, dT=-100):
    o = mesh_and_solve(T0 + dT, layers=[(m1, t1, 4), (m2, t2, 4)], radii=(20, 20, 20), nr=20)
    z = {o["R2"][a]: u for (a, b), u in o["uz"].items() if b == 0}; r = sorted(z); q = [x for x in r if x < 8]
    return o, 2*np.polyfit(np.array(q)**2, [z[x] for x in q], 1)[0]
E1, n1, a1, _ = MAT["si"]; E2, n2, a2, _ = MAT["cu"]; t1, t2 = .5, 1.0
_, k = bil("si", t1, "cu", t2)
M1, M2 = E1/(1-n1), E2/(1-n2); m, n = t1/t2, M1/M2; h = t1 + t2
exact = 6*(a1-a2)*1e-6*-100*(1+m)**2/(h*(3*(1+m)**2 + (1+m*n)*(m*m + 1/(m*n))))
assert abs(abs(k/exact) - 1) < .02, (k, exact)
o, _ = bil("si", .5, "si", 1.0); assert np.abs(o["sig"]).max() < 1e-3
# film on a thick base: G for a long edge crack must approach (1 - nu^2) s^2 t / 2E (Hutchinson and Suo)
c = [mesh_and_solve(57, layers=[("si", 4.0, 6), ("cu", .1, 3)], radii=(RD, RD, RD), crack=(1, m)) for m in (12, 13)]
re = c[0]["re"]; g = (c[0]["energy"] - c[1]["energy"])/(math.pi*(re[22]**2 - re[21]**2))*1e3
s = M2*1e3*(a1 - a2)*1e-6*-100; film = (1 - n2**2)*(s*1e6)**2*.1e-3/(2*E2*1e9)
assert abs(g/film - 1) < .05
print("crack G, FEM vs thin-film hand value (J/m2):", round(g, 2), round(film, 2), "open", c[0]["open"])
a, b = (summary(mesh_and_solve(25, nr=q)) for q in (34, 50))
print("crack G by grid:", [[round(x[0], 2) for x in bond_G(25, 3, nr=q)] for q in (34, 50)])
print("ok; bilayer FEM/exact", round(abs(k/exact), 4)); print("grid 34:", a); print("grid 50:", b)
