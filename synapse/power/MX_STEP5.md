# M-X step 5: power delivery and heat

> The box now costs about $286,000 in parts because of new memory and disks. See `../capacity/MX_STEP6.md`.

Paper design from `power/`. Tags: S = published source, A = assumed, C = calculated. Nothing has been built or measured.

## Result

- **Heat is fine.** The hottest DRAM layer reaches 63 C at full steady load with 40 C water. The limit is 85 C.
- **Voltage is the tight part.** It passes with 6 mV to spare on a single start and 2 mV in the worst repeating pattern, and only
  if the rows are never more than half busy and start over 200 ns.
- **Converting 48 V to 0.7 V loses more than we had allowed.** Long chats drop 9%, from 75,361 to 68,322 tokens/s. The other
  workloads lose about 1% in speed and use about 1.3 kW more.

## Design

| Item | Value |
|---|---|
| Stack, from the bottom | glass-core base, compute die 0.1 mm, DRAM 1 0.04 mm, DRAM 2 0.3 mm, paste, copper cold plate |
| Rows | spread as four blocks per tile, one under each bank slot |
| Supply into the module | 48 V, about 20 A |
| Regulators | on the underside of the base, 48 V to 0.7 V, rated for 2,000 A per module |
| Regulator area | about 1,340 mm2 at 1.5 A per mm2 (S), below the 1,600 mm2 of compute dies above |
| Capacitors under each die | about 100 parts of 15 uF |
| Capacitors on the die | a metal sandwich layer over about 300 mm2, 17 nF per mm2 (S) |
| Hard limit on rows | at most half of the row capacity in any 100 ns, enforced in hardware |
| Starting and stopping rows | spread over 200 ns |
| Opening DRAM rows | spread over 100 ns, never all banks at once |

48 V goes through the socket because 0.7 V cannot. At 1 A per contact, 2,000 A would need about 4,000 contacts for supply and return.

## Heat

3D conduction model with the real power map. All cases use 40 C water unless stated.

| Case | Compute die | Hottest DRAM |
|---|---|---|
| Benchmark code, 749 W per module | 64 | 61 |
| Full 25 kW, 797 W | 65 | 63 |
| Burst on long chats, 850 W | 67 | 64 |
| Burst, poor bonds and paste, cold plate 30% worse | 79 | 76 |
| 998 W, the old burst figure, with the same poor parts | 86 | 82 |
| 856 W, one half of the die does 1.5 times its share | 77 | 74 |
| 856 W, 50 C water | 77 | 74 |
| 856 W, 0.8 mm bubble between compute and DRAM 1 | 73 | 65 |
| 856 W, 0.8 mm bubble between the DRAM layers | 72 | 70 |

The earlier estimate of 76 C counted the paste twice and added a 1.3x hot-spot factor. The 3D model shows hot spots of only 1 to 2 C in the
DRAM, because silicon spreads heat well at this scale. It does add the compute die's own wiring, which the old estimate missed.

- **DRAM 2 can be anything from 0.05 to 0.7 mm thick.** Temperature changes by 3 C. I chose 0.3 mm because it is easy to handle.
- **Rows can run flat out only briefly.** All rows busy adds about 3 C in 100 microseconds and 9 C in a millisecond. Held forever,
  it would reach 134 C.
- **If water stops, DRAM reaches 95 C in about 0.7 seconds.** A flow sensor must stop the rows within 0.1 seconds. Two pumps are needed.
- The regulators release about 100 W per module under the base. They need their own cooling path, which is not designed yet.

## Voltage

The rows are proven down to 0.63 V on slow silicon, so 70 mV may be lost from 0.70 V. Regulator accuracy takes 7 mV and on-chip metal 13 mV (12 of it A).
That leaves 50 mV for sudden current steps. The step is from idle, 58 A per die, to 503 A.

| Rows start over | First supply design | Final design | Final design, all rows allowed |
|---|---|---|---|
| 1 ns | 330 mV | 293 | 526 |
| 30 ns | 108 | 83 | 149 |
| 100 ns | 96 | 45 | 81 |
| **200 ns** | 87 | **44** | 79 |
| 400 ns | 59 | 41 | 74 |

The first design used 40 capacitors per die and a slower regulator, and failed. The worst repeating start-stop pattern on the final design
gives 48 mV. My solver agrees with ngspice within 0.1%.

Once starts take 100 ns or more, capacitors on the die barely matter. Trench capacitors, as used by Graphcore, would save 2 mV or less here, so I left them out.

| Weaker part | Dip, 200 ns starts |
|---|---|
| 30% fewer capacitors | 47 mV, passes |
| Regulator half as fast | 55 mV, fails |
| Wiring in the base twice as long | 59 mV, fails |
| All three | 74 mV, fails |

