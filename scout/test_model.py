from model import *
# hand-checkable limits
assert abs(accepted(7) - 3.5995) < 1e-3 and accepted(0) == 1
r = run(replace(SCOUT_G, bw_eff=1), 1, 0, 0)
assert abs(r["tps"] - 128) < 1e-6                       # 512 GB/s / 4 GB
for c in (SCOUT_G, SCOUT_L, H100):
    for B in (1, 8, 32):
        for L in (0, 8192, 32768):
            for k in (0, 3, 7):
                r = run(c, B, L, k)
                assert r["watts"] <= c.tdp + 1e-6
                assert r["tps"] <= c.macs*c.mac_eff/PARAMS + 1e-6
# batching alone cannot go below the KV floor
assert run(SCOUT_G, 10**6, 8192, 0)["gb_tok"] >= 8192*KV/GB*0.999
print("ok")
