# SYNAPSE feasibility study

Labels: **S** sourced, **C** calculated in `feasibility.py`, **A** assumed. Nothing here is measured on
SYNAPSE hardware, because none exists. Sources were read as search extracts, so check the originals
before quoting them outside the project.

> Update: the target model is now Kimi K3. The AI-1 size in section E is too small for it. See `REQUIREMENTS.md` and `SIMULATOR.md`.

## Summary

- The 75% cost cut works against NVIDIA's selling price. Against its production cost it does not:
  the memory alone uses the whole budget.
- Memory with HBM speed at DDR5 production cost per GB is not reachable with DRAM. Lower cost per unit of
  speed is reachable, by stacking a small amount of DRAM directly on the processor.
- Recommended: design 2, stacked DRAM plus ordinary LPDDR5X, sold as one standalone box for fast answers.
- On tokens per production dollar it trails an 8-GPU B300 server at 50 tokens/s per user and leads at 100. It loses to NVIDIA's newer Rubin
  racks on tokens per production dollar in every case tested.
- A production chip needs roughly $300M to $2B. A simulator, compiler and FPGA prototype do not.

## A. Project feasibility

| Goal | Verdict | Why |
|---|---|---|
| Own architecture, instruction set, compiler, runtime | Achievable | People and time. Start from MLIR/LLVM and an open CPU core |
| 75% below NVIDIA's selling price | Possible at volume | 25% of $400k to $550k is $100k to $138k. Our parts cost is about $121k before R&D and profit (C) |
| 75% below NVIDIA's production cost | Not reachable at equal capacity | B300 server production is about $113k (C). A quarter is $28k; 2.3 TB of HBM3E alone is about $29k (C) |
| 65% lower total cost to run | Hard | Needs the 75% purchase saving and also 16% to 38% lower power and space cost (C) |
| 65% lower electricity and cooling only | Extremely hard | Needs about 2.9x the work per joule |
| Match B300 on all workloads, training included | Extremely hard | Needs a full software ecosystem and equal memory speed. Drop training from version 1 |
| More bandwidth than HBM | Achievable for a small capacity | Stacked DRAM, tens of GB per processor |
| More bandwidth than HBM, below DDR5 cost, high capacity | Conflicts with manufacturing | Same DRAM cells, plus vias, bonding, a base die and stacking losses |

## B. Competitive baseline

| | B300 (per GPU) | MI355X | Rubin |
|---|---|---|---|
| Memory | 288 GB HBM3E | 288 GB HBM3E | 288 GB HBM4 |
| Bandwidth | about 8 TB/s | 8 TB/s | 22 TB/s |
| FP4 dense | 13.5 PFLOPS | 10 PFLOPS | 50 PFLOPS (basis not confirmed) |

All S. DGX B300: 8 GPUs, about 14 kW, 108 PFLOPS FP4 dense, 144 sparse.
Unresolved: NVIDIA's page says 2.1 TB total memory and another copy says 2.3 TB; bandwidth is given as 62 and 64 TB/s.

- NVIDIA reports 2.5 million tokens/s from 288 GPUs on DeepSeek-R1 (MLPerf v6.0, April 2026), or 8,681 per GPU.
  That is about 4.8% of peak FP4 (C, output tokens only), so peak FLOPS is a poor target.
- Rubin racks were reported running at cloud companies in November 2026 (S; one source disagrees).
  First SYNAPSE silicon would arrive 3 to 4 years from now (A), so B300 is the wrong finish line.
- Prices: DGX B300 about $400k to $500k; Supermicro HGX B300 from $545k (S).
- B200 costs about $6,400 to make, with $2,900 of it memory (S, Epoch AI, December 2025). No B300 breakdown
  was found, so this study uses B200 parts with B300 memory: about $6,600 (C).

Method: compare whole systems on the same model, context length and speed per user, reporting tokens per
dollar and per joule. State selling price and production cost separately.

## C. SYNAPSE M-X memory

Prices: HBM3E contract about $12 to $12.80/GB (S, July 2026). DRAM market average about $15.20/GB
(S, Q3 2026, converted). HBM is therefore no longer dearer per GB to buy, although it is dearer to make.
TrendForce is reported to forecast HBM4 at $24 to $44/GB in 2027 (S).

To reach 8 TB/s (C):

| Type | Needs | Power at 8 TB/s, both ends |
|---|---|---|
| HBM | 8 stacks, 8,192 data pins | 838 W at 13.1 pJ/bit (older A100 HBM) |
| GDDR7, 32 Gb/s | 63 chips, 2,000 data pins | 1,184 W at 18.5 pJ/bit |
| LPDDR5X, 9.6 Gb/s | 6,667 data pins | 1,536 W at 24 pJ/bit |

Energy per bit is S (TokenJoule). Memory-side-only figures are far lower: about 4 pJ/bit for HBM2.

