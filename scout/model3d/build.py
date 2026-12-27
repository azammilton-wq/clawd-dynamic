"""Writes the Synapse-Core v1-XO 3D model as Sculta scripts, sized from v1.AREA.

python3 build.py  -> exploded.sculta (layers thickened and separated for viewing)
                     assembled.sculta (estimated real thicknesses, mm)
"""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from v1 import AREA, DIE, TILES

S = math.sqrt(DIE); N = int(math.sqrt(TILES)); GAP = .03
a = {k: AREA[v]/TILES for k, v in dict(sram="Distributed SRAM", compute="Compute arrays",
     xoif="XO RAM interface and controllers", vector="Vector units (BF16)", noc="NoC").items()}
edge = {k: AREA[v] for k, v in dict(host="Host link (PCIe 5.0 x4)", control="Control, scout sequencer, MoE DMA",
        misc="Clock, power, test, margin").items()}
strip = sum(edge.values())/S                       # edge strip height
px, py = S/N, (S - strip)/N                        # tile pitch
nw = a["noc"]/py; iw = px - nw                     # NoC column, inner width
low = (a["compute"] + a["vector"] + a["xoif"])/iw  # lower row; SRAM fills the rest


def rects():
    """name -> list of (x0, y0, w, h) on the die, origin at its corner."""
    r = {k: [] for k in (*a, *edge)}
    for i in range(N):
        for j in range(N):
            x, y = i*px, strip + j*py
            for k in ("compute", "vector", "xoif"):
                w = a[k]/low; r[k].append((x, y, w, low)); x += w
            for b in range(4): r["sram"].append((i*px + b*iw/4, y + low, iw/4, py - low))
            r["noc"].append((i*px + iw, y, nw, py))
    x = 0
    for k in edge: r[k].append((x, 0, edge[k]/strip, strip)); x += edge[k]/strip
    return r


R = rects()
for k, v in {**{k: a[k]*TILES for k in a}, **edge}.items():
    assert abs(sum(w*h for _, _, w, h in R[k]) - v) < 1e-6, k
assert abs(sum(w*h for v in R.values() for _, _, w, h in v) - DIE) < 1e-6

COL = dict(sram=(.20, .45, .85), compute=(.95, .50, .12), xoif=(.62, .30, .80), vector=(.15, .68, .45),
           noc=(.93, .80, .20), host=(.85, .22, .30), control=(.20, .72, .78), misc=(.55, .58, .62))


def script(z, t, cutaway=False):
    """z: bottom of each layer; t: thickness."""
    o = ['units("mm")']
    def add(name, body, col, metal=.1, rough=.5):
        o.append(f'{name} = {body} | mat("{name}", color={col}, metallic={metal}, roughness={rough})')
    P = 1.5
    pts = [(round((i - 10.5)*P, 3), round((j - 10.5)*P, 3), z["sub"] - .2) for i in range(22) for j in range(22)]
    add("solder_balls", f"cyl(0.3, 0.4, segs=8, at={pts})", (.78, .79, .82), .9, .3)
    add("substrate", f"box(35, 35, {t['sub']}, z0={z['sub']})", (.08, .34, .22))
    add("logic_die_base", f"box({S:.4f}, {S:.4f}, {t['die']}, z0={z['die']})", (.22, .23, .27), .4)
    for k, v in R.items():
        by = {}
        for x, y, w, h in v: by.setdefault((round(w - GAP, 4), round(h - GAP, 4)), []).append(
            (round(x + w/2 - S/2, 4), round(y + h/2 - S/2, 4), round(z["die"] + t["die"] + t["blk"]/2, 4)))
        (w, h), at = next(iter(by.items())); assert len(by) == 1
        add("block_" + k, f"box({w}, {h}, {t['blk']}, at={at})", COL[k], .2)
    for n in (1, 2):
        c = [(round((i + .5)*S/N - S/2, 4), round((j + .5)*S/N - S/2, 4), round(z[f"xo{n}"] + t["xo"] + t["blk"]/2, 4))
             for i in range(N) for j in range(N)]
        add(f"xo_ram_{n}", f"box({S:.4f}, {S:.4f}, {t['xo']}, z0={z[f'xo{n}']})", (.30, .16, .42), .3)
        add(f"xo_ram_{n}_banks", f"box({S/N - .12:.4f}, {S/N - .12:.4f}, {t['blk']}, at={c})", (.66, .45, .86), .3)
    # lid: plate with a rim reaching down to the substrate
    H = z["lid"] + t["lid"] - z["rim"]
    add("heat_spreader", f"box(31, 31, {H:.4f}, z0={z['rim']}) | cut(box(25, 25, {H - t['lid'] + 1:.4f}, z0={z['rim'] - 1}))"
        + (f" | cut(box(20, 20, 20, at=(10, -10, {z['lid']})))" if cutaway else ""), (.72, .74, .78), .9, .3)
    return "\n".join(o) + "\n"


