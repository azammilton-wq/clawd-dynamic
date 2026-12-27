"""Gate-level energy of a tile row. Yosys maps row.v to the open ASAP7 7nm cells; iverilog runs it with a delay on every cell,
so wasted glitches are counted; energy = wire and pin charging + the library's internal energy, for every single switch.
Usage: gates.py LIB_DIR VECTORS.npz WORK_DIR"""
import gzip, os, re, subprocess, sys
import numpy as np
VDD = .7; WIRE = (.5, .5)                                                      # fF per net: fixed + per load, A (about 3 um per connection at .17 fF/um)
SLEW, LOAD = 20., 1.5                                                          # ps, fF where the library tables are read


def liberty(d, corner='TT'):
    """cell -> dict(area, leak pW, func{pin}, caps{pin}, delay ps, energy fJ per output change, seq, clock energy fJ per edge)."""
    out = {}
    for f in sorted(os.listdir(d)):
        if f'_{corner}_' not in f or '.lib' not in f: continue
        t = (gzip.open if f.endswith('gz') else open)(f'{d}/{f}', 'rt').read(); parts = re.split(r'\n\s*cell\s*\(', t)[1:]
        for p in parts:
            name = p[:p.index(')')].strip(' "'); c = dict(func={}, caps={}, delay=0., en=0., clk=0., clkpin=None); n = lambda k, s=p: float(re.search(k + r'\s*:\s*"?([-\d.eE+]+)', s).group(1))
            c['area'] = n(r'\n\s*area'); lk = [float(x) for x in re.findall(r'leakage_power\s*\(\s*\)\s*\{[^}]*?value\s*:\s*"?([-\d.eE+]+)', p)]; c['leak'] = float(np.mean(lk)) if lk else 0.; c['seq'] = bool(re.search(r'\n\s*(ff|latch)\s*\(', p))
            for q in re.split(r'\n\s*pin\s*\(', p)[1:]:
                pin = q[:q.index(')')].strip(' "'); m = re.search(r'\n\s*capacitance\s*:\s*([-\d.eE+]+)', q); dirn = re.search(r'direction\s*:\s*"?(\w+)', q).group(1)
                def table(kind):
                    v = []
                    for x in re.finditer(kind + r'\s*\([^)]*\)\s*\{(.*?)values\s*\((.*?)\)\s*;', q, re.S):
                        i1, i2 = (np.array([float(y) for y in re.search(k + r'\s*\(\s*"([^"]*)"', x.group(1)).group(1).split(',')]) if re.search(k, x.group(1)) else None for k in ('index_1', 'index_2'))
                        a = np.array([[float(z) for z in y.split(',') if z.strip()] for y in re.findall(r'"([^"]*)"', x.group(2))])
                        if i1 is None or a.size == 0: continue
                        if i2 is None or a.shape[0] == 1 and a.shape[1] == len(i1): v.append(np.interp(SLEW, i1, a.ravel())); continue
                        r = [np.interp(LOAD, i2, y) for y in a]; v.append(np.interp(SLEW, i1, r))
                    return float(np.mean(v)) if v else 0.
                if dirn == 'input':
                    c['caps'][pin] = float(m.group(1)) if m else 0.
                    if re.search(r'clock\s*:\s*"?true', q): c['clkpin'] = pin; c['clk'] = (table('rise_power') + table('fall_power'))/2
                else:
                    fn = re.search(r'\n\s*function\s*:\s*"([^"]*)"', q); c['func'][pin] = fn.group(1) if fn else '0'
                    c['delay'] = max(c['delay'], (table('cell_rise') + table('cell_fall'))/2); c['en'] = max(c['en'], (table('rise_power') + table('fall_power'))/2)
            out[name] = c
    return out


