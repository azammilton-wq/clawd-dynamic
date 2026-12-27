# AI-1K v2: 25 kW steady, 28.5 kW burst

> The 3 TB of LPDDR5X is replaced by host memory and disks. See `capacity/MX_STEP6.md`.

> The heat table here counted the paste twice. Use `power/MX_STEP5.md` for heat, power and results.

> Correction: the comparisons between AI-1K and Rubin on this page use an older model with errors in both directions. Use `LINK.md` instead.

Target: Kimi K3 at 400 tok/s per user, 8K chats, with speculative decoding. Paper estimates from `ai1k.py`,
`ai1k_check.py`, `ai1k_stress.py` and `mx_target.py`. Nothing here is measured on SYNAPSE hardware.

## Chosen design

| Item | Value |
|---|---|
| Modules | 24, each with 4 compute dies |
| Die | 400 mm2 (20 x 20 mm), 5nm class, 1.5 GHz |
| Memory on each die | 2 DRAM layers, 20 GB, 10 TB/s |
| Fast memory per box | 1.92 TB, 960 TB/s |
| Capacity memory per box | 3 TB LPDDR5X |
| Compute per module | 11.9 POPS, 4-bit weights with 8-bit activations |
| Module power | 860 W steady, 998 W burst |
| Estimated parts cost | $299k |

The search covered 150 to 600 mm2 dies, 16 to 64 modules, 1 to 4 DRAM layers and 0.8 to 1.5 GHz. Larger dies give the
DRAM more floor area, so two layers now hold what needed four.

Die floorplan, mm2: compute 297, SRAM 20 (64 MB), clock and test 20, stacked-memory interface 16, network 16,
vector 14, module links 7, control 6, die links 4. The 64 MB SRAM size is a judgement and has not been simulated.

## Results on Kimi K3

| Case | 25 kW | 28.5 kW burst | tok/s per $1k at 25 kW | Rubin |
|---|---|---|---|---|
| Code, 400 tok/s per user | 73,839 tok/s, 177 users | 74,861 | 247 | 216 |
| Code, 800 | 54,174 tok/s, 66 users | 64,363 | 181 | 18 |
| Code, 200 | 78,843 tok/s, 378 users | 79,520 | 264 | 265 |
| Creative text, 400 | 31,983 tok/s, 78 users | 36,782 | 107 | 63 |
| Code, 400, 100K chats | 26,980 tok/s, 66 users | 34,080 | 90 | 81 |

Burst helps when power is the limit: 15% to 26% more on the harder cases and 1% on normal code.

**The lead at 400 is not secure.** With uncertain inputs varied together over 200 trials, AI-1K beat Rubin in 42%.
Its median was 180 against 192. Rubin's cost is an estimate, and these are parts costs, not selling prices.

## Heat

40 C water through a cold plate, using a measured 0.43 K cm2/W from chip to water.

| Hottest DRAM | 30 C water | 40 C | 45 C | 40 C, plate 30% worse |
|---|---|---|---|---|
| 25 kW, 0.54 W/mm2 | 66 | 76 | 81 | 83 |
| 28.5 kW, 0.62 W/mm2 | 72 | 82 | 87 | 90 |

The safe limit is 85 C and the hard limit 95 C. Rule: water at 40 C or below, and burst stops at 85 C.
The formula gives 11.9 C from lid to hottest DRAM for Synapse-Core v1, the same as the 3D model.
d-Matrix claims about 0.5 W/mm2 for a one-layer stack with logic on top, so 0.62 W/mm2 is ambitious.

## Bonds

Growing the die from 12.24 to 20 mm on a glass-core base did not raise the energy pulling the bond apart: 0.21 J/m2
before and 0.15 after with indium, 0.12 with paste (limit 1.5). Silicon tension stayed at or below 23 MPa (limit 150).
Checked for the lower bond, cracks to 0.2 mm, running hot and at 25 C. Not checked: the upper bond, longer cracks,
cold storage, die corners, or four dies sharing one base.

## What the memory phase must deliver

120 trials per row. Each row keeps the changes above it.

| Memory result | Median tok/s per $1k | Box parts cost | Ahead of Rubin |
|---|---|---|---|
| Today's assumptions: 85% to 96% bond yield, $20 to $60/GB | 184 | $327k | 49% |
| 97% to 99% bond yield | 213 | $268k | 68% |
| DRAM at $15 to $30/GB | 247 | $231k | 82% |
| DRAM reads at 2 to 4 pJ/bit | 273 | $231k | 94% |

Bond yield is per layer for each 150 mm2 of die. At 90%, only 57% of finished 400 mm2 stacks would be good.

## Open risks

- Vector units and clock speed scale from v1 by assumption; no layout exists.
- 5 microseconds of delay per model layer is still an assumption.
- The simulator overestimated total output by up to 1.5x on a real B300 server, which affects both machines.
- Power supply, pumps and board losses are allowances: 6% loss, 1.5 kW fixed and 60 W per module.

## Sources

- [NVIDIA 5nm inference test chip](https://research.nvidia.com/publication/2022-06_17-956-topsw-deep-learning-inference-accelerator-vector-scaled-4-bit) for compute area
- [d-Matrix Raptor, Hot Chips 2026](https://www.servethehome.com/d-matrix-raptor-3d-dram-accelerator-for-generative-inference-at-hot-chips-2026/), [DeepStack heat limits](https://arxiv.org/html/2604.04750v2)
- [Measured cold plate, April 2026](https://www.electronics-cooling.com/2026/04/high-performance-copper-tungsten-cold-plates-for-direct-to-chip-single-phase-liquid-cooling/)