# exploded: layers thickened about 5 to 10 times and pulled apart
ex = script(dict(sub=0, die=5, xo1=16, xo2=27, rim=38.5, lid=40), dict(sub=1.2, die=.6, blk=.25, xo=.5, lid=1.5), True)
# assembled: 1.2 mm substrate, 0.1 mm bump gap, 0.10 mm logic, 0.05 mm per XO layer, 0.05 mm thermal paste
d, b = .09, .01
z = dict(sub=0, die=1.3); z["xo1"] = z["die"] + d + b; z["xo2"] = z["xo1"] + .05; z["lid"] = z["xo2"] + .05 + .05; z["rim"] = 1.2
asm = script(z, dict(sub=1.2, die=d, blk=b, xo=.04, lid=1.5))
open(f"{HERE}/exploded.sculta", "w").write(ex); open(f"{HERE}/assembled.sculta", "w").write(asm)
print(f"die {S:.2f} x {S:.2f} mm, tile {px:.3f} x {py:.3f} mm, package 35 x 35 x {z['lid'] + 1.5 + .4:.2f} mm with balls")

# viewer.html: same rectangles, exaggerated heights
import json
info = {"sram": ("On-chip SRAM", "Distributed SRAM", "242 MB in total, 4 banks per tile"),
        "compute": ("Compute arrays", "Compute arrays", "262,144 units, 629 TOPS at INT4"),
        "xoif": ("XO RAM connection", "XO RAM interface and controllers", "each tile has its own port to the memory above"),
        "vector": ("Vector units", "Vector units (BF16)", "softmax, norms and position maths"),
        "noc": ("On-chip network", "NoC", "8x8 mesh joining the tiles"),
        "host": ("Host link", "Host link (PCIe 5.0 x4)", "PCIe 5.0 x4 to the server"),
        "control": ("Control and scout", "Control, scout sequencer, MoE DMA", "runs word prediction and memory fetches"),
        "misc": ("Clock, power, test, spare", "Clock, power, test, margin", "")}
box = lambda s: [[0, 0, s, s]]
parts = [dict(n="Package base", d="35 x 35 mm organic board, no interposer", c=(.08, .40, .26), l="sub", b=box(35), z=0, t=1.2),
         dict(n="Logic chip", d=f"{S:.2f} x {S:.2f} mm, {DIE:.1f} mm² at 5nm", c=(.22, .23, .27), l="die", b=box(S), z=0, t=.6),
         dict(n="Heat spreader", d="31 x 31 mm metal lid under the air cooler", c=(.74, .76, .80), l="lid", b=box(31), z=0, t=1.5)]
for k, (n, key, d) in info.items():
    parts.append(dict(n=n, d=f"{AREA[key]} mm², {AREA[key]/DIE:.1%} of the chip" + (f"; {d}" if d else ""), c=COL[k], l="die", z=.6, t=.25,
                 b=[[round(x + w/2 - S/2, 4), round(y + h/2 - S/2, 4), round(w - GAP, 4), round(h - GAP, 4)] for x, y, w, h in R[k]]))
for n in (1, 2):
    d = "3.75 GB estimated; 5 TB/s target for both layers together"
    parts += [dict(n=f"XO RAM layer {n}", d=d, c=(.36, .18, .52), l=f"xo{n}", b=box(S), z=0, t=.5),
              dict(n=f"XO RAM layer {n}", d=d, c=(.66, .45, .86), l=f"xo{n}", z=.5, t=.2,
                   b=[[round((i + .5)*S/N - S/2, 4), round((j + .5)*S/N - S/2, 4), 1.41, 1.41] for i in range(N) for j in range(N)])]
html = open(f"{HERE}/viewer.template.html").read()
assert "/*DATA*/null" in html
open(f"{HERE}/viewer.html", "w").write(html.replace("/*DATA*/null", "[\n" + ",\n".join(json.dumps(p, ensure_ascii=False) for p in parts) + "\n]"))
