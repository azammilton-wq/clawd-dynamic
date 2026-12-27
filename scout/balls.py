"""Life of the package-to-board solder balls under on/off cycles (Engelmaier form).

Constants: CALCE / University of Maryland fit for SAC305; its authors give a factor of 2
either way. Strain = distance from centre x mismatch / ball height. Python stdlib only.
"""
import math

EF, C0, C1, C2, T0 = 5.391, -.7311, -6.74e-4, 2.55e-2, 500
FIRST = (math.log(.99)/math.log(.5))**(1/6)      # 1% failures from the median, Weibull slope 6 ASSUMED
YEARS, PER_DAY = 10, 1                           # full on/off cycles
NEED = YEARS*365*PER_DAY


def life(dnp, dalpha_ppm, dT, h, Tmean, dwell=60):
    """Median cycles. dnp, h in mm; dwell in minutes."""
    g = dnp*dalpha_ppm*1e-6*dT/h
    c = C0 + C1*Tmean + C2*math.log(1 + T0/dwell)
    return .5*(g/(2*EF))**(1/c), g


# check: NASA CBGA 361, 0-100 C, 1.27 mm pitch, 0.89 mm balls, 6.8 on ~17 ppm/K: median 4,535 (tin-lead)
nasa, _ = life(9*1.27*math.sqrt(2), 10.2, 100, .89, 50, 15)
assert .5 < nasa/4535 < 2, nasa

if __name__ == "__main__":
    print(f"NASA check: model {nasa:.0f}, test 4535 cycles\nneed {NEED} full cycles ({YEARS} years, {PER_DAY} a day)")
    print("case, swing 25 C to: 60 / 80 -> strain %, median, 1% failed, 1% failed with factor-2 margin")
    for name, n, pitch, base, board in (
            ("organic base 15, 22x22 at 1.5", 22, 1.5, 15, 17), ("glass base 5, 22x22 at 1.5", 22, 1.5, 5, 17),
            ("glass base 5, 22x22 at 1.0", 22, 1.0, 5, 17), ("glass base 5, low-expansion board 12", 22, 1.5, 5, 12)):
        dnp = (n - 1)/2*pitch*math.sqrt(2); out = []
        for hot in (60, 80):
            m, g = life(dnp, board - base, hot - 25, .4, (hot + 25)/2)
            out.append(f"{g*100:.2f}% {m:7.0f} {m*FIRST:7.0f} {m*FIRST/2:7.0f} {'ok' if m*FIRST/2 >= NEED else 'FAIL'}")
        print(f"  {name:38s}", " | ".join(out))
    for w in (75, 100):
        amps = w/.75
        print(f"{w} W at 0.75 V = {amps:.0f} A; per contact with 484 contacts {amps/((484-40)/2):.2f} A, with 1024 {amps/((1024-40)/2):.2f} A")