KEEP = r'^(INVx(1|2|3|4|8)|BUFx(2|3|4|8|12f)|NAND2x(p5|1|2)|NAND2xp5|NAND2xp33|NAND3xp33|NOR2x(p5|1)|NOR2xp33|NOR2xp67|NOR3xp33|AND2x2|OR2x2|AND3x1|OR3x1|XOR2x(p5|1)|XNOR2x(p5|1)|AOI21x(p5|p33|1)|OAI21x(p5|p33|1)|AO21x1|OA21x2|AOI22x(p5|p33|1)|OAI22x(p5|p33|1)|AO22x1|OA22x2|AOI211x(p5|1)|OAI211x(p5|p25)|MAJx2|MAJIxp5|TIE\w+|FAx1|HAxp5)_'


def small_lib(lib, work):
    """One library file with the common cells only; the full set makes mapping very slow."""
    os.makedirs(work, exist_ok=True); out = f'{work}/small.lib'
    if not os.path.exists(out):
        body, head = [], None
        for f in sorted(os.listdir(lib)):
            if '_TT_' not in f or '.lib' not in f: continue
            t = (gzip.open if f.endswith('gz') else open)(f'{lib}/{f}', 'rt').read()
            if 'SEQ' in f: open(f'{work}/seq.lib', 'w').write(t); continue
            i = re.search(r'\n\s*cell\s*\(', t).start(); head = head or t[:i]; p = re.split(r'(?=\n\s*cell\s*\()', t[i:])
            for x in p:
                if x.strip() and re.match(KEEP, re.search(r'cell\s*\(\s*"?(\w+)', x).group(1)): body.append(cut(x))
            for x in re.findall(r'\n\s*lu_table_template[^{]*\{[^}]*\}|\n\s*power_lut_template[^{]*\{[^}]*\}', t[:i]):
                if x not in head: head += x
        open(out, 'w').write(head + ''.join(body) + '\n}\n')
    return out, f'{work}/seq.lib'


def cut(x):                                                                    # stop at the brace that closes the cell
    d = 0
    for i, ch in enumerate(x):
        if ch == '{': d += 1
        elif ch == '}':
            d -= 1
            if d == 0: return x[:i + 1]
    return x


def synth(lib, top, params, work, period, tag, src='row.v', fa=None):
    comb, seq = small_lib(lib, work)
    s = f"read_verilog -sv {src}\n" + ''.join(f'chparam -set {k} {v} {top}\n' for k, v in params.items()) + f"""synth -flatten -top {top}\nopt -full\ndfflibmap -liberty {seq}\nopt_clean -purge
abc -liberty {comb} -script {work}/abc.scr\nopt_clean -purge\nhilomap -hicell TIEHIx1_ASAP7_75t_R H -locell TIELOx1_ASAP7_75t_R L\nrename -top {top.split()[0]}\nwrite_verilog -noattr -noexpr -nohex -nodec {work}/{tag}.v\n"""
    if fa: s = s.replace('synth -flatten -top ' + top + '\n', f'synth -flatten -top {top} -run begin:fine\nalumacc\nshare\nopt\nmaccmap -unmap\nextract_fa -fa\ntechmap -map {fa}\nsynth -flatten -top {top} -run fine:check\n')
    open(f'{work}/abc.scr', 'w').write(f'strash\nifraig\ndch -f\nmap -B 0.9 -D {period}\ntopo\nbuffer -c -N 12\nupsize -D {period}\ndnsize -D {period}\nstime -p\n')
    open(f'{work}/{tag}.ys', 'w').write(s); r = subprocess.run(['yosys', '-l', f'{work}/{tag}.log', '-q', f'{work}/{tag}.ys'], capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stderr[-1500:])
    d = re.findall(r'Delay\s*=\s*([\d.]+)', open(f'{work}/{tag}.log').read()); return float(d[-1]) if d else None


def verilog(f): return "1'b" + f if f in ('0', '1') else f.replace("'", '').replace('*', '&').replace('+', '|').replace('!', '~')


