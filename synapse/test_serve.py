from serve import *
from sim import step, H100, GB200
assert abs(V41.total/552e9 - 1) < .01 and abs(V41.active/16e9 - 1) < .05                       # published
for m, c, n, tp, b, ctx in ((V3, H100, 72, 1, 256, 2050), (K3, GB300, 16, 16, 4, 8700), (K3, GB300, 32, 4, 8, 8192)):
    assert abs(cost(m, c, n, tp, b, 1, 0, ctx, e=replace(EGPU, cap=1e9))[0]/step(m, c, n, tp, b, ctx) - 1) < .05   # same answer as the checked simulator
assert abs(sum(DS(4.72).q**i for i in range(6)) - 4.72) < 1e-6
s = serve(V41, B300, 8, 1, 512, 1024, 256, DS(3.), steps=600)
assert abs(s['prompt']/s['out'] - 4) < .5                                                       # every token in is matched by its answer
assert abs(512/s['out']/s['tpot'] - 1) < .25                                                    # Little's law
a, b = cost(V41, B300, 8, 1, 64, 6, 0, 1024), cost(V41, replace(B300, op8=B300.op8*2), 8, 1, 64, 6, 0, 1024)
assert b[0] < a[0] and cost(V41, B300, 8, 1, 256, 6, 0, 1024, e=replace(EGPU, cap=300))[2-1]/cost(V41, B300, 8, 1, 256, 6, 0, 1024, e=replace(EGPU, cap=300))[0] <= 300.01
print('ok')
