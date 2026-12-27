# M-X step 2: bonds, second layer and the path into the compute die

> Correction: the comparisons between AI-1K and Rubin on this page use an older model with errors in both directions. Use `MX_STEP4.md` instead.

Decision: 1z-class DRAM is the baseline and 1b-class is the backup. Paper design from `stack.py`; no silicon exists.
Marks: S sourced, A assumed, C calculated or simulated.

## Design

| Item | Value |
|---|---|
| Order, from the bottom | base, compute die facing up, DRAM layer 1 facing down, DRAM layer 2 facing down, cold plate |
| DRAM masks | one design for both layers |
| Bond spacing | 9 um at both faces |
| Wires per bank | 184: 136 data, 40 command and clock, 8 spare |
| Speed per wire | 0.8 Gb/s, two bits per 2.5 ns column step |
| Vias in layer 1 | 184 signal and 12 power per bank, 5 um copper, 9 um spacing |
| Signal bonds per compute die | 235,520, about 5% of the sites available |
| Driver | 500 ohm, 0.75 V swing |
| Spare banks | 43 of 640 per layer |
| Assembly | tested dies placed one by one |

## One mask for both layers

Each bank has bond sets A and B on its front. Set A is its own data. Set B passes the layer above through to the
compute die. On the back, the pads sit exactly under set A's position and connect to set B. When two identical dies are
stacked, the upper die's own data lands on the lower die's pass-through. Both layers have their own wires, so they
run at full speed together. Layer 2's vias are unused and that die can stay thick.

## The area problem

Step 1 left 2% spare area. Layer 2's wires must cross layer 1. The usable limit is 392 mm2.

| Option | Area lost | Die needs |
|---|---|---|
| One bit per wire, 6 um vias (published in stacked DRAM) | 1.9% | 381 mm2 |
| One bit per wire, 9 um | 4.3% | 391 mm2, almost nothing spare |
| One bit per wire, 10 um | 5.3% | 395 mm2, too big |
| **Two bits per wire, 9 um** | **3.2%** | **386 mm2** |
| Two bits per wire, 10 um | 3.8% | 389 mm2 |

Two bits per wire still fits if the manufacturer insists on a 10 um spacing.

## Signal path (circuit simulation)

| Path | Opening at the receiver | Delay |
|---|---|---|
| Layer 1, normal / 3x weak driver | 100% / 97% of swing | 0.05 / 0.12 ns |
| Layer 2, normal / 3x weak driver | 98% / 63% | 0.12 / 0.30 ns |

The first driver, 1 kohm, left layer 2 with 16% in the weak case and was rejected. Clock jitter, supply noise and
crosstalk are not simulated.

## Bond defects

A trapped particle leaves a bubble that can cut every wire of a bank, so spare wires alone do not help. A bank is
switched off and one of the 43 spares replaces it. 1,500 random stacks per row:

| Particles per cm2 | Median bubble radius (A) | Good without spare banks | Good with spare banks |
|---|---|---|---|
| 0.1 (S) | 150 um | 68% | 100.0% |
| 1.0 | 150 um | 2% | 99.9% |
| 0.1 | 400 um | 52% | 99.5% |
| 0.5 | 400 um | 4% | 95.7% |
| 1.0 | 400 um | 0% | 84.9% |

For random single-bond failures, eight spare wires per bank hold up to 1 failure in 1,000 bonds.
This counts lost connections only. It leaves out cracked dies, delamination, handling damage and hot spots over
bubbles. The same 43 banks must also cover DRAM manufacturing defects, which step 3 handles.

If all 43 spares are used, speed is 6.34 TB/s per layer. With 3.33 ns columns it is 4.94, and with 8 ms refresh as well
4.82, so that combination misses the 5 TB/s target by 1% to 4%.

## Compute side

- The compute die is divided into 160 tiles, each under four bank slots and wired to 8 banks across both layers.
- A tile receives 85 GB/s and has 18.6 TOPS. Weights are used by the tile beneath their bank, so they travel about
  0.8 mm. Activations, which are much smaller, cross the chip.
- Each bank feeds two 2 KB buffers, which also cross from the DRAM clock to the compute clock.
- Interface area is 8.3 mm2 per die against 16 budgeted (circuit sizes A).
- Energy from memory to compute is 1.03 pJ/bit using the published DRAM figure, 0.38 in our own model. We plan
  with 1.5. The target was 2 to 4.
- One Kimi K3 expert is 17.5 MB, about 7 rows in each bank of a die. Rounding to whole rows wastes 4%, or 16% if the
  expert is split across a module's four dies.

## Why the compute die stays at the bottom

On top it would run the DRAM about 4 C cooler (72 against 76 C). But 287 A of supply and every outside link would have to
cross both DRAM layers. The vias would take only 0.6% of the area; the high-speed links are the harder problem.

## Assembly

Bonding whole wafers would give about $1,600 per good stack, because one bad die spoils the other two. Placing tested dies
costs about $1,000. Yields and bonding prices are assumed.

## Effect on AI-1K v2 with Kimi K3

| | Before M-X | M-X plan, 90% bonds | M-X plan, 97% bonds | Rubin |
|---|---|---|---|---|
| Code, 400 tok/s per user | 247 | 250 | 297 | 216 |
| Code, 800 | 181 | 215 | 256 | 18 |
| Creative text, 400 | 107 | 123 | 146 | 63 |

Tokens/s per $1,000 of parts at the 25 kW limit, central estimates. Rubin's cost is estimated.

## Open for later steps

- Step 3: share the spare banks between DRAM defects and bond defects, and retention tails.
- Step 4: the system simulator treats a module's four dies as one memory. Experts held by a single die may load
  the dies unevenly, which would lower these results.
- Step 5: supply noise, heat over bubbles, and a new stress run with this stack order.

## Sources

- Stacked DRAM with 3 um bonds and about 6 um vias: [stacked embedded DRAM, 2023](https://www.mdpi.com/2079-9292/12/5/1077)
- Via of 47 mohm and 86 fF with a 10 x 10 um reserved area: [Georgia Tech, 2022](https://gtcad.gatech.edu/www/papers/lingjun-tcpmt22.pdf)
- Particle density of 0.1 per cm2, bubble behaviour, 50 nm alignment: [YAP+ bond yield model](https://arxiv.org/pdf/2511.05506)
- Bond spacing in production, 9 um in 2023 and 6 um in 2025: [Tom's Hardware](https://www.tomshardware.com/tech-industry/semiconductors/hybrid-bonding-roadmap-examined)
