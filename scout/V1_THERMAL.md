# v1-XO heat design

From `thermal.py`, a steady 3D conduction model on the real floorplan with a sized
heatsink. `test_thermal.py` checks energy balance, a hand calculation and grid size.
This is an estimate. Nothing has been measured.

## Specification
| Item | Choice |
|---|---|
| Paste between top XO layer and lid (TIM1) | Paste, 12 mm2K/W, as standard; 0.2 mm indium solder, 3 mm2K/W, for hot rooms |
| Lid | Copper, 31 x 31 x 1.5 mm |
| Lid to heatsink (TIM2) | Good paste, 15 mm2K/W |
| Heatsink | Aluminium, 90 x 90 x 40 mm, 36 fins, 0.5 mm thick, 2 mm gaps |
| Airflow | 20 CFM (34 m3/h) at 42 Pa, ducted: 0.22 K/W |
| Fan | Choose one with margin, about 30 CFM at 77 Pa available |

## Hottest point in the memory (limit 85 C, design target 80 C)
| | 65 W | 75 W | 100 W |
|---|---|---|---|
| 35 C air, solder | 70 | 76 | 89 |
| 35 C air, polymer paste | 74 | 81 | 96 |
| 45 C air, solder | 80 | 86 | 99 |
| 45 C air, polymer paste | 84 | 91 | 106 |

The first XO layer, next to the logic die, is always the hottest memory.

## Control rules
Sustained power limit by inlet air with solder, for an 80 C peak: 35 C 83 W (capped at 75 W by the
brief), 45 C 65 W, 50 C 55 W.

- Burst to 100 W: solder only, about 30 s from a 65 W steady state at 35 C air. None at 45 C.
- Fan failure at 65 W and 35 C: about 39 s (paste) or 54 s (solder) to 85 C if cooling stops completely. The chip
  must cut power on a fan alarm, not wait for temperature.
- Spread work evenly: putting 75% of it on half the tiles adds about 4 C at 75 W.

## Assumptions to confirm
- Hybrid bond 0.6 to 2.2 mm2K/W (published); DRAM wiring about 1.4 mm2K/W added.
- 70% of XO read energy is released inside the DRAM; 2 W refresh.
- TIM values are partly assumed. With poor bonds and paste, 75 W at 35 C reaches 87 C.
- Stress is covered in `V1_STRESS.md`. It makes paste the standard TIM and solder the
  hot-room option.
- Heat into the board is ignored, which makes the results slightly pessimistic.
