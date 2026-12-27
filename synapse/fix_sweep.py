"""What limits AI-1K at 400 and 800 tok/s per user with drafting? tok/s per $1k of parts. Rubin rack: 209 and 18."""
from k3_spec import *
def row(name, n, layers, comp, usd_layer=1., **k):
    c = module(layers, comp, link=800*G, **k); e = replace(EAI, cap=2000)
    dol = n*(4*(F.dies(150)*comp + layers*(3.75*30*usd_layer + 10))/.9**layers + 128*15.2 + 400) + (1 + n/64)*rest
    z = [best(c, n, s, KD(4.73), e) for s in (400, 800)]
    print(f'{name:44s}${dol/1e3:4.0f}k', ' | '.join(f'{x[0]:7.0f} tok/s {x[0]/dol*1e3:4.0f}/k$ {x[3]/1e3:5.1f} kW {x[3]/max(x[0], 1):.2f} J' for x in z))
row('AI-1K, compute 3x, no power cap', 32, 4, 3)
row('stacked memory 2x faster', 32, 4, 3, hot=2)
row('stacked memory half price', 32, 4, 3, .5)
for comp in (6, 10, 15, 20): row(f'compute {comp}x', 32, 4, comp)
row('compute 10x, memory 2x faster', 32, 4, 10, hot=2)
row('compute 10x, delay 20 us, memory half speed', 32, 4, 10, ovh=20*U, hot=.5)
print('compute per module at 10x:', 12.6, 'POPS 4x8-bit; Rubin 50 PFLOPS FP4 per chip')
