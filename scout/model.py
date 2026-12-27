"""First-order limits model for LLM decoding (not cycle-accurate).

One "sweep" = one pass of the target weights. For batch B, draft length k,
context L, a sweep moves   W + B*L*kv*f   bytes and yields   B*A(k)   tokens.
f is the share of the KV cache fetched (1 = exact; <1 is lossy and HYPOTHETICAL).
Every constant tagged ASSUMED is an estimate and needs checking.
"""
from dataclasses import dataclass, replace

GB, MB = 1e9, 1e6
# Llama-3.1-8B shape: 32 layers, 8 KV heads x 128 dims, K and V, INT4
PARAMS = 8.0e9
W = PARAMS * 0.5
KV = 32 * 8 * 128 * 2 * 0.5            # 32,768 bytes per context token
# EAGLE-style drafter: one 8B-size layer (218M) + 32k-vocab head (131M), INT4
DRAFT_PARAMS = 349e6
P_ACCEPT = 0.75                        # ASSUMED; k=7 gives 3.6 tokens per sweep


@dataclass(frozen=True)
class Chip:
    name: str
    bw: float                          # bytes/s
    macs: float                        # peak MAC/s
    area: float                        # mm2
    tdp: float                         # W
    sram: float                        # bytes
    dram_pj_bit: float                 # ASSUMED
    mac_pj: float                      # ASSUMED, includes local SRAM access
    static_w: float                    # ASSUMED leakage, clock, control
    bw_eff: float = 0.8                # ASSUMED
    mac_eff: float = 0.6               # ASSUMED


# 131,072 INT4 MACs x 1.2 GHz; SRAM 75 mm2 x 3.2 MB/mm2 (below raw 5nm density)
SCOUT_G = Chip("Scout GDDR7", 512*GB, 157e12, 150, 75, 240*MB, 6.0, 0.15, 12)
SCOUT_L = replace(SCOUT_G, name="Scout LPDDR5X", bw=136*GB, dram_pj_bit=4.0)
# H100 SXM: public bandwidth/area/TDP; FP8 dense ~1e15 MAC/s
H100 = Chip("H100", 3350*GB, 1000e12, 814, 700, 50*MB, 4.0, 0.35, 150)


def accepted(k, p=P_ACCEPT):
    return (1 - p**(k+1)) / (1 - p)


def run(c, B, L, k, f=1.0, p=P_ACCEPT):
    free = max(0.0, c.sram - (DRAFT_PARAMS*0.5 if k else 0) - 40*MB)  # 40MB buffers
    kv = max(0.0, B*L*KV*f - free)
    bytes_ = W + kv
    macs = B*((k+1)*PARAMS + k*DRAFT_PARAMS)
    t = max(bytes_/(c.bw*c.bw_eff), macs/(c.macs*c.mac_eff))
    dyn = bytes_*8*c.dram_pj_bit*1e-12 + macs*c.mac_pj*1e-12
    t = max(t, dyn/(c.tdp - c.static_w))            # slow down to stay within TDP
    tok = B*accepted(k, p)
    joule = dyn + c.static_w*t
    return dict(tps=tok/t, user=tok/t/B, watts=joule/t, tok_j=tok/joule,
                gb_tok=bytes_/tok/GB, k=k)


def best(c, B, L, f=1.0, p=P_ACCEPT, ks=range(0, 17)):
    return max((run(c, B, L, k, f, p) for k in ks), key=lambda r: r["tps"])


if __name__ == "__main__":
    print(f"weights {W/GB:.1f} GB; KV {KV/1e3:.1f} KB/token; "
          f"KV traffic passes weights at B x L = {W/KV:,.0f} tokens\n")
    print("A) DRAM GB per output token, 8K context (Scout GDDR7)")
    print("   B   plain  +spec k=7  +spec, 25% of KV (hypothetical)")
    for B in (1, 4, 8, 16, 32, 1000):
        a, b, d = (run(SCOUT_G, B, 8192, k, f)["gb_tok"] for k, f in ((0,1),(7,1),(7,.25)))
        print(f"{B:5d} {a:7.3f} {b:9.3f} {d:9.3f}")
    for L in (2048, 8192, 32768):
        print(f"\nB) context {L}; best k; all three use speculation")
        print("chip             B  f     k   tok/s  tok/s/user  watts  tok/J  tok/s/W/mm2")
        for B in (1, 8, 32):
            for c, f in ((H100,1),(SCOUT_L,1),(SCOUT_G,1),(SCOUT_G,.25)):
                r = best(c, B, L, f)
                print(f"{c.name:14s} {B:3d} {f:4.2f} {r['k']:3d} {r['tps']:8.0f} {r['user']:9.0f}"
                      f" {r['watts']:8.0f} {r['tok_j']:7.2f} {r['tps']/r['watts']/c.area:9.4f}")
    print("\nC) Sensitivity: Scout GDDR7 / H100 tokens per joule, B=8, L=8192, f=1")
    for p in (.6, .75, .85):
        for dp in (4, 6, 8):
            for mp in (.1, .15, .3):
                s = replace(SCOUT_G, dram_pj_bit=dp, mac_pj=mp)
                x = best(s, 8, 8192, p=p)["tok_j"]/best(H100, 8, 8192, p=p)["tok_j"]
                print(f"p={p} dram={dp} mac={mp}: {x:.2f}x", end="   ")
            print()
