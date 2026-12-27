# Energy per token

> The compute tile now has its own measured energy. `tile/TILE.md` replaces the results and Rubin tables here.

Question: where do the 25 kW go on Kimi K3, and what can be cut?
From `mx/energy.py`, `mx/energy_attack.py`, `mx/energy_trials.py`, `mx/trim.py` and `mx/history_skip.py`. Marks: S sourced,
A assumed, C calculated or simulated, M measured here on a small open model.

## Result

| Workload | Before, J per token | Now | Tokens/s before | Tokens/s now |
|---|---|---|---|---|
| Benchmark code, 400 tok/s per user | 0.27 | 0.20 | 91,251 | 126,963 |
| Benchmark code, 800 | 0.31 | 0.22 | 81,319 | 111,242 |
| Agent code, 400 | 0.44 | 0.22 | 56,262 | 107,314 |
| Creative text, 400 | 0.55 | 0.25 | 45,494 | 98,821 |
| Agent code, 400, 100K chats | 1.29 | 0.52 | 19,333 | 47,799 |

Whole box at the wall, up to 25 kW, 8K chats unless stated. No change to silicon area or to the 24 modules.

**Correction.** Earlier pages used 4.73 kept tokens per step for all code. That fits short benchmark problems. The K3 drafter
keeps 3.11 on SWE-bench Pro and 3.23 on 95K-token chats (S), so the agent and 100K rows use those.
This page also adds energy that was missing: choosing the output word, and 12 W per module for memory refresh (A).

## Where the power went, kW

| Use | Benchmark code, before | 100K chats, before | Benchmark code, now | 100K chats, now, 1.5 GHz |
|---|---|---|---|---|
| Non-expert compute (8 x 8-bit) | 7.1 | 2.2 | 7.2 | 2.6 |
| Expert compute | 3.1 | 1.0 | 3.1 | 1.1 |
| History compute | 2.5 | 9.5 | 1.8 | 7.5 |
| Memory reads | 2.1 | 2.2 | 3.1 | 4.1 |
| Chips idling | 5.2 | 5.2 | 5.2 | 5.2 |
| Links | 1.6 | 1.6 | 1.2 | 1.2 |
| Boards, host, cooling | 3.1 | 3.1 | 3.1 | 3.1 |

## What changed

1. **Check fewer drafted tokens.** The drafter always proposes seven tokens, and many are wrong. It also scores its own
   confidence, so the chip checks only the likely ones: about 4 per step instead of 8 on benchmark code, 2 on agent code.
   This is the largest saving. SGLang's published trimming keeps 88 to 97% of the usable tokens with 2.9 to 5.2 checked (S). Our
   setting trims harder, because power is scarce.
2. **Skip history that does not matter.** Attention first scores every past token. The chip then reads values only where the
   weight is large enough. By construction, the skipped weight never exceeds 3% in total.
3. **Shorter-reach circuits on the board links**, 4 pJ/bit instead of 6 (S for 3, plus 1 A).
4. **Clock follows the load.** 1.5 GHz on most work, 1.3 on agent code and long chats.

## Measured: skipping history

Qwen2.5-0.5B on a technical report and on source code, last 128 tokens of each text (M):

| Setting | Positions kept | Same top word as full attention |
|---|---|---|
| 8-bit history, already standard | 100% | 94 to 99% |
| Skip, 3% limit | 23 to 26% | 98 to 100% |
| 4-bit history | 100% | 17 to 50%, rejected |

The weight really dropped was about 0.25%, and loss moved by 0.0003 at most. The plan assumes 45% kept, to leave a margin.
**K3 may behave differently.** Only every fourth K3 layer uses this attention, and those layers may look at more positions.

## Tried and rejected

- More modules at a lower clock: 30 modules at 1.1 GHz gave 417 tok/s per $1,000 against 491. Each module adds idle power.
- 4-bit history, as shown above.

## Against Rubin

Tokens/s per $1,000 of parts. Rubin gets the same draft trimming and history skipping, and has no power limit.

| Workload | AI-1K | Rubin today | Rubin, delays halved | 60 trials: AI-1K median | Rubin median | AI-1K ahead |
|---|---|---|---|---|---|---|
| Benchmark code, 400 | 491 | 271 | 375 | 396 | 386 | 58% |
| Benchmark code, 800 | 430 | 19 | 250 | 315 | 187 | 92% |
| Agent code, 400 | 415 | 131 | 265 | 312 | 231 | 82% |
| Creative text, 400 | 382 | 51 | 225 | 272 | 168 | 92% |
| Agent code, 100K | 185 | 86 | 181 | 132 | 138 | 45% |

In the trials Rubin's delays range from today's down to 40% of them, and AI-1K's inputs vary mostly toward worse values.

## Attacks

| Change | Code 400 | Agent code | Agent code, 100K |
|---|---|---|---|
| Plan | 491 | 415 | 185 |
| No draft trimming | 376 | 236 | 108 |
| Drafter confidence twice as noisy | 476 | 398 | 178 |
| K3 cannot skip history | 472 | 407 | 159 |
| Arithmetic uses 30% more | 447 | 373 | 173 |
| Memory at 2.5 pJ/bit instead of 1.5 | 460 | 372 | 170 |
| Idle power 50% higher | 460 | 375 | 174 |

## Next targets

| Target | Code 400, J per token | Agent code | 100K |
|---|---|---|---|
| Plan | 0.20 | 0.22 | 0.52 |
| Arithmetic energy halved | 0.15 | 0.17 | 0.40 |
| Idle power halved | 0.17 | 0.20 | 0.46 |
| Both | 0.13 | 0.15 | 0.36 |

The plan uses an arithmetic energy fitted to a GPU. NVIDIA's 5nm research chip reached 13 to 20 TOPS/W on 8-bit work at
0.67 V (S), 5 to 7 times our 2.7 TOPS/W at a higher voltage and a full chip, so halving is plausible for a dedicated tile. It is not shown yet.
After either target the box runs out of compute at 8K chats, so the gain is mostly a lower power bill.

## Not proven

- The trimming model's spread of easy and hard steps is assumed (A). It needs drafter logs from K3.
- History skipping on K3 itself, and above 16,000 tokens.
- Idle power, 0.12 W/mm2, is assumed and is now the second-largest use.

## Sources

- [K3 drafter, kept tokens by benchmark](https://huggingface.co/Inferact/Kimi-K3-DSpark)
- [DSpark trimming in SGLang, July 2026](https://www.lmsys.org/blog/2026-07-06-dspark-sglang/), [in vLLM, August 2026](https://vllm-project.github.io/2026/08/14/dspark-adaptive-verification.html)
- [NVIDIA 5nm research chip](https://ieeexplore.ieee.org/document/10019275/)
- [Link energy by reach, 2022](https://www.ieeetoronto.ca/wp-content/uploads/2022/12/Davide-Pushing-Energy-Efficiency-Limitis-in-Wireline-Communication-1.0.pdf)