| Architecture | Speed per package | Capacity | Energy pJ/bit | Cost | Main problem | Verdict |
|---|---|---|---|---|---|---|
| A. Custom wide interface | 1 to 2 TB/s (A) | 64 GB (A) | 3 to 5 (A) | Near HBM | A DRAM maker must build it | Phase 2 research |
| B. Memory chiplets | Adds up by count | High | A's, plus the fabric | A's, plus bridges | Fabric adds delay and power | Not first |
| C. Hybrid | 20 TB/s hot, 1.2 cold (A) | 30 + 128 GB (A) | 1 hot (A), 24 cold (S) | $30/GB hot (A), $15 cold | Heat, bonding, data placement | **Choose** |
| D. Near-memory compute | 8x inside the chip (Samsung claim, S) | Same as LPDDR | Less movement; no verified figure | Unknown | Fixed functions, no confirmed volume product | Add later |
| E. MRAM, ReRAM | Below DRAM | About 1 Gb per MRAM die (S) | 1 to 5 pJ per MRAM write (S) | 5 to 10x DRAM per bit (S) | Density and price | Boot and settings only |

- Sustained speed is taken as 60% of peak (A). No compression or cache gain is counted.
- DRAM row access takes tens of nanoseconds in all of A to D. Packaging does not change that much.
- Yield: 90% per bonded layer in the base case and 80% in the pessimistic case (A).

**Critical question.** HBM-class speed at a cost nearer DDR is credible only when split: fast memory for the
data read on every token, cheap memory for the rest. One module holding everything at DDR cost is not credible.

## D. Compute architecture

Compared: GPU-style SIMT is flexible but spends energy on control. Systolic arrays are efficient but rigid.
Reconfigurable arrays are flexible but hard to compile for. Recommended: tiles of small matrix arrays plus a
programmable vector unit, scheduled by the compiler.

| Separate hardware | Combined into programmable units | Left out of version 1 |
|---|---|---|
| Matrix engine (INT4, INT8, FP8) | Tensor, attention, reduction: matrix + vector unit | FP64, TF32 |
| Vector engine (BF16, FP32) | Sparse: zero-skipping inside the matrix engine | Training features |
| Data movement engine | | Compression engine, until tests justify it |
| Small RISC-V control processor | | |

FP4 stays under evaluation. Every precision choice must pass an accuracy test on the target model.

Chiplets: four 150 mm2 compute dies per module on a mature 5nm-class process, each with two DRAM layers on
top. Small dies yield better, and Synapse-Core v1 already covers heat, stress, solder and cost for this size.

## E. SYNAPSE AI-1

| Item | Proposal |
|---|---|
| Modules | 16, each with 4 compute dies |
| Fast memory | 480 GB, 320 TB/s total (A) |
| Capacity memory | 2 TB LPDDR5X, 19 TB/s total |
| Compute | 40 PFLOPS-class INT4 |
| Power | about 10.5 kW (C, with 2 kW assumed for the host) |
| Cooling | Direct liquid cooling. Air is possible at 65 to 75 W per die |
| X-LINK (die to die) | UCIe standard |
| M-LINK (memory) | Custom, direct bonded |
| S-LINK (box to box) | Ethernet first |

At 200 tokens/s per user each model layer has about 80 microseconds, network included. The study assumes the
links keep up, and that has not been tested.

## F. Economics

| Per box | B300 server | AI-1 |
|---|---|---|
| Accelerators with memory | $53k (C) | $61k (C) |
| Everything else | $60k (A) | $60k (A) |
| Total parts | $113k | $121k |

R&D per box:

| R&D total | 1,000 boxes | 10,000 boxes | 100,000 boxes |
|---|---|---|---|
| $300M | $300k | $30k | $3k |
| $1B | $1M | $100k | $10k |

- IBS puts chip design at about $416M to $540M for 5nm. Another estimate for real AI chips is $240M (S).
- To sell at 75% below $550k ($138k), AI-1 has about $16k left for R&D, support and profit. At $300M that takes
  about 18,000 boxes before any profit. Against $400k there is no room at all.
- Running cost: hardware is about 73% to 83% of the cost per GPU-hour (C, from one S source). A 75% hardware
  saving gives a 55% to 62% total cut, and lower power must supply the rest.
- Not modelled yet: maintenance, spares, and a five-year cost of ownership.

## G. Development strategy

Durations and costs are rough estimates (A).

| Phase | Output | Time | Cost | Done when |
|---|---|---|---|---|
| 1. Architecture | Simulator, instruction set draft, benchmark plan | 3 to 6 months | Under $50k | Simulator matches published results within 25% |
| 2. Memory | Simulated M-X controller, data placement tests | 6 months | Under $100k | Speed gain survives realistic traffic |
| 3. FPGA | One tile running a small language model | 6 to 12 months | $20k to $500k | Output matches software exactly |
| 4. First silicon | Small test chip on an older process | 12 to 18 months | $1M to $20M | Works at target energy |
| 5. Full accelerator | Production chiplet and stacked DRAM | 24 to 36 months | $300M to $1B | Beats the current NVIDIA system on the chosen workload |
| 6 and 7. Computer and production | AI-1 | 12 to 24 months | $100M or more | Customer trials pass |

