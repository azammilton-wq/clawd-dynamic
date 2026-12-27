"""Drives the test chip only through its serial pins, as a lab would, and compares every total with sums done in Python.
python3 test_tc1.py [rows] [plain rows]. Uses random and extreme numbers. Needs iverilog and yosys."""
import os, re, subprocess, sys, tempfile
import numpy as np
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D + '/../tile')
from gates import blocks, codes
T, B, L = 32, 4, 64


def vectors(rows, kind, seed):
    r = np.random.default_rng(seed); n = L*B; a = r.standard_t(3, (T, n)); a[3], a[4] = 9, -9; w = np.clip(r.standard_t(3, (rows, n)), -31, 31); w[0, ::32] = -31.7
    qa, ea = blocks(a, 64, 8); c, v, ew = codes(w, kind); v = v.reshape(rows, n); c = c.reshape(rows, n)
    sh = np.array([[ea[t, i//2] + ew.reshape(rows, -1)[0, i] for i in range(n//32)] for t in range(T)]); sh = np.clip(sh - (sh.max() - 14), 0, 14)          # one scale set, shared by all rows
    want = [[sum(int((qa[t, i*32:i*32 + 32]*v[k, i*32:i*32 + 32]).sum()) << int(sh[t, i]) for i in range(n//32)) for t in range(T)] for k in range(rows)]
    hx = lambda xs, b: sum((int(x) & (2**b - 1)) << (b*i) for i, x in enumerate(xs)); f = []
    for b in range(B):
        for t in range(T):
            z = hx(qa[t, b*L:(b + 1)*L], 8); e = b*T + t; f += [(1, e << 4 | p, z >> 32*p & 0xffffffff) for p in range(16)] + [(3, e, hx(sh[t, 2*b:2*b + 2], 4))]
        for k in range(rows): z = hx(c[k, b*L:(b + 1)*L], 4); f += [(2, k << 5 | b << 3 | p, z >> 32*p & 0xffffffff) for p in range(8)]
    return f, want


def lab(rows, plain, kind, passes=5, gap=0, off=(), fault=None, seed=1):
    """Returns wrong totals, bad passes per row, passes done."""
    n = rows + plain; f, want = vectors(n, kind, seed); on = sum(1 << i for i in range(n) if i not in off); f += [(4, 0, gap << 24 | dict(fp4=0, hi=2, lo=1)[kind] << 16 | passes), (5, 0, on), (6, 0, 0)]
    word = lambda o, a, d: f'{o << 44 | a << 32 | d:012x}'; rd = [(7, k << 5 | t, 0) for k in range(n) for t in range(T)] + [(8, k, 0) for k in range(n)] + [(9, 0, 0), (0, 0, 0)]
    with tempfile.TemporaryDirectory() as W:
        open(W + '/f.hex', 'w').write('\n'.join(word(*x) for x in f + rd)); hit = f'initial begin wait (u.busy); #{fault[1]}; force u.x[{fault[0]}].u.s4[7] = ~u.x[{fault[0]}].u.f[7]; #1000; release u.x[{fault[0]}].u.s4[7]; end' if fault else ''
        open(W + '/tb.v', 'w').write(f"""`timescale 1ps/1ps
module tb; reg clk=0, fast=1, rst=0, sck=0, sin=0, sen=0; wire so, busy; reg [47:0] F[0:{len(f + rd) - 1}], q; integer i, j; always #500 if (fast | clk) clk = ~clk;
tc1 #(.ROWS({rows}), .PLAIN({plain})) u(.clk(clk), .rst(rst), .sck(sck), .sin(sin), .sen(sen), .sout(so), .busy(busy)); {hit}
initial begin $readmemh("{W}/f.hex", F); #1100 rst = 1; #2100 rst = 0; #2000 fast = 0; for (i=0; i<{len(f + rd)}; i=i+1) begin sen = 1;
 for (j=47; j>=0; j=j-1) begin sin = F[i][j]; q[j] = so; #500 sck = 1; #500 sck = 0; end sen = 0; if (i > {len(f)}) $display("R %h", q[47:16]);
 // a total is read two steps after its address is set, so hold the frame for a moment
 if (i == {len(f) - 1}) fast = 1; if (i >= {len(f)}) begin fast = 1; #6000; fast = 0; end #5000 sck = 1; #5000 sck = 0; if (i == {len(f) - 1}) begin #20000 wait (!busy); #20000 fast = 0; if ({' | '.join(f'(^u.x[{k}].m === 1\'bx)' for k in range(n) if k not in off)}) $display("R x"); end
 end $finish; end endmodule""")
        r = subprocess.run(['iverilog', '-g2012', '-o', W + '/t', W + '/tb.v', D + '/tc1.v', D + '/../tile/row.v'], capture_output=True, text=True); assert r.returncode == 0, r.stderr[:1500]
        o = re.findall(r'R (\w+)', subprocess.run(['vvp', '-n', W + '/t'], capture_output=True, text=True).stdout)
    s = lambda x: None if 'x' in x or 'z' in x else (int(x, 16) ^ 1 << 31) - (1 << 31); got = [s(x) for x in o]; assert len(got) == n*T + n + 1, len(got); tot = [got[k*T:k*T + T] for k in range(n)]
    return sum(tot[k][t] != want[k][t] for k in range(n) if k not in off for t in range(T)), got[n*T:n*T + n], got[-1], tot, want


def case(k):
    n, a = k; w, bad, done, *_ = lab(**a); return n, w, bad, done


if __name__ == '__main__':
    from concurrent.futures import ThreadPoolExecutor
    J = [('4-bit weights', dict(rows=2, plain=1, kind='fp4')), ('8-bit, high half', dict(rows=2, plain=0, kind='hi', seed=2)), ('8-bit, low half', dict(rows=2, plain=0, kind='lo', seed=3)), ('one pass', dict(rows=1, plain=1, kind='fp4', passes=1, seed=4)),
         ('rest of 37 between bursts', dict(rows=2, plain=1, kind='fp4', gap=37, seed=5)), ('longest rest', dict(rows=1, plain=0, kind='fp4', gap=255, passes=3, seed=6)), ('40 passes', dict(rows=2, plain=1, kind='fp4', passes=40, seed=7)), ('row 1 off', dict(rows=3, plain=0, kind='fp4', off=(1,), seed=8))]
    F = [(f'fault at {t} ps', dict(rows=2, plain=0, kind='fp4', passes=20, fault=(1, t), seed=9)) for t in range(150000, 1900000, 131300)]
    with ThreadPoolExecutor(4) as p: R = list(p.map(case, J + F))
    for r in R[:len(J)]: print(r); assert r[1] == 0 and not any(b for b in r[2] if b), r
    assert [r[3] for r in R[:len(J)]] == [a['passes'] if 'passes' in a else 5 for _, a in J]
    f = R[len(J):]; hit = sum(r[2][1] > 0 for r in f); print(f'one short fault in row 1: seen in {hit} of {len(f)}, row 0 blamed {sum(r[2][0] > 0 for r in f)} times'); assert hit == len(f) and all(r[2][0] == 0 for r in f)
    print('test chip tests passed')
