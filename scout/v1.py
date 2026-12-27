"""Synapse-Core v1-XO: one source for the floorplan, budgets, trace, cost and YAML.

Run: python3 v1.py   (prints the report, checks every rule, writes v1.yaml)
First-order estimates, not a cycle or layout simulation.
"""
import math
from dataclasses import replace
from model import Chip, H100, GB, MB, W, KV, PARAMS, DRAFT_PARAMS, best, run

# ---- geometry -----------------------------------------------------------------
TILES, ROWS, COLS, CLK = 64, 64, 64, 1.2e9
MACS = TILES*ROWS*COLS                          # 262,144
MAC_UM2 = 150        # Keller et al., 5nm: 1024 INT4 MACs + buffers in 0.153 mm2
SRAM_MB_MM2 = 3.2    # ASSUMED 80% of ~4 MB/mm2 published N5 estimate
AREA = {             # mm2; everything except compute and SRAM is ASSUMED
    "Distributed SRAM": 75.5,
    "Compute arrays": round(MACS*MAC_UM2/1e6, 1),
    "XO RAM interface and controllers": 8.0,
    "Vector units (BF16)": 7.0,
    "NoC": 6.0,
    "Host link (PCIe 5.0 x4)": 4.0,
    "Control, scout sequencer, MoE DMA": 4.0,
    "Clock, power, test, margin": 6.0,
}
DIE = sum(AREA.values())
SRAM = AREA["Distributed SRAM"]*SRAM_MB_MM2*MB
XO_LAYERS, XO_GB_LAYER = 2, 3.75                # 80 GB / 4 layers / 800 mm2 design study
XO_BW, XO_PJ = 5000*GB, 1.0                     # ASSUMED; studies give 0.66-0.88 pJ/bit
MAC_PJ = {"arrays": .08, "SRAM": .04, "NoC and vector": .03}   # ASSUMED split
STATIC = 18                                     # ASSUMED: leakage, clock, DRAM refresh
CHIP = Chip("v1-XO", XO_BW, MACS*CLK, DIE, 75, SRAM, XO_PJ, sum(MAC_PJ.values()), STATIC)


def hit_rate(B, L, k):
    """Share of weight and KV bytes used by compute that did not need a new XO read."""
    used = B*(k+1)*(W + L*KV)
    free = max(0, SRAM - (DRAFT_PARAMS*.5 if k else 0) - 40*MB)
    return 1 - (W + max(0, B*L*KV - free))/used


def power(r, B, L):
    """Watts by block at operating point r."""
    k = r["k"]; from_t = B*((1-.75**(k+1))/.25)/r["tps"]      # seconds per sweep
    macs = B*((k+1)*PARAMS + k*DRAFT_PARAMS)
    p = {n: macs*e*1e-12/from_t for n, e in MAC_PJ.items()}
    p["XO RAM reads"] = r["gb_tok"]*GB*r["tps"]*8*XO_PJ*1e-12
    p["Static, clock, refresh"] = STATIC
    return p, from_t


def temps(w):
    """Hot-spot C with 35C air: (sink K/W, TIM+bond mm2K/W), good / mid / poor."""
    return [35 + w*s + 2*w/DIE*t for s, t in ((.25, 11), (.35, 16), (.45, 25))]


def cost():
    """Unit production cost, low / mid / high. No design cost. Mostly ASSUMED."""
    gross = math.pi*150**2/DIE - math.pi*300/math.sqrt(2*DIE)
    out = []
    for wafer, d0, usd_gb, prem, bond, by, pkg, org, glass, socket in (
            (17000, .10, 8, 1.3, 5, .95, 60, 8, 1.3, 5), (19000, .10, 15, 2, 10, .90, 100, 15, 2.5, 12),
            (21000, .15, 21, 3, 25, .80, 180, 30, 5, 25)):
        die = wafer/(gross*math.exp(-DIE/100*d0))
        xo = XO_LAYERS*XO_GB_LAYER*usd_gb*prem
        # glass-core base: organic price x (premium - 1); published premiums run 1.3x to 5x. Plus a socket.
        extra = org*(glass - 1) + socket
        out.append((die, xo, (die + xo + XO_LAYERS*bond)/by**XO_LAYERS + pkg + extra))
    return out


YAML = lambda r: f"""synapse_core:
  name: synapse-core-v1-xo
  status: first-order estimate
  die_area_mm2: {DIE:.1f}
  area_breakdown_mm2:
""" + "".join(f"    {n.lower().replace(',', '').replace('(', '').replace(')', '').replace('.', '_').replace(' ', '_')}: {a}\n"
              for n, a in AREA.items()) + f"""  process_node_nm: 5
  clock_ghz: {CLK/1e9}
  tile_count: {TILES}
  macs_per_tile: {ROWS*COLS}
  mac_units_count: {MACS}
  peak_tops_int4: {round(2*MACS*CLK/1e12)}
  sram_total_mb: {SRAM/MB:.0f}
  sram_bandwidth_gbytes_per_s: {round(TILES*256*CLK/GB)}
  dram_type: XO-RAM-3D-stacked
  dram_layers: {XO_LAYERS}
  dram_capacity_gb: {XO_LAYERS*XO_GB_LAYER}
  dram_bandwidth_gbps: {XO_BW/GB:.0f}  # gigabytes per second
  dram_energy_pj_per_bit: {XO_PJ}
  supported_precisions: [INT4, FP4_E2M1, TERNARY_1_58]
  vector_precisions: [BF16, FP16]
  zero_skip_efficiency: 0.25  # assumed; not credited in the speed figures
  tdp_watts: 75
  burst_limit_watts: 100
  typical_watts_8_users: {r['watts']:.0f}
  noc_topology: 8x8_mesh
  hbm: false
  interposer: false
"""


