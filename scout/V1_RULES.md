# Synapse-Core v1 rules

## Changed from the original brief
- XO RAM (DRAM bonded on the logic die) is allowed, up to 2 layers.
- The 150 mm2 cap applies to the logic die. XO layers are extra silicon, so their area
  and cost are always reported and count towards the cost target.

## Unchanged
- Logic die at most 150 mm2, with at least 50% SRAM
- At most 75 W, now including XO RAM
- 1.0 to 1.5 GHz; INT4, FP4 and ternary compute; no HBM and no interposer
- At least 60% lower production cost than an HBM GPU

## Two designs
| | v1-XO (main) | v1-G (fallback) |
|---|---|---|
| Memory | 2 XO layers, 5 TB/s target | GDDR7, 512 GB/s |
| Capacity | 7.5 to 11 GB (estimate) | 12 GB |

Switch to v1-G if any of these holds:
1. The thermal estimate puts the DRAM above 85 C at full load.
2. The cost estimate, including XO layers and bonding yield, misses the 60% target.
3. An 8B INT4 model with 8 users at 8K context (6.1 GB) does not fit.

XO capacity, bandwidth and energy are targets, not measurements of a real part.
