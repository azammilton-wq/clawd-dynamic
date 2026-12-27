# Scout: first-order limits study

Run `python3 test_model.py` to check the limits and `python3 model.py` for the tables.

## Idea under test
A small draft model lives in on-chip SRAM and drives the memory controller. The same
draft pass predicts the next tokens, the MoE experts and the KV-cache pages needed.

## What the model shows
- Batching shares weight reads between users but not KV reads. For an 8B INT4 model, KV
  traffic passes weight traffic at batch x context = about 122,000 tokens.
- Speculation divides both, because one sweep verifies several tokens.
- With speculation on both chips (batch 8, 8K context), the 150 mm2 GDDR7 design gets
  1.46x the tokens per joule of an H100 at 15% of its speed. Changing the energy and
  acceptance assumptions moves that between 1.03x and 1.92x.

## Limits of these numbers
- Bandwidth, compute and power ceilings only. There is no cycle, NoC or latency model.
- Energy, static power and efficiency constants are assumptions, marked in `model.py`.
- Acceptance is constant per token, which flatters long drafts.
- DRAM capacity is not enforced. Four 24 Gb GDDR7 devices hold 12 GB, so batch 32 at
  8K context (12.6 GB) and above does not fit.
- Reading 25% of the KV cache is hypothetical and changes the model's output slightly.
  A GPU could use the same trick in software.
- MoE is not modelled yet, and neither is cost.

## Prior art
- Draft predicts experts: SP-MoE (arXiv 2510.10302), MoE-SpeQ (2511.14102)
- Draft predicts KV entries: Dustin (2606.24957), Glimpse (2611.39994)
- Hardware expert prefetch: ExpertFetch (2612.27039)
- No single design combining all three turned up in two searches. That is not proof
  of novelty.

## Mistake-overlap result
Target Qwen2.5-1.5B, scout Qwen2.5-0.5B, 30 prompts of about 2,000 tokens, 443 sweeps.
The rule was committed in `overlap.py` before the run. Data: `overlap_results.jsonl`;
analysis: `overlap_analyse.py`.

- Overlap ratio at 25% of pages: 0.84, 95% CI 0.73 to 0.96. Supported, but weak
  (the bar for strong was 0.5).
- Kept tokens whose value changed: 5.3% with the scout, 25.9% with the most recent pages,
  19.2% with random pages, 2.1% with the target's own attention (not available in advance).
- With 50% of pages the scout changes 1.9% of kept tokens.
- Changes cluster on near-ties: median top-1/top-2 margin 0.3, against 3.0 elsewhere.
  Re-reading the full history on near-ties is not enough: a 0.5 threshold catches 57 of
  107 changes and rechecks 45% of sweeps. (Checked after the run, on the full-history margin.)

Limits: one small model pair, short context, no MoE experts, output quality not scored.
Code and reports show overlap; the job records do not (ratio 1.0).

Decision for v1: the full history is read by default. Scout-chosen pages are an optional
mode, because 5.3% changed tokens is too many for an exact design.
