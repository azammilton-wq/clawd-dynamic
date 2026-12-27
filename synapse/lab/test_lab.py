"""Checks for step 7 cost and sample counts. python3 test_lab.py"""
from cost import *
from samples import lower, need
r = np.random.default_rng(3)
# a factory in software: build stacks one at a time and pay for every part, scrapping after each failed bond
def factory(n=400000, **k):
    p = {**PLAN, **k}; l = logic_die(p) + p['probe'] + p['prep']/PER_WAFER; d = ((p['dram'] + p['prep'])/PER_WAFER + p['probe'])/p['accept']; a = r.random(n) < p['bond']; b = r.random(n) < p['bond']
    pay = n*(l + d + p['attach'] + p['probe']) + a.sum()*(d + p['attach']); return pay/(a & b).sum() + p['final']
for k in ({}, dict(bond=.7), dict(bond=.8, dram=46e3)): assert abs(factory(**k)/stack(**k)[0] - 1) < .01, k
assert abs(sum(stack()[1].values()) - stack()[0]) < 1e-6 and stack(bond=.8)[0] > stack()[0] and abs(PER_WAFER - 143.4) < .5
# the promised confidence: a process exactly at the claimed limit passes at most 10% of the time
for t in (.75, .85): n = need(t, bad=1); assert (r.binomial(n, t, 200000) >= n - 1).mean() <= .102
assert abs(lower(28, 28) - .1**(1/28)) < 1e-6
print('lab tests passed')