def main():
    print(f"AREA {DIE:.1f} mm2")
    for n, a in AREA.items(): print(f"  {n:36s}{a:6.1f} {a/DIE:6.1%}")
    print(f"peak {MACS*CLK/1e12:.0f} TMAC/s, SRAM {SRAM/MB:.0f} MB, SRAM bw {TILES*256*CLK/GB/1000:.1f} TB/s")
    print("\nSPEED (8B INT4)   k  tok/s  W  tok/J  hit | H100 tok/s W tok/J | target metric ratio")
    for B, L in ((1, 8192), (8, 8192), (32, 3000)):
        r, h = best(CHIP, B, L), best(H100, B, L)
        m = r["tps"]/r["watts"]/DIE/(h["tps"]/h["watts"]/814)
        print(f"  B={B:2d} L={L}  {r['k']:2d} {r['tps']:7.0f} {r['watts']:4.0f} {r['tok_j']:5.0f} {hit_rate(B, L, r['k']):5.1%}"
              f" | {h['tps']:6.0f} {h['watts']:4.0f} {h['tok_j']:4.0f} | {m:.0f}x  XO used {(W+B*L*KV+DRAFT_PARAMS*.5)/GB:.1f} GB")
    print("  no speculation, B=1 hit:", f"{hit_rate(1, 8192, 0):.1%}", "tok/s", round(run(CHIP, 1, 8192, 0)["tps"]))
    r = best(CHIP, 8, 8192); p, t = power(r, 8, 8192)
    print(f"\nPOWER, 8 users: total {sum(p.values()):.1f} W, sweep {t*1e3:.2f} ms")
    for n, x in p.items(): print(f"  {n:26s}{x:5.1f}")
    print("\nPOWER MODES  users: k, tok/s, W, tok/J (k <= 7, the range tested in overlap.py)")
    for w in (40, 65, 75):
        q = [best(replace(CHIP, tdp=w), b, 8192, ks=range(8)) for b in (1, 8)]
        print(f"  {w} W ", *(f"{b}: k={x['k']} {x['tps']:.0f} {x['watts']:.0f}W {x['tok_j']:.0f}" for b, x in zip((1, 8), q)))
    byt = r["gb_tok"]*r["tps"]*t
    print(f"TRACE per layer: weights {W/32/MB:.0f} MB, KV {8*8192*1024/MB:.0f} MB; memory {byt*GB/(XO_BW*.8)*1e3:.2f} ms"
          f" of {t*1e3:.2f} ms sweep; tokens per sweep {r['tps']*t:.1f}")
    print("\nHOT SPOT C (good, mid, poor):", {w: [round(x) for x in temps(w)] for w in (round(r['watts']), 75, 100)})
    c = cost(); print("\nCOST low/mid/high:", [(round(a), round(b), round(x)) for a, b, x in c], "limit", .4*3320)
    print("units to absorb design cost and stay under limit:",
          {f"${n}M": [f"{n*1e6/(.4*3320-x[2]):,.0f}" for x in c] for n in (150, 400)})
    h = best(H100, 8, 8192)
    checks = {
        "die <= 150 mm2": DIE <= 150,
        "SRAM >= 50% and >= 75 mm2": AREA["Distributed SRAM"] >= max(75, DIE/2),
        "clock 1.0-1.5 GHz": 1e9 <= CLK <= 1.5e9,
        "power <= 75 W at 1, 8, 32 users": all(best(CHIP, b, l)["watts"] <= 75 for b, l in ((1, 8192), (8, 8192), (32, 3000))),
        "power blocks add up": abs(sum(p.values()) - r["watts"]) < .1,
        "8 users x 8K fit in XO": (W + 8*8192*KV + DRAFT_PARAMS*.5)/GB <= XO_LAYERS*XO_GB_LAYER,
        "SRAM hit >= 80% at 1 and 8 users": all(hit_rate(b, 8192, best(CHIP, b, 8192)["k"]) >= .8 for b in (1, 8)),
        "metric >= 1.75x H100": r["tps"]/r["watts"]/DIE >= 1.75*h["tps"]/h["watts"]/814,
        "DRAM <= 85C at 75 W, mid cooling": temps(75)[1] <= 85,
        "unit cost <= 40% of $3,320, high case": c[2][2] <= .4*3320,
    }
    print(); [print("PASS" if v else "FAIL", n) for n, v in checks.items()]
    open("v1.yaml", "w").write(YAML(r))
    assert all(checks.values())


if __name__ == "__main__":
    main()
