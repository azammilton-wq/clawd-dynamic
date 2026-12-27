"""Gate-level energy of the row on real weights and signals. Writes gates.json. Run: ASAP7=<folder> python measure.py
ASAP7 holds the ASAP7 RVT liberty files (TT and SS, NLDM) and the adder map cells_adders_R.v, from The-OpenROAD-Project. vec.npz holds
activations (512 tokens) and weights (256 rows) of three Qwen2.5-0.5B layers, keys <layer>.a and <layer>.w."""
import json, shutil, sys
from gates import *
from concurrent.futures import ThreadPoolExecutor
D = os.path.dirname(os.path.abspath(__file__)); A = os.environ.get('ASAP7', ''); W = os.environ.get('WORK', '/tmp/tilework'); L = 64
G = ['model.layers.5.mlp.gate_proj', 'model.layers.16.mlp.down_proj', 'model.layers.10.self_attn.q_proj']

if __name__ == '__main__':
    c, ss = liberty(A), liberty(A, 'SS'); z = np.load(os.environ['VEC']); small_lib(A, W); synth(A, 'row', dict(LANES=L), W, 300, 'm', src=D + '/row.v', fa=A + '/cells_adders_R.v'); net = netlist(W + '/m.v')

    def one(j):
        i, g, k, T, row, slow, wire = j; t = f'm{i}'; shutil.copy(W + '/m.v', f'{W}/{t}.v')
        e, a, l, bad, miss = run(c, W, t, z[g + '.a'], z[g + '.w'], k, L, T=T, B=4, row=row, slow=ss if slow else None, wire=(wire, wire)); return j, sum(e.values())/L, bad + miss
    J = [(g, k, T, r, 0, .5) for g in G for k in ('fp4', 'hi', 'lo') for T in (32, 8) for r in (0, 7)] + [(g, k, 32, 0, 1, .5) for g in G for k in ('fp4', 'hi', 'lo')] + [(G[0], k, T, 0, 0, 1.) for k in ('fp4', 'hi', 'lo') for T in (32, 8)]
    with ThreadPoolExecutor(4) as p: R = list(p.map(one, [(i, *j) for i, j in enumerate(J)]))
    assert all(r[2] == 0 for r in R), [r for r in R if r[2]]
    m = lambda k, T, w: float(np.mean([e for j, e, _ in R if j[2] == k and j[3] == T and not j[5] and j[6] == w])); o = {}
    for w, n in ((.5, 'plan'), (1., 'wires x2')):
        o[n] = {k: dict(mac=(m(k, 32, w)*32 - m(k, 8, w)*8)/24, load=(m(k, 8, w) - m(k, 32, w))/(1/8 - 1/32)) for k in ('fp4', 'hi', 'lo')}
    o.update(area=sum(c[x[0]]['area'] for x in net)/L, leak_nW=sum(c[x[0]]['leak'] for x in net)*1e-3/L, slow_ps=slowest(ss, net)[0][0], typical_ps=slowest(c, net)[0][0], runs=len(R), wrong=0)
    json.dump(o, open(D + '/gates.json', 'w'), indent=1); print(json.dumps(o, indent=1))
