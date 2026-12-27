# Synapse-Core v1-XO design

First-order estimates from `v1.py` and `model.py`. No layout, timing or cycle simulation
has been run. Test model: 8B parameters at INT4.

## 1. Floorplan (149.8 mm2, 5nm)

| Block | mm2 | Share |
|---|---|---|
| Distributed SRAM, 242 MB | 75.5 | 50.4% |
| Compute arrays, 262,144 MACs | 39.3 | 26.2% |
| XO RAM interface and controllers | 8.0 | 5.3% |
| Vector units (BF16) | 7.0 | 4.7% |
| NoC, 8x8 mesh | 6.0 | 4.0% |
| Clock, power, test, margin | 6.0 | 4.0% |
| Host link, PCIe 5.0 x4 | 4.0 | 2.7% |
| Control, scout sequencer, MoE DMA | 4.0 | 2.7% |

Compute area uses 150 um2 per MAC, from NVIDIA's 5nm test chip (Keller et al., 1,024
INT4 MACs and buffers in 0.153 mm2). The SRAM figure assumes 3.2 MB/mm2. The other
blocks are allowances, not measured designs.

### Tile
64 identical tiles, each with a 64x64 array at 1.2 GHz, 3.8 MB of SRAM in 4 banks
(256 bytes per clock) and its own vertical XO port (78 GB/s). Peak is 629 TOPS at INT4
or FP4. Ternary runs on the same array; no extra speed is claimed for it.

Weights drop straight from the XO RAM into the tile below, so the NoC carries only
activations and partial sums.

### Memory
| Level | Capacity | Bandwidth |
|---|---|---|
| Array registers | inside the MAC area | per clock |
| SRAM | 242 MB: scout 175, buffers 40, recent history 27 | 19.7 TB/s |
| XO RAM, 2 layers | 7.5 GB | 5 TB/s target |

## 2. One step, 8 users with 8K context
1. The scout, held in SRAM, predicts 3 words per user.
2. The controller streams layer 1 weights (125 MB) and history (67 MB) from XO RAM.
   The next layer loads while this one computes.
3. Each weight block stays in its tile while all 32 positions (8 users x 4) pass through.
4. Partial sums cross the mesh; vector units do softmax, norms and RoPE in BF16.
5. After 32 layers, matching words are kept and the rest dropped.

One step takes about 1.6 ms and yields about 22 words (tokens).

SRAM hit rate here means the share of weight and history bytes used by compute that
needed no new XO read: 94% with 1 user, 96% with 8. It relies on word prediction. With 1
user and no prediction it is 5%.

Zero-skipping gates a MAC when either input is zero. MoE experts that are not selected
are neither read nor clocked. Neither is credited in the speed figures.

## 3. Results and cost
Run `python3 v1.py` for speed, power, temperature, cost and rule checks. It also writes
`v1.yaml`.

Unit production cost, with glass-core base and socket, is estimated at $217 to $1,240 against a limit of $1,328 (40% of the
published $3,320 H100 estimate). Bonding yield, XO price and packaging are assumptions.
Design cost is excluded: at $150M to $400M it takes about 135,000 to 4.5 million units
to stay under the limit with it included.

## 4. Open risks
1. Heat: solved on paper with 20 CFM (`V1_THERMAL.md`): 74 C memory peak at 65 W in 35 C
   air with paste, 70 C with solder. Above 45 C air the chip must run below 65 W.
2. XO RAM needs a DRAM maker as partner. No price or yield data was found.
3. The XO layers sit on top of the logic die (see `model3d/`). Power then enters the logic
   die directly from the package, but all logic heat must pass up through the XO layers.
   Neither path has been designed in detail.
4. Capacity is 7.5 GB, so larger models need more chips.
5. If compute energy, utilisation, XO bandwidth, XO energy and static power all come out
   worse together, speed at 8 users falls from about 14,000 to 6,200 tokens/s.

6. Bond peeling: an ordinary organic base would peel the XO bond. The design needs a
   glass-core base in a socket (`V1_STRESS.md`). Published glass premiums range from 1.3x to 5x
   and supply is still small. The socket clamp is not designed.

## 5. Fallback
v1-G uses GDDR7 at 512 GB/s: about 2,100 tokens/s at 8 users. It needs its own floorplan.

## 6. 3D model
`model3d/build.py` turns the floorplan into Sculta scripts and `viewer.html`. Areas match
section 1. The 35 mm package, solder balls, lid and layer thicknesses are assumptions.
Rebuild with `sculta eval --scene --out assembled.step < assembled.sculta`
(https://github.com/wrong-nebula/sculta, v0.5.1).
