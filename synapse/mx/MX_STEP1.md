# M-X step 1: memory cell array and banks

One DRAM layer of 20 x 20 mm. Each compute die carries two. Paper design backed by circuit simulation; no silicon exists.
Marks: S sourced, A assumed, C calculated or simulated.

## Design

| Item | Value |
|---|---|
| Process | 1z class, cell of 0.0020 um2 |
| Banks | 640 in a 20 x 32 grid, each 935 x 511 um in a 1.0 x 0.625 mm slot |
| Bank capacity | 16 MiB of data |
| Row | 2,048 bytes of data plus 128 bytes of error-correction bits |
| Rows | 8,192 plus 128 spare, in 13 blocks |
| Cells on each bitline | 640 |
| Sense amplifier | offset cancelling |
| Refresh | every 16 ms |
| Connection | each bank has its own 312 bonds straight down |

## Results per layer

| | Need | Design | With slower columns (3.33 ns) and 8 ms refresh |
|---|---|---|---|
| Capacity | 10 GB | 10.74 GB | 10.74 GB |
| Speed, reading whole rows | 5 TB/s | 6.80 TB/s | 5.16 TB/s |
| Time lost to refresh | | 2.5% | 5.0% |

- Area: 383 of 400 mm2. About 2% of slack, so this is the tightest number in the design.
- Energy: 0.26 pJ/bit in our model, which omits leakage and clocking. We plan with 0.88 pJ/bit, published for a similar
  bonded DRAM. The target of 2 to 4 pJ/bit includes the logic die, which is step 2.
- Bonds: 199,680 signal bonds per layer. A 9 um pitch offers 4.9 million sites, so 3 um bonding is unnecessary.

## Why these choices

1. **Row length and bank count.** Weights are read in large blocks, so a bank opens a row and sends all of it. The cost
   of opening the row is shared across 2 KB. This would perform poorly on small random reads.
2. **640 cells per bitline.** 512 gives more signal but less capacity. 768 falls below 5 sigma at 16 ms.
3. **16 ms refresh.** Short banks have few rows, so refreshing twice as often costs only 1.2% more time and nearly
   doubles the worst-case signal margin.
4. **Offset-cancelling sense amplifiers.** Without them the margin is 1.9 sigma, and the memory would not work.

## Attacks on the design

| Test | Result |
|---|---|
| Circuit signal against the hand formula, 256 to 1,024 cells | within 3% |
| Worst stored 1 (cell loses 35% in 32 ms, A) | 63 mV signal, 5.5 sigma |
| 5-sigma sense offset, small cell and noise together | reads correctly |
| Offset larger than the signal | fails, as it should |
| 2,000 random circuits | 0 wrong |
| Slowest sense, restore, precharge | 4.9, 9.3, 4.5 ns; the design allows 14 ns to open and 14 to close |
| Worst cell loses 50% in 32 ms instead | 4.1 sigma at 16 ms: fails the 5-sigma rule. 6.4 at 8 ms |

2,000 trials cannot prove a failure rate of one in millions. The sigma figures carry that claim, and they rest on
assumed spreads.

## Process choice

| Process | 640 banks need | Result |
|---|---|---|
| 1y class | 428 mm2 | does not fit; 586 banks, 9.8 GB |
| 1z class | 383 mm2 | fits |
| 1b class | 269 mm2 | fits easily |

The layout model is 4% below published density for 1y and 1z, and 22% below for 1b. One correction factor was set on
the 1y figure; 1z and 1b then served as tests. 1y misses by 2%, which is inside the model error.

## What we cannot design ourselves

The capacitor, access transistor and their recipe belong to the DRAM manufacturer. M-X covers everything around the cell:
bank, sense timing, error correction, bonds, controller and test. A manufacturer's transistor models must replace the
generic ones in `circuit.py` before any layout.

## Not checked yet

Repeated-read disturbance between rows, real retention tails, power delivery through the stack, data-line timing in the
circuit simulator, and whether real Kimi K3 traffic keeps whole rows busy.

## M-X plan

1. Cell array and banks (this document)
2. Bonds, through-vias, second layer and the logic-side data path
3. Error correction, spares, refresh and bond repair, aiming at 97% yield
4. Controller and data placement, tested with Kimi K3 traffic
5. Power delivery and heat for the full stack
6. LPDDR5X capacity memory
7. Cost, test plan and lab test chip

## Sources

- Cell sizes and density: [TechInsights DDR5 comparison](https://www.techinsights.com/blog/industry-leading-ddr5-technology), [SK hynix 1b summary](https://cyberraiden.wordpress.com/2026/08/23/sk-hynixs-1b-1%ce%b2-dram-node-the-companys-fifth-generation-10-nm-class-process-technology/) (secondhand)
- Cell charge of 6 to 7 fF: [SemiAnalysis](https://newsletter.semianalysis.com/p/the-memory-wall)
- Bitline of 0.04 fF per cell: [US patent 12417798](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/12417798)
- Sense amplifier offset, simulated: [offset-compensated design, 2026](https://doi.org/10.1145/3766671.3766819)
- Sense amplifier area: [bitline length study](https://arxiv.org/pdf/2008.11367)
- Bonded DRAM at 0.88 pJ/bit and 34 GB/s per Gbit: [stacked embedded DRAM](https://www.researchgate.net/publication/350000104_A_Stacked_Embedded_DRAM_Array_for_LPDDR44X_using_Hybrid_Bonding_3D_Integration_with_34GBs1Gb_088pJb_Logic-to-Memory_Interface)
- Custom stacked DRAM in trial production: [Nanya, March 2026](https://www.trendforce.com/news/2026/03/06/news-nanya-tech-reportedly-starts-custom-ai-memory-trial-progress-set-to-show-in-h2-2026/)
