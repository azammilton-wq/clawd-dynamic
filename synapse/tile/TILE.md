# Compute tile v1

> Power delivery losses are now included. `../power/MX_STEP5.md` replaces the results and Rubin tables here.

Status: the arithmetic row is designed and measured at gate level. The rest of the tile is an energy and area budget.
Tags: M = measured in this repo, S = published source, A = assumed.

## Result

Our own tile uses 45% of the energy we had borrowed from a GPU for each multiplication. Because the row is small, each die
can hold twice the compute in the same silicon. The box then serves 49 to 64% more tokens at or below 25 kW.

| Workload | Before: tok/s | J per token | With the tile: tok/s | J per token | Tok/s per $1,000 of parts |
|---|---|---|---|---|---|
| Benchmark code, 400 tok/s per user | 126,963 | 0.20 | 194,282 | 0.11 | 783 |
| Benchmark code, 800 | 111,242 | 0.22 | 182,665 | 0.12 | 737 |
| Agent code, 400 | 107,314 | 0.22 | 159,457 | 0.14 | 643 |
| Creative text, 400 | 98,821 | 0.25 | 147,885 | 0.15 | 596 |
| Agent code, 100K chats | 47,799 | 0.52 | 75,361 | 0.33 | 304 |

These come from the box model with the measured row inside it. No chip exists.

## The tile

| Item | Value |
|---|---|
| Tiles | 160 per die, 640 per module, 15,360 per box |
| Rows | 288 rows of 64 multipliers |
| Numbers | 4-bit K3 weights (MXFP4) with 8-bit signals; two rows join for 8-bit weights |
| Clock and voltage | 1.0 GHz, 0.7 V |
| Compute per module | 23.6 POPS, twice the earlier plan |
| Process | 7nm class. The earlier plan assumed 5nm |
| Working memory | 400 KB per tile (64 MB per die), size still a judgement |

How a row works:

1. Weights sit still in the row while up to 32 tokens pass through. The next weights load behind them, so the row never waits.
2. Each weight is split into two shifts of the signal, for example 6 = 4 + 2. Shifts and one shared adder replace the multipliers.
3. The row keeps a running total for each of 32 tokens. Only the total being updated gets a clock edge.

## Measured at gate level

I turned the row into gates with an open 7nm library (ASAP7), ran real weights and signals from three layers of
Qwen2.5-0.5B through it, and counted every switch, including the false ones. All 51 runs gave exact answers, nine of them on
slow silicon at 0.63 V and 100 C.

| Row | Energy per 4 x 8-bit multiply-add, 32 tokens per load | Cell area per multiplier |
|---|---|---|
| Ordinary multipliers | 184 fJ | 49 um2 |
| **Two shifts, groups of 8** | **87 fJ** | **32 um2** |
| Two shifts, groups of 4 | 96 fJ | 34 um2 |
| Two shifts, 128 multipliers per row | 83 fJ | 29 um2 |

The table uses one layer's data; the budget below averages all three layers. The 128-wide row saves 5% but halves the number of rows that can work separately. I kept 64.

The slowest path takes 945 ps on slow silicon and 1,000 ps is available. That 5% has to cover register setup and clock skew.
Ordinary multipliers need 1,241 ps with the same number of stages, so they would miss 1.0 GHz.

The split cannot store 8-bit weights below -119, so those are rounded up to -119. That moved loss on the small
model by 0.2%. The whole format, 8-bit weights and signals together, moved it by 0.4% against full precision.

## Whole-tile budget

fJ per multiply-add:

| Part | 4 x 8-bit | 8 x 8-bit | Basis |
|---|---|---|---|
| Row | 80 | 162 | M |
| Loading weights | 23 | 48 | M plus wires, A |
| Signals: read and spread | 4 | 8 | A |
| Totals to memory and back | 7 | 7 | A |
| Between tiles and dies | 32 | 32 | A |
| Control, vector work, clock wiring | 22 | 38 | A, 15% |
| **Total** | **168** | **295** | |
| Used before | 375 | 750 | GPU fit |