Fallback: raise the supply by 25 mV, which covers any one of these, and all three with 1 mV left. It costs about 1 kW on 8K chats and 6% of speed on 100K chats.

The model's history work already needs the rows half busy on average, which is exactly the hardware limit. There is no headroom there.

## DRAM supply

- Layer 2 needs 42 A at full speed. Its supply vias through layer 1 allow 51 A. The margin is 23%, below the 50% used in step 2.
- If all 640 banks opened together, a layer would draw about 460 W for 10 ns. Spread over 100 ns it draws 46 W.
- The compute die needs about 25,000 power vias taking 10 mm2. It has 129 mm2 empty.
- Power and ground need about 20,100 of the 23,700 bumps under a compute die at 130 um spacing. That leaves 3,500 for signals, so finer spacing may be needed.

## Effect on the box

| Workload | Tile plan: tok/s | Now: tok/s | J per token | kW | Tok/s per $1,000 |
|---|---|---|---|---|---|
| Benchmark code, 400 | 194,282 | 192,636 | 0.12 | 23.4 | 766 |
| Benchmark code, 800 | 182,665 | 181,126 | 0.13 | 23.3 | 720 |
| Agent code, 400 | 159,457 | 157,884 | 0.15 | 23.6 | 628 |
| Creative text, 400 | 147,885 | 146,242 | 0.16 | 23.7 | 581 |
| Agent code, 100K | 75,361 | 68,322 | 0.37 | 25.0 | 272 |

Conversion is planned at 88% including wiring in the base. Published 48 V converters reach 86% at full load and 91% at best (S).
Each 4 points change long-chat speed by about 6%. I added $150 of regulators per module (A), so the box is about $252,000 in parts.
Burst at 28.5 kW helps only long chats: 74,310 tokens/s.

288 rows per tile stays the choice. 360 rows gives 6% more on benchmark code and 4% less on long chats.

Sixty random trials with conversion between 84% and 92%, tokens/s per $1,000 of parts:

| Workload | AI-1K median | Rubin median | AI-1K ahead | Before this step |
|---|---|---|---|---|
| Benchmark code, 400 | 507 | 362 | 85% | 93% |
| Benchmark code, 800 | 417 | 147 | 97% | 98% |
| Agent code, 400 | 402 | 210 | 95% | 97% |
| Creative text, 400 | 364 | 138 | 97% | 98% |
| Agent code, 100K | 157 | 135 | 67% | 72% |

Rubin has no power limit in these trials and its cost is an estimate.

## Bond stress with the new stack

Energy pulling the bond apart, J/m2, with a limit of 1.5. DRAM 2 is 0.3 mm:

| Edge crack | 25 C | Running hot | Stored at -40 C |
|---|---|---|---|
| 0.05 mm | 0.26 | 0.16 | 0.58 |
| 0.2 mm | 0.15 | 0.09 | 0.34 |
| 0.6 mm | 0.87 | 0.54 | **1.93, fails** |

Rules: reject dies with edge cracks over 0.2 mm, and do not ship or store below -10 C (even the 0.6 mm crack then gives about 1.4, scaled from -40 C). A disc as wide as all four dies together
gives similar values (0.80 at 25 C, 1.78 at -40 C for the long crack). Silicon tension stays at or below 27 MPa against 150. Die corners are still unchecked.

## Not proven

- Supply values are lumped estimates. The base, capacitors and regulator need a field-solver model and vendor data.
- 12 mV for fine metal inside the rows is assumed.
- Paste, compute wiring and cold plate values need a test vehicle.
- The model assumes every module gets 40 C water. The box's water loop is not designed.
- Crosstalk from the supply into the DRAM sense amplifiers is not modelled.

## Files

`power/heat.py`, `power/supply.py`, `power/stress_stack.py`, `power/box.py`, `power/test_power.py`, and the matching result files.

## Sources

- [48 V to core converter, 1.5 A per mm2, 90.6% peak, 85.7% full load](https://www.opencompute.org/documents/9560-global26-paper/)
- [Trench and metal-sandwich capacitor density, TSMC](https://fuse.wikichip.org/?p=3144)
- [Graphcore's trench capacitor wafer](https://newsletter.semianalysis.com/p/graphcore-announces-worlds-first)
- [Measured cold plate](https://www.electronics-cooling.com/2026/04/high-performance-copper-tungsten-cold-plates-for-direct-to-chip-single-phase-liquid-cooling/)
- [85 C as the normal DRAM limit, stacked memory study](https://cseweb.ucsd.edu/~tullsen/tcad2019.pdf)
