# M-X step 4: memory controller and data placement

> Correction: the Rubin comparisons here used a wrong power limit and exchange formula. Use `../LINK.md`. The layout and balance results still hold.

Question: do the AI-1K v2 results survive real expert traffic, where some experts are far busier than others?
Paper design from `traffic.py`, `banks.py`, `place.py` and `place_attack.py`. Marks: S sourced, A assumed, C simulated.

## Corrections to earlier results

1. **AI-1K was undercounted.** Its matrix units run 4-bit weights with 8-bit activations at 11.9 POPS per module, but the
   system model charged expert work at the 8x8-bit rate, half of that. Fixed here.
2. **Rubin was undercounted above 400 tok/s.** The earlier search never split Rubin's 72 GPUs into groups larger than 8. With
   groups up to 72, Rubin at 800 tok/s per user gives about 108 tok/s per $1,000, not 18. The old claim of a tenfold
   lead at 800 was wrong; it is about threefold.
3. **Expert traffic was too even.** The old popularity spread was 0.5. Measurements point to about 1.55.

Tables in `SERVING.md`, `AI1K_V2.md` and `MX_STEP2.md` that compare the machines use the old model. This page replaces them.

## Is the traffic model realistic?

One setting, a popularity spread of 1.55, was compared with a DeepSeek V4-Flash server (S):

| Measurement | Real | Model |
|---|---|---|
| Busiest expert against the average | 19.2x | 18.6x |
| Share of work taken by the top 8 of 256 | 31.3% | 30.8% |
| Busiest of 16 chips against the average | 2.15x | 2.21x |
| The same after 32 extra copies | 1.22x | 1.16x |

No such data was found for Kimi K3. K3 was trained to use experts evenly, so 1.55 is probably on the hard side.

## Design

| Item | Choice |
|---|---|
| Expert layout | each expert is cut into four equal parts, one per die of a module |
| Inside a die | packed end to end across all working banks, in whole 2 KB rows |
| Extra copies | 36 per layer for the busiest experts, on other modules |
| Choosing a copy | the module that would finish soonest |
| Updating copies | all 58 GB can be reloaded in about 4 ms over the module links (C) |
| Scheduling | read lists are known before each layer, so each tile runs a fixed order, with refresh fitted between rows |
| User state | read and written back while its row is open |
| Die-to-die links | at least 1 TB/s per die; the busiest phase needs about 0.32 |

## Why cut each expert across four dies

| Layout, spread 1.55, 400 tok/s per user, code | No copies | 36 copies |
|---|---|---|
| Whole expert on one die | 255 | 310 |
| Cut across four dies | 351 | **368** |

Tok/s per $1,000 of parts. Cutting wastes some of each row, so memory reaches 82% of its peak instead of 90%. The better
balance is worth more than that loss.

## Results on Kimi K3, 25 kW limit

| Case | AI-1K total | Users | Power | AI-1K per $1,000 | Rubin per $1,000 |
|---|---|---|---|---|---|
| Code, 400 tok/s per user | 92,778 | 219 | 23.0 kW | 368 | 236 |
| Code, 800 | 81,517 | 101 | 22.6 kW | 324 | 108 |
| Creative text, 400 | 45,796 | 109 | 22.7 kW | 182 | 79 to 85 |
| Code, 400, 100K chats | 34,054 | 80 | 25.0 kW | 135 | 90 |

8K chats unless stated; 97% bond yield. Rubin runs on the same traffic with its own extra copies.

## Attacks

| Attack | Code 400 | Code 800 | Creative 400 |
|---|---|---|---|
| Plan | 368 | 324 | 182 |
| Popularity data badly out of date | 322 | 302 | 168 |
| Users very different from the average | 366 | 323 | 181 |
| Extreme popularity spread, 2.2 | 359 | 325 | 182 |
| Module links at half speed | 349 | 304 | 173 |
| 10 us delay per layer instead of 5 | 338 | 257 | 152 |
| **20 us delay per layer** | **281** | **110** | **82** |

100 random trials varying both machines, including Rubin's cost, software delay and 8-bit speed:

| Case | AI-1K median (10 to 90%) | Rubin median (10 to 90%) | AI-1K ahead |
|---|---|---|---|
| Code, 400 | 309 (217 to 402) | 200 (169 to 245) | 95% |
| Code, 800 | 174 (92 to 298) | 124 (83 to 162) | 74% |
| Creative text, 400 | 112 (70 to 177) | 81 (67 to 99) | 76% |

## What this shows

- Uneven expert use is manageable. The chosen layout loses 1% between the mildest and the measured spread.
- Delay per layer is now the largest risk to the lead, above memory and balance. At 20 us the 800 lead is gone.
- The 28.5 kW burst adds nothing in the three 8K cases, because they no longer reach 25 kW.
- Non-expert weights are now the longest part of a step: 5.5 of 11.3 ms at 219 users. They run in the slower 8x8-bit mode.

## Not covered

Prompt processing, chats of mixed length, software overhead beyond the fixed delay, and measured K3 traffic. Rubin's parts
cost is an estimate, and these figures compare parts cost, not selling price.

## Sources

- Expert load measurements: [Alcor, December 2026](https://arxiv.org/pdf/2612.16088)
- Kimi K3 expert balancing: [technical report](https://arxiv.org/pdf/2607.24653)
- Load shifting over time: [PROBE](https://arxiv.org/pdf/2602.00509), [UltraEP](https://arxiv.org/pdf/2606.04101)
