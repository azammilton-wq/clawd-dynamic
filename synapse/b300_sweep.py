"""V4.1 Flash on 8x B300 with normal text (4.72 tokens kept per step, S), 8K prompt, 1K answer, server kept full."""
from serve import *
if __name__ == '__main__':
    for u in (8, 64, 256, 512, 1024, 2048):
        best = None
        for tp in (1, 2, 4, 8):
            if u < 8//tp: continue
            s = serve(V41, B300, 8, tp, u, 8192, 1024, DS(4.72), steps=700, budget=2048)
            if s and (best is None or s['out'] > best[0]['out']): best = (s, tp)
        s, tp = best; n = serve(V41, B300, 8, tp, u, 8192, 1024, NONE, steps=1200, budget=2048)
        print(f"{u:5d} users tp{tp} out {s['out']:7.0f} total {s['total']:8.0f} tok/s | per user {1/s['tpot']:5.0f} (slowest 10%: {1/s['p90']:.0f}) | first token {s['ttft']:.2f} s | {s['watts']:.0f} W/GPU {s['system']/1e3:.1f} kW {s['j_tok']:.2f} J/token | no drafting: out {n['out']:.0f}, per user {1/n['tpot']:.0f}")
