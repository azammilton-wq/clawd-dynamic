import stack as S, math
assert abs(S.link(1, rdrv=1e4)[1]/(1e4*111e-15*math.log(2)*1e9) - 1) < .15       # delay of a slow driver against 0.69 RC
assert S.link(2, rate=1.6, weak=24.)[0] < S.link(2)[0]                            # a very weak driver must close the eye
assert S.voids(0, 50)[:2] == (1., 1.) and S.voids(200, 5)[0] < .5
y = S.voids(.1, 1500, 1e-3)[1]; assert y > .9                                     # tiny voids rarely touch a bond field
assert S.vias(2, 10.)[3] < 392 < S.vias(1, 10.)[3]; print("ok")
