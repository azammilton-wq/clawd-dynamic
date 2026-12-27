# Phase 0: SYNAPSE AI-1 requirements

Status: goals agreed. Items marked **open** changed after the simulator ran and need a decision.

| Item | Requirement |
|---|---|
| Job | Running AI models. No training in version 1 |
| Target model | Kimi K3. DeepSeek-V3 is used only to check the simulator |
| Speed | At least 100 tokens/s per user, goal 200 (**open**) |
| Standard test | 8K-token chats; 100K-token chats as the hard case |
| Box power | About 10 kW, liquid cooled (**not yet checked for the larger box**) |
| Cost | 75% below NVIDIA's selling price (**open**) |
| Output | Paper design and simulations, ready for a lab to prototype |

## What Kimi K3 demands

From Moonshot's configuration file and weight index. The simulator reproduces the parameter counts.

| Item | Value | Effect on the design |
|---|---|---|
| Weights | 1.56 TB | Fast memory must hold nearly all of it |
| Parameters | 2.78T total, 104B used per token | |
| Experts | 896 per layer, 16 used per token | Even a few users touch many experts |
| Layers | 93: 69 KDA and 24 full attention | At 200 tokens/s, 54 microseconds per layer |
| State per user | 434 MB, read and rewritten every token | Needs fast memory; does not grow with chat length |
| History per user | 113 MB at 8K, 1.4 GB at 100K (8-bit) | Smaller than DeepSeek's for the same chat |
| Number formats | 4-bit experts with 8-bit activations | Matrix engine needs 4x8-bit as its main mode |

Kimi K3.1 Pro (November 2026) has the same sizes and adds sparse attention. The design should support it.

## Open decisions

1. **Speed.** AI-1K matches NVIDIA's Rubin rack on value at 200 tokens/s and leads only above that.
   Proposed: goal of 400 tokens/s per user without speculative decoding.
2. **Cost.** AI-1K needs about $292k of parts. The target of $100k to $138k cannot hold K3 in fast memory at
   the assumed stacked-DRAM price. Proposed: judge cost per token at 400 tokens/s, not price per box.
