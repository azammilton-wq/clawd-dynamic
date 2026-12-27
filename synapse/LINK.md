# LINK v1 and the control path

> Later savings and a corrected drafting figure are in `ENERGY.md`, which replaces the results tables here.

Question: is 5 us of delay per layer realistic for AI-1K, and what must the links and control hardware look like?
Paper design from `mx/chain.py` and `mx/chain_trials.py`. Marks: S sourced, A assumed, C calculated or simulated.

## Answer

The design needs 2.75 us per layer for one user, counting messages, control and the slow start of each operation (C). The old
plan allowed 9 us: 5 for control and 4 for messages. Work overlaps, so an extra 5 us costs 4% or less. Power is the limit now.

## Errors found and fixed

| Error | Effect |
|---|---|
| Exchange traffic between modules that share weights was divided by the group size once too often | 8 times too low for groups of 8. Checked by counting bytes in a real exchange |
| Rubin was held to 1,100 W per GPU, the GB300 figure | Unfair to Rubin. It now has no power limit, which favours it |
| Drafting was charged as 76 layer delays on AI-1K, a figure fitted to GPU software | Replaced by 30 us, from the five-layer drafter and seven token choices |
| Choosing the output word was left out of the step | Added for AI-1K and Rubin, 0.13 ms per step at 236 users on AI-1K |

These replace the Rubin comparison in `mx/MX_STEP4.md`. Its layout and expert-balance results still hold.

## Links

| Item | Choice |
|---|---|
| Boards | 4 boards of 6 modules. Modules on a board share the non-expert weights |
| Layout | every module wired straight to every other, no switch chip |
| Lanes | 96 per module at 112 Gb/s: 12 to each of 5 board neighbours, 2 to each of 18 others |
| Usable speed, each way | 600 GB/s on the board, 460 GB/s for expert traffic to all modules |
| Backplane | 432 lanes, each a pair of wires per direction |
| Where it sits | two I/O chiplets per module, up to 86 mm2 together at 0.9 mm2 per lane (S for the lane) |
| Power | 65 W per module at 6 pJ/bit (S 4 to 5 for the lane, plus 1 A), charged all the time |
| Error correction | middle strength, 50 ns (S: 3 to 50 for light codes, 100 to 150 for Ethernet class) |
| One message | 192 ns, memory to memory (C from A and S parts); 200 used |

A lighter code saves 47 ns, but its resends cost 110 to 300 ns per exchange on average, because one late link holds up all
24 modules. A switch gave 293 tok/s per $1,000 against 367, mostly from its extra power.

## Control path

1. Each module has a hardware sequencer holding the program for all 93 layers. The host CPU prepares the next step while
   the current one runs, and is never waited on inside a step.
2. A start signal and a finish signal run through a tree across the four dies. Budget 175 ns per operation, including
   emptying the pipeline (A).
3. A small routing unit picks 16 of 896 experts, shares counts with all modules, chooses copies and builds the read lists.
   Budget 300 ns (A). Every module runs the same rule on the same counts, so they agree without asking each other.
4. Tokens move through a layer in up to 12 groups, so exchanges run while the matrix units work on the next group.
5. Drafted tokens keep the old user state and the pending updates. Rejected tokens are dropped without a copy.

## Results on Kimi K3, 25 kW, 8K chats

Tokens/s per $1,000 of parts. AI-1K includes $6,600 for I/O chiplets, boards and backplane (A).

| Case | AI-1K | Users | Rubin, today's delays | Rubin, delays halved |
|---|---|---|---|---|
| Code, 400 tok/s per user | 367 | 236 | 232 | 296 |
| Code, 800 | 324 | 100 | 18 | 213 |
| Creative text, 400 | 181 | 108 | 40 | 126 |
| Code, 400, 100K chats | 116 | 68 | 133 | not run |

"Today" is set so one Rubin user gets the published 885 tok/s. That leaves little room at 800, so its result there changes
sharply with small software gains.

60 random trials varying both machines, with Rubin's delays anywhere from today's down to 40% of them:

| Case | AI-1K median (10 to 90%) | Rubin median (10 to 90%) | AI-1K ahead |
|---|---|---|---|
| Code, 400 | 288 (227 to 372) | 291 (224 to 397) | 53% |
| Code, 800 | 241 (198 to 319) | 163 (31 to 245) | 87% |
| Creative text, 400 | 139 (112 to 184) | 104 (53 to 146) | 82% |

**At 400 tok/s on code the two are level on parts cost.** The advantage is in fast service. On 100K chats Rubin is ahead.

## Attacks on the design

| Attack | Code 400 | Code 800 | Creative 400 |
|---|---|---|---|
| Plan | 367 | 324 | 181 |
| Message takes 1 us instead of 0.2 | 360 | 324 | 181 |
| Every start and finish takes 1 us | 360 | 324 | 181 |
| 5 us more per layer | 352 | 321 | 180 |
| 10 us more | 336 | 290 | 164 |
| 20 us more | 306 | 215 | 129 |
| No overlap between exchange and compute | 306 | 291 | 162 |
| Links at 10 pJ/bit | 335 | 296 | 168 |
| Burst, 28.5 kW | 368 | 353 | 197 |

Rule for the software phase: total delay per layer must stay under about 8 us.

## Not proven

- The 175 and 300 ns budgets need a clock-level simulation of the sequencer and routing unit.
- Lane energy and area come from a 2022 presentation. They need a vendor quote.
- Signal quality on the boards and backplane, and what happens when a link or module fails.
- Rubin's parts cost is an estimate, and its power draw is not modelled.

## Sources

- [SerDes energy, area and delay, Tonietto, 2022](https://www.ieeetoronto.ca/wp-content/uploads/2022/12/Davide-Pushing-Energy-Efficiency-Limitis-in-Wireline-Communication-1.0.pdf)
- [PCIe 6.0 light error correction and resend rate](https://ewh.ieee.org/r6/san_diego/sscs/events/slides/2021_08_27_PCIe6.0_IEEE_CAS_iDLP_Debendra.pdf)
- [Kimi K3 drafter: five layers, seven tokens](https://huggingface.co/Inferact/Kimi-K3-DSpark)
- [Kimi K3 technical report](https://arxiv.org/pdf/2607.24653), and K3's published model code for the order of operations
- [Rubin at 885 tok/s for one user, on K3.1 Pro](https://vllm.ai/blog/2026-12-10-kimi-k31-pro-vera-rubin)
