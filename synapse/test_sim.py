from dataclasses import replace
from sim import *
assert abs(V3.total/671e9 - 1) < .01 and abs(V3.active/37e9 - 1) < .03          # published
assert abs(K3.total/2.78e12 - 1) < .01 and abs(K3.active/104e9 - 1) < .03
assert abs(K3.total*0 + K3.expert_total + (K3.dense_params + 2*K3.vocab*K3.h)*2 - 1560.86e9)/1560.86e9 < .01   # file size
assert K3.state/69/96 == 65536                                                 # vLLM: 64 KiB per head
for r in HELD: assert abs(1/step(*r[1:7])/r[7] - 1) < .25, r[0]                 # phase 1 rule
a = step(K3, GB300, 16, 16, 1, 8192)
assert step(K3, GB300, 16, 16, 8, 8192) > a and step(K3, replace(GB300, bw=16*T), 16, 16, 1, 8192) < a
assert step(K3, GB300, 4, 4, 1, 8192) is None                                  # K3 cannot fit on 4 chips
t, s = routing(256, 8, 16, 4000); assert 2000 < t < 2600 and 15 < s <= 16       # mean is 2,000 per rank
print('ok')