def models(cells, used, path):
    o = ['`timescale 1ps/1fs']
    for n in sorted(used):
        c = cells[n]; ins, outs = list(c['caps']), list(c['func']); o.append(f"module {n}({', '.join(['input ' + x for x in ins] + ['output ' + x for x in outs])});"); d = max(1, round(c['delay']))
        if c['seq']: o.append(f"reg q; always @(posedge {c['clkpin']}) q <= #{d} ~D; assign {outs[0]} = q;")
        else:
            for x, f in c['func'].items(): o.append(f"assign #{d} {x} = {verilog(f)};")
        o.append('endmodule')
    open(path, 'w').write('\n'.join(o))


def netlist(path):
    t = open(path).read(); inst = []
    for m in re.finditer(r'\n\s*(\w+_ASAP7_75t_\w+)\s+(\\\S+ |\w+)\s*\((.*?)\);', t, re.S):
        inst.append((m.group(1), m.group(2).strip(), {a: b.strip() for a, b in re.findall(r'\.(\w+)\(([^()]*)\)', m.group(3))}))
    return inst


def toggles(vcd, t0, t1=1e30):
    """Changes per net bit after time t0, names as in the netlist."""
    names, width, cnt, val, now, depth = {}, {}, {}, {}, 0, []
    with open(vcd) as f:
        for l in f:
            if l.startswith('$scope'): depth.append(l.split()[2])
            elif l.startswith('$upscope'): depth.pop()
            elif l.startswith('$var') and depth == ['tb', 'u']: p = l.split(); names.setdefault(p[3], []).append((p[4], p[5] if p[5] != '$end' else '')); width[p[3]] = int(p[2])
            elif l[0] == '#':
                now = int(l[1:])
                if now > t1: break
            elif l[0] in '01xz': i, v = l[1:].strip(), l[0]; (cnt.__setitem__(i, cnt.get(i, 0) + 1) if now > t0 and i in names and val.get(i) != v else None); val[i] = v
            elif l[0] == 'b':
                v, i = l[1:].split()
                if i in names:
                    v = v.rjust(width[i], v[0] if v[0] in 'xz' else '0'); o = val.get(i)
                    if o is not None and now > t0:
                        c = cnt.setdefault(i, [0]*width[i])
                        for k, (x, y) in enumerate(zip(o, v)):
                            if x != y: c[width[i] - 1 - k] += 1
                    val[i] = v
    out = {}
    for i, ns in names.items():
        for n, r in ns:
            if width[i] == 1: out[n + (f' {r}' if r else '')] = out[n + r] = out[n] = cnt.get(i, 0)
            else:
                c = cnt.get(i, [0]*width[i])
                for k in range(width[i]): out[f'{n}[{k}]'] = c[k]
    return out


def energy(cells, inst, tog, cycles, wire=WIRE, clocks=('clk', 'lclk', 'wclk')):
    """fJ per cycle by kind, area um2, leakage uW."""
    load = {}; key = lambda s: s.lstrip('\\').replace(' ', '')
    for c, _, p in inst:
        for a, b in p.items():
            if a in cells[c]['caps']: load.setdefault(key(b), []).append(cells[c]['caps'][a])
    e = dict(logic=0., registers=0., clock=0.); miss = 0
    T = {key(k): v for k, v in tog.items()}
    def charge(n): return .5*(sum(load.get(n, [])) + wire[0] + wire[1]*len(load.get(n, [])))*VDD**2
    for c, _, p in inst:
        q = cells[c]
        for o in q['func']:
            if o not in p: continue
            n = key(p[o]); k = T.get(n)
            if k is None: miss += 1; continue
            e['registers' if q['seq'] else 'logic'] += k*(charge(n) + max(0, q['en']))
        if q['seq']: e['clock'] += T.get(key(p[q['clkpin']]), 0)*max(0, q['clk'])
    for n in load:
        if n in clocks: e['clock'] += T.get(n, 0)*charge(n)*1.5                 # 1.5: buffers of the clock tree, A
    outs = {key(p[o]) for c, _, p in inst for o in cells[c]['func'] if o in p}; e['inputs'] = sum(T.get(n, 0)*charge(n) for n in load if n not in outs and n not in clocks)
    return {k: v/cycles for k, v in e.items()}, sum(cells[c]['area'] for c, _, _ in inst), sum(cells[c]['leak'] for c, _, _ in inst)*1e-6, miss


