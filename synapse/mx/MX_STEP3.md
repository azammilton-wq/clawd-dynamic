# M-X step 3: error correction, refresh and repair

> The weight copy now sits on the host disks instead of LPDDR5X. See `../capacity/MX_STEP6.md`.

> Correction: the comparisons between AI-1K and Rubin on this page use an older model with errors in both directions. Use `../LINK.md` instead.

Paper design from `ecc.py` and `repair.py`. Marks: S sourced, A assumed, C calculated or simulated.

Correction to step 2: 10 GB needs 597 banks, so 43 banks are spare, not 44. Step 2 has been updated.

## Design

| Layer of defence | What it does |
|---|---|
| 1. Error code | each 128 data bytes carry 8 check bytes; repairs any 3 bad bytes and flags more |
| 2. Spare rows | 128 per bank; replace rows where one codeword has two or more weak bytes |
| 3. Reload | flagged weights are read again from the LPDDR5X copy, about 1 us per row |
| 4. Dead-block rescue | if one of a bank's 17 blocks dies, its bytes are rebuilt, the data is moved and the bank retired |
| 5. Spare banks | 43 per layer: 27 for DRAM faults, 12 for bond defects, 4 for ageing |

Refresh is every 16 ms up to 85 C and every 8 ms from 85 to 95 C. All memory is read and checked once a minute.

## Why this code

M-X reads full rows, so the code can cover four transfers instead of one at no cost in speed. It adds 10 ns before
data can be used. Bits are arranged so a dead wire damages one byte and a dead block damages exactly eight.

| Test | Result |
|---|---|
| 1 and 3 bad bytes, 1,500 trials each | all repaired |
| 4, 6, 12 and 64 bad bytes, 2,500 trials each | all flagged |
| Badly damaged data passing as good (C) | 1 in 2.7 million |
| Whole dead block, 300 trials | all rebuilt |
| Encoder against an independent library | identical |

The formula behind the 1 in 2.7 million was checked at a weaker setting: 69 silent errors in 20,000 against 63 expected.
Rescue mode uses every check byte, so it cannot detect further errors. It is for moving data only.

## Weak cells and refresh

Measured chips had 2,464 failing cells in 2 GB at 1,024 ms and 45 C, rising 10 times per 10 C (S). Taking that to 16 ms is
a long extrapolation, so two slopes were tried (A). The worse one gives:

| Condition | Weak cells per layer | Codewords already using one repair | Rows replaced per bank |
|---|---|---|---|
| 75 C, 16 ms | 3,246 | 0.004% | 1.0 |
| 85 C, 16 ms | 32,457 | 0.038% | 1.0 |
| 95 C, 8 ms | 81,143 | 0.095% | 1.1 |

One row per bank is an assumed allowance for row faults. If weak cells are 30 times more common, 9.4 rows are replaced, still
far below 128. Even at one wrong bit per billion read, the box would flag almost nothing.

## Yield

A shared-circuit fault kills the die; 5% of faults are assumed to do so. Dies with more than 27 dead banks are rejected.

| Bank-killing faults per cm2 | Voids per cm2, radius | DRAM dies accepted | Good stacks after bonding |
|---|---|---|---|
| 0.2 | 0.1, 150 um | 96% | 100% |
| 1 | 0.1, 150 um | 82% | 100% |
| 1 | 0.1, 400 um | 82% | 98.8% |
| 1 | 0.5, 400 um | 82% | 92.8% |
| 3 | 0.1, 150 um | 55% | 100% |
| 6 | 0.1, 150 um | 25% | 99.8% |

43 spare banks are enough at up to about 1 fault per cm2. Published yield studies use 0.02 to 1. Above that, dies fail
mainly because of shared circuits, so extra spare banks would not help. Stack yield counts lost banks only and excludes
handling damage.

## Repeated reads

Reading one row many times can flip bits in its neighbours. Published minimums are 3,556 reads for HBM2 and 5,100 for DDR5.
M-X holds rows open longer and has neighbours on both sides, so the limit used is 1,496.
Kimi K3 opens a weight row 1.4 times per refresh at 400 tok/s per user, and 8 times for one very fast user.
A software fault could open one row 85,106 times. As a guard, one open in 50 also refreshes a random neighbour. That leaves
a 3 in 10 million chance of an unprotected run and costs 0.5% of time.

## Speed after all overheads

6.76 TB/s per layer against 5 needed. Refresh takes 2.5%, the guard 0.5% and checking under 0.01%.

## Effect on AI-1K v2

120 random trials with 95% to 99% bond yield and 1 to 2.5 pJ/bit: AI-1K beats Rubin on parts cost in 80% of trials at
400 tok/s, up from 49%. Median 242 tok/s per $1,000. These trials assume stacked DRAM at $20 to $60/GB. Earlier trials showed that $15 to $30/GB helps further.

## Open

- User history has no second copy. If it is flagged, that user's prompt must be processed again.
- Real defect counts and weak-cell data must come from the DRAM manufacturer.
- Step 4 tests whether K3 traffic loads dies and banks evenly.

## Sources

- Weak cells: [REAPER, 368 LPDDR4 chips](https://safari.ethz.ch/projects_and_seminars/fall2021/lib/exe/fetch.php?media=ps_softmc-fs2021-reaper.pdf)
- Repeated reads: [HBM2 study](https://arxiv.org/pdf/2310.14665), [DDR5 study](https://zenodo.org/records/25596576), [long-open rows](https://arxiv.org/pdf/2306.17061)
- Long codes for AI memory: [REACH, 2026](https://arxiv.org/pdf/2609.10861)
- Defect range: [stacked DRAM repair study](https://www.researchgate.net/publication/280717360_Logic-DRAM_co-design_to_efficiently_repair_stacked_DRAM_with_unused_spares)
- Bond particles: [YAP+](https://arxiv.org/pdf/2511.05506)
