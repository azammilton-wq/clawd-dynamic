# Serving simulator: speculative decoding, live traffic and power

> Correction: the comparisons between AI-1K and Rubin on this page use an older model with errors in both directions. Use `mx/MX_STEP4.md` instead.

`serve.py` extends `sim.py`. It runs thousands of steps with every chip group modelled separately, and adds:
- live requests, with prompts and answers sharing each step
- speculative decoding, with drafts accepted or rejected at random
- power per chip, with slowdown at the power limit
- slowest-user figures, time to first token, and error ranges from varying uncertain inputs together

The three values fitted in `sim.py` are unchanged.

## DeepSeek V4.1 Flash on 8 B300

The simulator gives 551B total and 15.7B active parameters (published: 552B and 16B). Measurements come from an
independent vLLM test on 8 B300 with random text, where only 12% to 19% of drafted tokens are accepted.

| Prompt and answer | Real tok/s | Simulated, server always full | Error | Real ms per token | Simulated, 8 waves | Error |
|---|---|---|---|---|---|---|
| 128 in, 1K out | 64,990 | 91,475 | +41% | 24.8 | 21.6 | -13% |
| 1K in, 1K out | 54,985 | 65,947 | +20% | 28.8 | 27.0 | -6% |
| 8K in, 1K out | 29,500 | 27,198 | -8% | 52.8 | 55.1 | +4% |
| 2K in, 128 out | 19,753 | 29,132 | +47% | 74.4 | 60.3 | -19% |
| 8K prompt reading only | 658,000 | 659,045 | 0% | | | |

- The "always full" column is the first prediction, made without tuning. It misses the 25% rule in two cases.
- "8 waves" copies a benchmark run: all requests are sent at once and timed to the last. It brings time per token
  within 19% but leaves total output 24% to 47% high.
- In the real test only 72% to 79% of user slots were producing tokens (output x time per token / 2,048). The
  simulator does not explain this, so **treat its total output as up to about 1.5x too high.**
- No measurement was found for this server with few users, so low-traffic results are unchecked.

### With normal text (4.72 tokens kept per step), 8K in, 1K out

| Users | Output tok/s | Per user | First token | Power per GPU | Whole server | J per output token | Per user, no drafting |
|---|---|---|---|---|---|---|---|
| 8 | 5,233 | 676 | 0.05 s | 651 W | 11.6 kW | 2.22 | 302 |
| 64 | 21,649 | 349 | 0.07 s | 684 W | 11.9 kW | 0.55 | 143 |
| 256 | 45,151 | 241 | 1.5 s | 690 W | 11.9 kW | 0.26 | 77 |
| 512 | 56,763 | 151 | 2.5 s | 682 W | 11.9 kW | 0.21 | 48 |
| 2,048 | 58,213 | 145 | 12.2 s | 681 W | 11.9 kW | 0.20 | 43 |

Beyond about 512 users, extra users mostly wait. These figures have not been checked against a measurement.

## Kimi K3 at 400 tok/s per user: AI-1K fails

Answers only, 8K chats, 4.73 tokens kept per step (coding).

| Tokens/s per $1,000 of parts | 100 per user | 200 | 400 | 800 |
|---|---|---|---|---|
| GB300 rack | 125 | 102 | 44 | 0 |
| Rubin rack, faster software | 287 | 265 | 209 | 18 |
| AI-1K | 122 | 119 | 110 | 66 |

- With AI-1K's uncertain inputs varied together, it beat Rubin in 0% of trials at 400 and 25% at 800.
- One user: AI-1K 2,375 tok/s, Rubin 932 simulated (885 measured with K3.1 Pro).
- AI-1K at 400: 15.7 kW and 0.49 J per token; GB300 rack 2.25 J. Rubin power is not modelled. The 10 kW box goal is missed.
- Checks: 8 GB300 with drafting, 268 simulated against 331 real. With later software, 509 against 842, so GB300 is
  understated here at low user counts.
- These are parts costs. NVIDIA sells B300 servers for about 3.5 to 4.9 times the estimated parts cost.

## What limits AI-1K

| Change (Rubin: 209 at 400, 18 at 800) | 400 | 800 | Power at 400 |
|---|---|---|---|
| None | 110 | 66 | 15.7 kW |
| Stacked memory twice as fast | 111 | 97 | 15.7 kW |
| Stacked memory half price | 130 | 78 | 15.7 kW |
| Compute 6x v1 instead of 3x | 196 | 116 | 17.7 kW |
| Compute 10x v1 | 281 | 167 | 23.0 kW |
| Compute 10x, 20 us delay, half memory speed | 108 | 2 | 16.9 kW |

Compute is the limit at 400. Ten times v1's compute needs far more silicon than a 150 mm2 die. The rule that half
the die must be SRAM came from v1; stacked memory now does that job, so the space can go to compute.

## Power model

GB300 board energy was measured as 200 W plus 0.117 J per GB of weights and 0.19 J per GB of history. Arithmetic
is 0.6 pJ per 16-bit operation, derived from the same paper, with 8-bit at half and 4-bit at a quarter. Links at
10 pJ/bit and all AI-1K values are assumptions.

## Not simulated

Engram table lookups, host software delays, image input, prefix caching, agent traffic, Rubin power.

## Sources

- [DeepSeek V4.1 Flash on 8 B300, vLLM vs DeepInfer](https://dev.to/kbespalov/deepseek-v41-flash-on-8xb300-vllm-vs-deepinfer-600k-tokenss-3jl9)
- [DeepSeek V4.1 Flash configuration](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash/blob/main/config.json), [technical report, September 2026](https://arxiv.org/pdf/2609.19969)
- [Accepted tokens per step, vLLM pull request 59655](https://github.com/vllm-project/vllm/pull/59655)
- [The Token-Energy Law of LLM Decode, October 2026](https://arxiv.org/pdf/2610.28576), [B300 power basis, InferenceX](https://inferencex.semianalysis.com/chips/b300)
- [vLLM on Kimi K3](https://vllm.ai/blog/2026-07-27-k3), [vLLM on Rubin](https://vllm.ai/blog/2026-12-10-kimi-k31-pro-vera-rubin)
