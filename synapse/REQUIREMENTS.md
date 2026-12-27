# Phase 0: SYNAPSE AI-1 requirements

Status: speed and cost goals agreed. Latest energy per token: `power/MX_STEP5.md`. Latest box parts, cost and paused chats: `capacity/MX_STEP6.md`. Stack cost, risks and lab plan: `lab/MX_STEP7.md`. 3D model: `model3d/`.

| Item | Requirement |
|---|---|
| Job | Running AI models. No training in version 1 |
| Target model | Kimi K3. DeepSeek-V3 is used only to check the simulator |
| Speed | 400 tokens/s per user, with speculative decoding |
| Standard test | 8K-token chats; 100K-token chats as the hard case |
| Box power | 25 kW steady, 28.5 kW burst, liquid cooled with water at 40 C or below |
| Cost | Judged by cost per token at 400 tokens/s per user, against NVIDIA Rubin |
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

## Phase 2 memory targets

From `AI1K_V2.md`, needed for a clear lead over Rubin:
- bond yield of at least 97% per layer for each 150 mm2
- stacked DRAM at $15 to $30/GB
- reads at 2 to 4 pJ/bit
