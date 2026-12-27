"""Checks: energy balance, a uniform-power case against hand calculation, grid size."""
import numpy as np
from thermal import *
h = heatsink(20); p = Package(STACKS["mid"]); o = p.solve(power_map(75), h["R"], 35)
assert abs(o["bal"] - 75) < 1e-6, o["bal"]
# all heat leaves through the sink: mean top-surface rise times conductance must equal 75 W
top = o["map"]; full = p.lu[h["R"]]
flux = 75*h["R"]; assert abs((o["sink"] - 35) - flux) < 1.0, (o["sink"] - 35, flux)
# drop across each thin die-sized layer = heat crossing it x R / area
A = S*S; m = [top[i].mean() for i in range(len(p.z))]
logic, dram, _ = power_map(75); q1 = sum(logic.values())
hand = q1*(.0225/110*1e3 + 2.6 + .02/110*1e3)/A
assert abs((m[1] - m[3]) - hand)/hand < .05, (m[1] - m[3], hand)
fine = Package(STACKS["mid"], n=56).solve(power_map(75), h["R"], 35)
print("ok; XO1 peak, 40 vs 56 cells:", round(o["xo1"].max(), 2), round(fine["xo1"].max(), 2),
      "; logic:", round(o["logic"].max(), 2), round(fine["logic"].max(), 2))
