# M-X step 7: cost, test plan and lab test chip

Paper design from `lab/`. Tags: S = published source, A = assumed, C = calculated. Nothing has been built or measured.

## Result

- **One good memory-and-compute stack costs about $899** (C). The box model already used $889, so the box stays near $286,000.
- **Compute energy is the number to test first.** If it comes out 1.4 times our estimate, we lose to a Rubin with halved delays.
- **When several numbers miss together, we still beat today's Rubin in 93% of trials, but a Rubin with halved delays in only 23%.**
- **The first two lab parts need no DRAM maker:** a 1 x 1 mm logic chip, and a stack of plain silicon to test bonding and heat.
- **The business case is thin against a better Rubin.** R&D is about $350 million (mostly A). Against today's Rubin about 3,200 boxes repay it. Against a
  Rubin with halved delays, we can match its price but not undercut it by 20%.

## Stack cost

| Part | Cost |
|---|---|
| Two DRAM dies | $548 |
| Compute die | $125 |
| Bonding and test between bonds | $92 |
| Stacks lost to bad bonds | $109 |
| Final test | $25 |
| **Total** | **$899** |

The DRAM price is what a 1z wafer earns today as ordinary DDR5, about $29,000 at $1.50 per Gb (S). A maker asked to build our part gives up that income, so I
charge all of it. Bond yield is 92% a layer (A), and stacks are tested after each bond so bad ones stop early.

| Change | Stack | Box |
|---|---|---|
| Bonds at 80%, one unverified report of today's level | $1,122 | $308k |
| Bonds at 60% | $1,802 | $373k |
| DRAM wafer at $46,000, the value of 1b | $1,227 | $318k |
| DRAM price doubles | $1,459 | $340k |
| 55% of DRAM dies accepted | $1,205 | $316k |

A stack may cost up to $1,819 before Rubin with halved delays gives more output per dollar on coding agents. In 20,000 random mixes the
median was $1,138, and 99% stayed under the limit. DRAM price moves the result most.

## How wrong can we be?

Each number is made worse alone, with everything else at plan. The limit is where a Rubin with halved delays wins on coding agents.

| Number | Plan | We lose at about | Room |
|---|---|---|---|
| Compute energy | 1.0 | 1.4 times | small |
| Power conversion | 88% | 76% | small |
| Memory energy | 1.5 pJ/bit | 2.6 pJ/bit | medium |
| Bond yield per layer | 92% | 60% | large |
| Memory speed | 52 TB/s per module | 53% of it | large |
| Clock | 1.0 GHz | below 0.6 GHz | large |

### Several misses at once

56 random trials drew all of these together with stack cost. The ranges are mine and lean to the bad side, because first designs usually miss that way
(compute energy 0.85 to 1.8 times plan, memory energy 0.7 to 2.2 times).

| | Ahead of Rubin today | Ahead of Rubin with halved delays |
|---|---|---|
| All trials | 93% | 23% |
| Compute energy within 1.25 times plan (21 trials) | | 57% |
| Compute within 1.25 and memory within 1.4 (13 trials) | | 85% |
| Compute energy above 1.25 (35 trials) | | 3% |

The median was 45 tokens/s per $1,000, against 69 at plan, 34 for Rubin today and 52 with halved delays. Test chip 1 is cheap and settles the largest of these questions.

## Test plan

| Test | What it is | Answers | Cost | Time |
|---|---|---|---|---|
| 0 | Bought DRAM on an FPGA board with the open DRAM Bender tools | weak cells against heat, repeated reads, our error code and repair | $50k to $150k (A) | 4 to 6 months (A) |
| 1 | Logic chip, 1 x 1 mm, 16 nm class shared run | compute energy and speed | run about 30,600 euros (S, academic terms), $0.3M to $1M with design tools and people (A) | 9 to 14 months (A) |
| 2 | Three plain silicon dies, 20 x 20 mm, bonded | bond yield, heat, cracks at -40 C, supply dip | $1M to $3M (A) | 12 to 15 months (A) |
| 3 | Small DRAM from a maker, bonded to a working logic die | the real memory: speed, energy, repair | $5M to $25M (A) | 18 to 30 months (A) |

Tests 0, 1 and 2 can run together. Test 3 starts only after tests 1 and 2 pass.

### Pass and stop rules

| Test | Pass | Stop and redesign |
|---|---|---|
| 0 | weak cells at 85 C and 16 ms no more than 30 times our figure; every injected fault repaired or flagged | more than 100 times, or silent errors |
| 1 | row energy no more than 1.25 times the prediction for that chip; ordinary rows use at least 1.6 times ours | above 1.4 times |
| 2, bonds | at most 7 bad bonds in 40; no open wires beyond the 8 spares a bank | yield below 60% |
| 2, heat | within 20% of the 3D model at 250 W | above 85 C in the DRAM positions at 212 W and 40 C water |
| 2, supply | dip under 50 mV for a 200 ns start, with the real regulator and 100 capacitors | above 75 mV, which even 25 mV more supply cannot cover |
| 3 | 1.5 pJ/bit and 80% of planned speed | above 2.6 pJ/bit |

Forty bonds, from 20 stacks, is a deliberate minimum. The rule passes a true 92% process 99% of the time and a true 70% process 6% of the time. A true 80%
process passes 44% of the time, which is acceptable because 80% still wins. Build 30 stacks, so 10 can be broken for strength and cold tests.
Small bubbles are counted over all 160 cm2 of bond, which gives far better evidence than counting whole stacks.

## Test chip 1