For scale, Etched has reportedly raised about $1.9B and has no published sales.

Highest risks first:
1. Stacked DRAM supply. No DRAM maker is involved, and price, speed and energy are assumptions.
2. Export rules. US rules make foundries presume that chips at 16/14nm or below are restricted data center
   chips unless listed conditions are met. A Bangladesh-based designer needs an export-control lawyer before phase 4.
3. NVIDIA's pace. Rubin already beats this design on production cost.
4. Prior art and competition. d-Matrix is working on stacked DRAM, and NVIDIA has Groq-based systems for fast answers.
5. Software, which needs as much effort as the chip.

## H. Three designs compared

Test: 671B-weight mixture-of-experts model (37B active), 4-bit weights, 8K context. Results are upper limits.
The model gives 110k tokens/s for eight B300s; NVIDIA's record works out to 69k.

| Tokens per production dollar, B300 server = 1 | 20 tok/s per user | 50 | 100 | 200 |
|---|---|---|---|---|
| 1. HBM chiplets (closest to NVIDIA) | 1.05 | 1.05 | 1.05 | 1.05 |
| 2. Stacked DRAM + LPDDR5X | 0.42 | 0.81 | 4.9 | 27 |
| 2, pessimistic | 0.34 | 0.64 | 3.9 | 21 |
| 3. LPDDR5X only | 0.17 | 0.02 | 0.08 | 0.21 |

The large wins at 100 and 200 come from the 8-GPU server spending its whole time budget reading weights.
A 72-GPU rack shares that work, which removes most of the advantage:

| Tokens per production dollar, B300 rack = 1 | 20 | 50 | 100 | 200 |
|---|---|---|---|---|
| Design 2, one box | 0.36 | 0.48 | 0.70 | 1.22 |
| Design 2, nine boxes linked | 0.50 | 0.86 | 1.50 | 1.87 |
| Design 2, nine linked, pessimistic | 0.40 | 0.68 | 1.19 | 1.48 |
| Rubin rack (its cost and power are assumed) | 2.34 | 2.41 | 2.49 | 2.69 |

**Recommendation: design 2, aimed at fast answers from a single box.** Design 1 copies NVIDIA and gains
about 5%. Design 3 is cheapest but too slow for this model. Design 2 has a real advantage for a customer who
wants fast answers from a large model without buying a rack.

Stop or change course if phase 1 simulation shows less than 2x a B300 server at 100 tokens/s per user, or if no
DRAM partner can offer stacked DRAM under about $60/GB.

## Sources

- [NVIDIA DGX B300](https://www.nvidia.com/en-us/data-center/dgx-b300/), [datasheet copy](https://www.beyond.pl/wp-content/uploads/2026/09/nvidia-dgx-b300-datasheet.pdf)
- [AMD MI355X](https://www.amd.com/en/products/accelerators/instinct/mi350/mi355x.html), [Rubin](https://glennklockwood.com/garden/processors/r200), [Rubin deployment](https://whatledto.com/why/hopper-to-vera-rubin-production-shipments)
- [Epoch AI B200 cost](https://epoch.ai/data-insights/b200-cost-breakdown), [B300 prices](https://gpusmith.com/articles/en/nvidia-dgx-b300-price), [cost per GPU-hour](https://colocationscout.com/b300-cluster-rental-price.html)
- [NVIDIA MLPerf v6.0](https://developer.nvidia.com/blog/nvidia-extreme-co-design-delivers-new-mlperf-inference-records/)
- [HBM prices](https://capitalandcompute.net/memory-prices/hbm/), [DRAM average and HBM4 forecast](https://axis-intelligence.com/hbm-market-statistics/)
- [TokenJoule energy model](https://arxiv.org/html/2611.31509), [Fine-Grained DRAM, 2017](https://research.nvidia.com/sites/default/files/pubs/2017-10_Fine-Grained-DRAM:-Energy-Efficient/oconnor_and_chatterjee.micro2017.pdf)
- [Samsung LPDDR5X-PIM](https://www.tomshardware.com/pc-components/dram/hot-chips-2026-samsung-makes-lpddr5x-smart-with-logic-unit-in-memory-lpddr5x-pim-is-3-01x-faster-than-lpddr5x-in-ai-inference-with-8x-the-bandwidth), [STT-MRAM market](https://www.patsnap.com/resources/blog/articles/stt-mram-technology-landscape-2026-7-9b-market/)
- [Design cost by node](https://siliconanalysts.com/market-data/nre-design-cost), [AI chip funding](https://newmarketpitch.com/blogs/news/ai-chip-funding-trends)
- [US foundry rule, January 2025](https://www.federalregister.gov/documents/2025/01/16/2025-00711/implementation-of-additional-due-diligence-measures-for-advanced-computing-integrated-circuits), [November 2026 update](https://www.mayerbrown.com/en/insights/publications/2026/11/bis-extends-chip-controls-to-remote-access-and-tightens-license-requirements)
