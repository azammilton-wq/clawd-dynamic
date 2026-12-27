import numpy as np, ecc, repair as R
r = np.random.default_rng(3); d = [int(v) for v in r.integers(0, 256, 128)]; c = ecc.encode(d); assert not any(ecc.syndromes(c))
for n in (1, 2, 3): assert ecc.trial((n, 60, 3, n))[2] == [60, 0, 0]
assert ecc.trial((4, 100, 3, 4))[2][0] == 0
try:                                                             # independent library, if installed
    import reedsolo; k = reedsolo.RSCodec(8, fcr=0, generator=2, prim=0x11d); assert list(k.encode(bytes(d))) == c; print('matches reedsolo')
except ImportError: pass
assert abs(R.weak(1024, 45, 2)*2*2**33 - 2464) < 1 and abs(R.weak(16, 85, 2)/R.weak(16, 75, 2) - 10) < 1e-6
assert R.layers(0, 0, n=50)[:2] == (1., 1.) and R.layers(30, .1, n=50)[0] < .01; print('ok')