Written in `tc1.v`, using the same row as the real tile.

| Item | Value |
|---|---|
| Our rows / ordinary rows | 28 / 4, on separate supply pins |
| Test data | real weights and signals: 128 signal words and 4 weight blocks per row, in on-chip memory |
| Outside connection | clock, reset, 4 slow serial wires and a busy signal |
| Self-check | every pass is compared with the one before, at full speed |
| Supply test | bursts with rests of up to 255 clocks |

**Checked through its pins in simulation:** every total was exact in 8 set-ups, with random and extreme numbers. 14 of 14 injected faults were
caught, and no healthy row was blamed. The first self-check missed 3 of 13 faults because it never looked at the last block of a pass; that is fixed. The final pass has
no later pass to compare with, so the lab must read its totals.

A 16 nm chip cannot measure 7 nm energy directly. We predict the 16 nm result with the same method first, then see how far off the method was. That
ratio is what the pass rule uses.

Still to do before sending it out: the lab's 16 nm cell library, real memory blocks, clock generator, pads, timing sign-off and layout. The area looks like it fits in 1 mm2, but this is an estimate.

## Bond test stack

| Layer | Contents |
|---|---|
| Top die, 0.3 mm | 640 bond chains, 16 temperature sensors |
| Middle die, 0.04 mm | 640 bond chains through 5 um copper vias, 16 sensors |
| Lower die, 0.1 mm | 640 heaters where the compute rows will be, up to 250 W |
| Below | glass-core base; regulators and capacitors on 10 of the stacks |

One chain sits under each future memory bank, so a break shows which bank would have been lost. Bond spacing is 9 um, which leading labs already beat by a wide margin (S: 1 um shown).

## Who could do it

| Need | Candidates | Why |
|---|---|---|
| Test 1 | Europractice shared runs, through a university | published prices, but commercial use must be agreed |
| Test 2 | CEA-Leti, imec, NHanced | Leti showed die-to-wafer bonds at 1 um; NHanced says it accepts work down to one wafer |
| Test 3 | Nanya, Winbond, PSMC | Nanya reports over a dozen custom memory clients; Winbond already offers DRAM for stacking |

1,000 boxes need only about 1,900 DRAM wafers. That is a small order, so the largest makers are unlikely to be interested. We must also ask Nanya and Winbond whether their
process reaches our 1z-class density. Our 1y-class layout does not fit.

## R&D and break-even

| Item | Low | Middle | High ($M) |
|---|---|---|---|
| XPU design, 7 nm | 80 | 150 | 249 |
| XPU masks, two rounds | 7 | 16 | 30 |
| Link chiplet and licences | 10 | 25 | 50 |
| Custom DRAM, two rounds | 20 | 60 | 150 |
| Bonding, base and package | 10 | 20 | 40 |
| Box, boards, cooling | 5 | 10 | 25 |
| Compiler and system software | 30 | 60 | 120 |
| Lab phase, tests 0 to 3 | 4 | 11 | 30 |
| **Total** | **166** | **352** | **694** |

The high XPU figure and the masks come from published ranges (S). The rest are my assumptions.

| Selling price | Why that price | Boxes to repay the middle R&D |
|---|---|---|
| $573k | same value as Rubin today | 1,538 |
| $441k | 30% better than Rubin today | 3,204 |
| $375k | same value as Rubin with halved delays | 6,933 |
| $313k | 20% better than that | never, there is no profit |

This assumes 10% of the price goes to selling and support (A). It also leans on my estimate of Rubin's cost, so it needs a real quote before anyone invests on it.

## Not proven

- The 7 nm and 16 nm energy relation, until the lab's library is run through our method.
- Prices for tests 0, 2 and 3. No lab has quoted.
- Whether a DRAM maker accepts a custom part at this volume.
- Regulators and capacitors on a passive stack need a load switch that draws 445 A in 200 ns. That part is not designed.
- Export rules and patents. Bonding methods are licensed, and some countries restrict AI chips. Both need a specialist.

## Files

`limits.py`, `together.py`, `cost.py`, `samples.py`, `tc1.v`, `test_tc1.py`, `build_tc1.py`, `test_lab.py` and the result files. Both lab parts are in the 3D model.

## Sources

- [DRAM wafer value per mm2](https://www.chaincatcher.com/en/article/2291957)
- [Shared-run prices, Europractice](https://europractice-ic.com/schedules-prices-2025/), and [2026 terms](https://anysilicon.com/news/how-much-does-asic-design-cost-in-2026-real-price-ranges-by-process-node/)
- [Mask and design costs](https://www.charteredsemi.com/what-a-mask-set-is-and-why-it-costs-so-much/) and [wafer prices](https://siliconanalysts.com/data/wafer-pricing)
- [CEA-Leti 1 um die-to-wafer bonding](https://irtnanoelec.fr/en/actualite/die-to-wafer-hybrid-bonding-at-1-%CE%BCm-pitch-removing-bottleneck-for-ai-hardware/)
- [NHanced services](https://nhanced-semi.com/services/fab-services/)
- [Bond yields and tool speed today, unverified](https://fundaai.substack.com/p/deep-whats-holding-back-co-packaged)
- [Nanya custom memory](https://www.digitimes.com/news/a20260312PD221/hbm-demand-revenue-data-nanya-technology.html), [Winbond stacked DRAM](https://www.winbond.com/export/sites/winbond/product-selection-guide/file/2026-Winbond-Customized-Memory-Solution.pdf)
- [DRAM Bender](https://arxiv.org/pdf/2211.05838)
