# Phase 1: decode simulator

> Speculative decoding, live traffic and power are in `SERVING.md`. They reverse the lead at 400 tokens/s shown below.

`sim.py` works through one generation step layer by layer and waits for the busiest chip at every layer. It
covers memory traffic, arithmetic, random expert traffic, links and a fixed delay per layer. `k3_study.py`
applies it to Kimi K3 and its output is in `k3_results.txt`.

## Accuracy

Three values are fitted: matrix efficiency, how much link traffic is hidden behind other work, and delay per layer
(55 microseconds on GPUs). Three published results set them. Four others test them; the rule was 25%.

| Published result | Use | Real tok/s per user | Simulated | Error |
|---|---|---|---|---|
| DeepSeek, 72 H100 (SGLang) | Fit | 10.9 | 10.9 | 0% |
| DeepSeek, 48 GB200 (SGLang) | Fit | 9.5 | 9.5 | 0% |
| Kimi K3, 8 GB300 (vLLM) | Fit | 111 | 111 | 0% |
| Kimi K3, 16 GB300 (vLLM) | Test | 118 | 131 | +11% |
| DeepSeek, 48 GB200, 768 users per GPU | Test | 15.7 | 16.9 | +8% |
| DeepSeek profile, 128 H800 | Test | 18.2 | 18.2 | 0% |
| DeepSeek production, 144 H800 | Test | 21 | 24.7 | +18% |

Limits of this check:
- The model structure was revised twice after seeing these errors, so the test results were not fully unseen.
- Batch size for DeepSeek production (88) is inferred from its throughput and speed.
- The 768-user result is described by SGLang only as "roughly one tenth" slower.
- A Rubin result was dropped because its step includes speculative decoding, which the simulator lacks.
- Only GPUs are checked. Nothing confirms the SYNAPSE hardware inputs.

## Result 1: AI-1 as planned fails on Kimi K3

The planned 480 GB of fast memory holds about 27% of the experts. The rest come from LPDDR5X, which takes 24 of
the 26 ms per token at 16 users.

| At 100 tok/s per user, 8K chats | Users | Total tok/s |
|---|---|---|
| AI-1 as planned (16 modules, 2 DRAM layers) | 3 | 355 |
| 8 GB300 | 7 | 781 |
| AI-1K (32 modules, 4 DRAM layers, 3x compute, 4x links) | 457 | 52,609 |

## Result 2: AI-1K leads only at high speed

Tokens per second for each $1,000 of estimated parts:

| | 50 tok/s per user | 100 | 200 | 400 |
|---|---|---|---|---|
| Rubin rack | 407 | 294 | 3 | 0 |
| Rubin rack, faster software | 438 | 344 | 96 | 0 |
| AI-1K | 189 | 180 | 99 | 33 |
| AI-1K, slow case | 122 | 50 | 12 | 0 |

With 100K chats AI-1K gets 80, 80, 51 and 28; the faster Rubin gets 267, 212, 48 and 0.

One user alone: AI-1K 987 tokens/s, faster Rubin 271, both without speculative decoding. With it, NVIDIA has
measured 885 on Rubin with K3.1 Pro, so AI-1K needs its own speculative decoding to keep a clear lead.

## Result 3: delay per layer matters as much as memory

| AI-1K change | Total at 100 | Total at 200 | One user |
|---|---|---|---|
| Base, 5 microseconds per layer | 52,609 | 28,999 | 987 |
| 20 microseconds | 43,164 | 10,992 | 415 |
| 50 microseconds, like GPUs | 20,401 | 0 | 192 |
| Stacked memory at half speed | 28,313 | 7,827 | 728 |
| Links at 200 GB/s, not 800 | 50,595 | 25,711 | 986 |

K3 has 93 layers, so the chip should run a fixed schedule in hardware and avoid launching each layer from software.

## Not proven

- 5 microseconds per layer, 20 TB/s per module and 3.75 GB per DRAM layer are assumptions.
- Three times the compute does not fit the current 150 mm2 die with half its area as SRAM.
- Four DRAM layers have not been checked for heat or stress. Synapse-Core v1 covered two.
- Power is not simulated. Prefill (reading the prompt) and speculative decoding are not simulated.
- Rubin's cost and its 8-bit and 16-bit compute rates are assumed.

## Sources

- [Kimi K3 configuration](https://huggingface.co/moonshotai/Kimi-K3/blob/main/config.json), [DeepSeek-V3 configuration](https://huggingface.co/deepseek-ai/DeepSeek-V3/blob/main/config.json)
- [vLLM on Kimi K3, July 2026](https://vllm.ai/blog/2026-07-27-k3), [vLLM on K3.1 Pro and Rubin, December 2026](https://vllm.ai/blog/2026-12-10-kimi-k31-pro-vera-rubin)
- [NVIDIA and vLLM decode kernel, October 2026, secondary report](https://aicoder.com/news/news-20261018-nvidia-vllm-kimi-k3-gb300-nvl72-cute-dsl-megakernel-842-tok-s)
- [SGLang on H100, May 2025](https://www.lmsys.org/blog/2025-05-05-large-scale-ep/), [SGLang on GB200, September 2025](https://www.lmsys.org/blog/2025-09-25-gb200-part-2/)
- [DeepSeek production figures, 2025](https://github.com/deepseek-ai/open-infra-index/blob/main/202502OpenSourceWeek/day_6_one_more_thing_deepseekV3R1_inference_system_overview.md), [DeepSeek profile](https://github.com/deepseek-ai/profile-data), [FlashMLA](https://github.com/deepseek-ai/FlashMLA)
