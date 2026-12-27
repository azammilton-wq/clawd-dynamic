"""Effect of M-X step 2 on AI-1K v2 with Kimi K3 at 400 tok/s per user."""
import os, sys; os.chdir('..'); sys.path.insert(0, '.')
from ai1k_check import *
for lab, pj, by in (('before M-X: 3 pJ/bit, 90% bonds', 3., .90), ('M-X plan: 1.5 pJ/bit, 90% bonds', 1.5, .90), ('M-X plan: 1.5 pJ/bit, 97% bonds', 1.5, .97)):
    for s, d, t in ((400, KD(4.73), 'code 400'), (800, KD(4.73), 'code 800'), (400, KD(2.61), 'creative 400')):
        x = result(400, 24, 2, 1.5, s, d, hotj=pj*8e-12); p = price(400, 24, 2, by=by); print(f'{lab:36s} {t:13s} {x[0]:6.0f} tok/s {x[3]/1e3:4.1f} kW, ${p/1e3:.0f}k, {x[0]/p*1e3:.0f}/k$ (Rubin {rub(s, d):.0f})')