The box model charges 4-bit work at half the 8-bit figure or its own, whichever is higher, so it uses 168 and 336.

Check against a real chip: 295 fJ is 6.8 TOPS/W. NVIDIA's 5nm research chip reached 13 to 20 on 8-bit work at 0.67 V (S), so
the budget is well short of what has been built.

## Area and idle power

The compute takes 146 mm2 of the 400 mm2 die, and all circuits together take 271 mm2. The DRAM on top sets the die size, so
129 mm2 stays empty and burns nothing.

Idle power is now 0.15 W per mm2 of circuits, which gives 175 W per module against 204 before. Google's 7nm inference chip
idles at 55 W on a die listed as under 400 mm2 (S), about 0.14. The open library's own leakage figure is far lower, and I did not use it.

A 7nm wafer is reported at about $10,000 against $16,000 or more for 5nm (S). Parts cost for the box falls from about $258,000 to $248,000.

## Attacks

| Change | Code 400: tok/s, J | Agent code, 100K: tok/s, J |
|---|---|---|
| Plan | 194,282, 0.11 | 75,361, 0.33 |
| 144 rows | 132,546, 0.13 | 53,926, 0.35 |
| 360 rows | 205,867, 0.11 | 73,034, 0.34 |
| Wires inside the row load the gates twice as much | 194,282, 0.13 | 65,353, 0.38 |
| Movement and working memory cost double | 188,544, 0.13 | 61,840, 0.40 |
| Idle power 0.25 W/mm2 | 194,282, 0.13 | 62,970, 0.40 |
| Those three together | 136,887, 0.18 | 45,522, 0.55 |
| Useful share of the rows 35% lower | 160,878, 0.12 | 62,157, 0.36 |
| Clock 0.8 GHz | 179,318, 0.12 | 68,734, 0.34 |

With all three energy attacks at once, the box is still slightly ahead of the old plan on benchmark code and 5% behind it on 100K chats.

## Against Rubin

60 random trials. Tile inputs vary mostly toward worse, and Rubin's delays range from today's down to 40% of them.
Rubin gets the same software savings and has no power limit. Tokens/s per $1,000 of parts:

| Workload | AI-1K median | Rubin median | AI-1K ahead | Before the tile |
|---|---|---|---|---|
| Benchmark code, 400 | 540 | 362 | 93% | 58% |
| Benchmark code, 800 | 457 | 147 | 98% | 92% |
| Agent code, 400 | 424 | 210 | 97% | 82% |
| Creative text, 400 | 383 | 138 | 98% | 92% |
| Agent code, 100K | 171 | 135 | 72% | 45% |

The earlier trials used different random draws, so compare the last column loosely. Rubin's cost is still my estimate, and these are parts costs without design cost. The percentages only cover the ranges I chose.

## Not proven

- ASAP7 is a teaching library that predicts a 7nm process. A foundry library may give different energy and speed.
- There is no layout. Wire load inside the row is a fixed guess per gate, which is why doubling it is an attack.
- Everything in the budget outside the row is an estimate. The largest is 32 fJ for moving totals between tiles and dies.
- The share of time the rows do useful work (about 26% on layer weights, 50% on history) is carried over from GPU fits. It needs a clock-level tile simulation.
- The SRAM size is not simulated.
- The test data come from a small model, not K3.
- The compute is concentrated in 146 mm2, so local heating under the DRAM must be checked in M-X step 5.

## Files

`row.v` is the circuit, `gates.py` the synthesis and power counter, `measure.py` writes `gates.json`, `tile.py` holds the budget
and box results, `tile_trials.py` the random trials, and `test_tile.py` the tests.

## Sources

- [ASAP7 library](https://github.com/The-OpenROAD-Project/asap7)
- [Google TPU v4i paper, idle power and die size](https://www.gwern.net/doc/ai/scaling/hardware/2021-jouppi.pdf)
- [Reported TSMC wafer prices](https://tech-insider.org/tsmc-2nm-wafer-price-2026/)
- NVIDIA 5nm research chip: see the sources in `../ENERGY.md`