def blocks(x, n, bits):                                                        # integers with one power-of-two scale per n values
    y = x.reshape(-1, n); e = np.ceil(np.log2(np.maximum(np.abs(y).max(1), 1e-30)/(2**(bits - 1) - 1))); return np.clip(np.round(y/2**e[:, None]), -(2**(bits - 1) - 1), 2**(bits - 1) - 1).astype(int).reshape(x.shape), e.astype(int).reshape(*x.shape[:-1], -1)


VAL = np.array([0, 1, 2, 3, 4, 6, 8, 12])


def codes(w, kind, plain=False):
    """4-bit codes, their integer values, and block scales. kind: fp4, hi or lo (the two halves of an 8-bit weight)."""
    if kind == 'fp4':
        y = w.reshape(-1, 32); m = np.maximum(np.abs(y).max(1), 1e-30); e = np.ceil(np.log2(m/14)); z = y/2**e[:, None]; i = np.abs(np.abs(z)[..., None] - VAL).argmin(-1)
        return (i + 8*(z < 0)).reshape(w.shape), (VAL[i]*np.where(z < 0, -1, 1)).reshape(w.shape), e.astype(int).reshape(*w.shape[:-1], -1)
    q, e = blocks(w, 32, 8); q = q if plain else np.maximum(q, -119)      # -119..127 is what digits -7..8 and -8..7 can hold
    lo = ((q + 8) & 15) - 8; hi = (q - lo) >> 4
    if plain: lo = q & 15; hi = (q - lo) >> 4
    return (hi & 15, hi, e) if kind == 'hi' else (lo & 15, lo, e)


