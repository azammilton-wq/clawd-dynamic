# v1-XO thermal stress check

From `stress.py`: axisymmetric finite elements with a yielding TIM and a real crack at the
bond edge. `test_stress.py` checks it against the exact bilayer curvature (0.04%), the
edge-crack formula (0.5%) and a finer grid. Material values are typical, not measured.

## Limits used
- Silicon tension: 150 MPa. The weakest published thin-die value found was 339 MPa.
- Bond: 1.5 J/m2, a published mark for a good hybrid bond. Aim for half of that.

## Results
Worst crack energy for edge cracks of about 0.05, 0.2 and 0.6 mm, both bonds:

| Base | TIM | Silicon tension 25 C / -40 C | Bond 25 C | Bond hot | Bond -40 C |
|---|---|---|---|---|---|
| Organic, 15 ppm/K | Indium 0.2 mm | 61 / 109 MPa | 17.0 | 9.4 | 37.8 |
| Organic, 15 ppm/K | Paste | 43 / 65 | 17.5 | 9.3 | 38.9 |
| Organic, 15 ppm/K | Gold-tin | 85 / 126 | 41.8 | 20.7 | 93.1 |
| Low expansion, 8 ppm/K | Indium 0.2 mm | 41 / 56 | 2.5 | 1.6 | 6.2 |
| Low expansion, 8 ppm/K | Paste | 24 / 36 | 3.1 | 1.8 | 6.9 |
| Glass core, 5 ppm/K | Indium 0.2 mm | 23 / 57 | 0.59 | 0.42 | 2.1 |
| Glass core, 5 ppm/K | Paste | 14 / 21 | 0.70 | 0.45 | 1.6 |

- Silicon does not crack in any case.
- The package base drives the bond stress. The TIM matters little unless it is hard.
- An ordinary organic base fails. A glass-core base passes at room temperature and hot.
- At -40 C no option passes for every crack length.

## Decision
1. Glass-core base, about 5 ppm/K.
2. Paste TIM as standard (74 C at 65 W in 35 C air). Indium solder, 0.2 mm, for hot rooms.
3. No gold-tin or other hard solder.
4. Bond at least 2.5 J/m2, with edge flaws above 0.05 mm rejected at inspection.
5. Do not ship or store at -40 C. A minimum temperature still has to be set.

## Not covered
- Square-corner strain (the model is round), moisture, fatigue over many heat cycles.
- All parts are assumed stress-free at 157 C, a simplification.

## Solder balls to the circuit board
From `balls.py` (Engelmaier form, CALCE SAC305 constants, about a factor of 2 accuracy).
It predicts 6,272 cycles for a NASA test part that lasted 4,535 (tin-lead balls).
Need: 3,650 cycles, one full on/off a day for 10 years. The table gives cycles to 1%
failures, after halving for model accuracy.

| Base and board | 25 to 60 C | 25 to 80 C |
|---|---|---|
| Organic base, normal board | 9,749 | 4,632 |
| Glass base, normal board | 762 | 371 |
| Glass base, 1.0 mm pitch | 1,356 | 656 |
| Glass base, 12 ppm/K board | 1,640 | 792 |

Soldering the glass base to the board fails. A socket replaces the solder balls with
spring contacts that slide, and lets the chip be swapped on site.

Decision: 35 x 35 mm glass base in a 1.0 mm pitch socket with about 1,000 contacts. At
75 W and 0.75 V the chip draws 100 A, or 0.2 A per power contact. The clamp must press on
the lid rim, not over the memory stack. Clamp force has not been designed.

`model3d/` still shows solder balls.