def run(cells, work, tag, a, w, kind, lanes, T=32, B=6, period=1000, wire=WIRE, row=0, slow=None, rtl=None):
    """Stream T tokens through B weight blocks of one matrix row with no gaps and check every total. Inputs arrive 60 ps after the clock edge.
    Returns energy per cycle (fJ) by kind, area, leakage, wrong totals, unmatched nets. rtl: simulate the source text instead (check only)."""
    n = lanes*B; qa, ea = blocks(a[:T, :n], 64, 8); c, v, ew = codes(w[row:row + 1, :n], kind); nb = lanes//32
    sh = np.array([[ea[t, i//2] + ew[0, i] for i in range(n//32)] for t in range(T)]); sh = np.clip(sh - (sh.max() - 14), 0, 14)
    want = [sum(int((qa[t, i*32:i*32 + 32]*v[0, i*32:i*32 + 32]).sum()) << int(sh[t, i]) for i in range(n//32)) for t in range(T)]
    hx = lambda xs, b: '%x' % sum((int(x) & (2**b - 1)) << (b*i) for i, x in enumerate(xs)); f = lambda k, l: open(f'{work}/{tag}_{k}.hex', 'w').write('\n'.join(l) + '\n')
    f('a', [hx(qa[t, b*lanes:(b + 1)*lanes], 8) for b in range(B) for t in range(T)]); f('w', [hx(c[0, b*lanes:(b + 1)*lanes], 4) for b in range(B)]); f('s', [hx(sh[t, b*nb:(b + 1)*nb], 4) for b in range(B) for t in range(T)])
    N = T*B; P = period; t0 = 10*P
    tb = f"""`timescale 1ps/1fs
module tb; reg clk=0, lclk=0, wclk=0, we=0, zero=0; reg [4:0] ri=0, wi=0; reg [{lanes*4 - 1}:0] wc, W[0:{B - 1}]; reg [{lanes*8 - 1}:0] a, A[0:{N - 1}]; reg [{nb*4 - 1}:0] sh, S[0:{N - 1}];
wire signed [31:0] o; integer c, t;
row u(.clk(clk), .lclk(lclk), .wclk(wclk), .wcode(wc), .mode(2'd{dict(fp4=0, hi=2, lo=1)[kind]}), .a(a), .sh(sh), .ri(ri), .wi(wi), .we(we), .zero(zero), .out(o));
initial begin $readmemh("{work}/{tag}_a.hex", A); $readmemh("{work}/{tag}_w.hex", W); $readmemh("{work}/{tag}_s.hex", S); a = A[0]; sh = S[0]; wc = W[0];
 $dumpfile("{work}/{tag}.vcd"); $dumpvars(2, tb); #{P} lclk=1; #{P} lclk=0; #{4*P}; for (c=0; c<4; c=c+1) begin #{P//4} clk=1; #{P//4} clk=0; end #{t0 - 6*P - 4*(P//4)*2 - P//2} #{P//2};
 for (c=0; c<{N}+7; c=c+1) begin                                               // token c%{T} of block c/{T} is at the inputs in cycle c
  clk=1; if (c%{T}==0 && c<={N}) wclk=1; if (c%{T}==2 && c<{N}) lclk=1;
  #60; if (c<{N}) begin a = A[c]; sh = S[c]; end ri = (c+{T}-2)%{T}; zero = (c-3)<{T}; we = c>=4 && c-4<{N}; wi = (c+{T}-4)%{T}; if (c%{T}==1) wc = W[(c/{T}+1)%{B}];
  #{P//2 - 60} clk=0; wclk=0; lclk=0; #{P - P//2}; end
 zero = 1; for (t=0; t<{T}; t=t+1) begin ri = t; #{P} clk=1; #{P} clk=0; #{3*P}; $display("R %0d", o); end $finish; end endmodule"""
    open(f'{work}/{tag}_tb.v', 'w').write(tb); src = [rtl] if rtl else [f'{work}/{tag}.v', f'{work}/{tag}_cells.v']
    if not rtl: inst = netlist(f'{work}/{tag}.v'); models(slow or cells, {i[0] for i in inst}, src[1])
    r = subprocess.run(['iverilog', '-g2012', '-o', f'{work}/{tag}.vvp', f'{work}/{tag}_tb.v', *src], capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stderr[:1500])
    o = subprocess.run(['vvp', '-n', f'{work}/{tag}.vvp'], capture_output=True, text=True).stdout; got = [int(x) if x.lstrip('-').isdigit() else None for x in re.findall(r'R (\S+)', o)]
    bad = sum(g != x for g, x in zip(got, want)) + abs(len(got) - T)
    if rtl: return bad
    e, area, leak, miss = energy(cells, inst, toggles(f'{work}/{tag}.vcd', (t0 + 1)*1000, (t0 + (N + 7)*P)*1000), N, wire); os.remove(f'{work}/{tag}.vcd')
    return e, area, leak, bad, miss


def slowest(cells, inst, n=3):
    """Longest register-to-register path (ps) with the same fixed cell delays as the simulation, by the register that ends it."""
    k = lambda s: s.lstrip('\\').replace(' ', ''); drv = {}; at = {}
    for c, i, p in inst:
        for o in cells[c]['func']:
            if o in p: drv[k(p[o])] = (c, p)
    import sys as _s; _s.setrecursionlimit(20000)
    def t(x):
        if x in at: return at[x]
        at[x] = 0.
        if x in drv:
            c, p = drv[x]; q = cells[c]; at[x] = q['delay'] if q['seq'] else q['delay'] + max([t(k(b)) for a, b in p.items() if a in q['caps']] or [0])
        return at[x]
    e = sorted(((t(k(p['D'])), k(p.get('QN', '?')), p['CLK']) for c, _, p in inst if cells[c]['seq']), reverse=True); return e
