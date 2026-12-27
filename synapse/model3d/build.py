"""Writes the SYNAPSE 3D models as Sculta scripts and part notes, then exports them.
python3 build.py [path to the sculta program]  -> *.sculta, *.glb, parts.json
Widths are true. Thin layers are drawn thicker; the note on each part gives the real thickness.
Status: calc = size comes from our calculations, place = we need it but its size or position is assumed, open = not designed yet."""
import json, math, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, HERE + '/../tile'); sys.path.insert(0, HERE + '/../mx')
SCULTA = sys.argv[1] if len(sys.argv) > 1 else '/home/user/wrong-nebula/sculta/target/release/sculta'
from lab_parts import bond_scene, chip_scene
AREA = {'compute': 146.2, 'sram': 27, 'vector': 21, 'net': 21, 'memif': 16, 'links': 11, 'ctl': 9, 'clk': 20}     # mm2 per die, tile.area()
C = dict(rows=(.95, .45, .10), sram=(.16, .42, .86), vector=(.10, .66, .45), net=(.95, .78, .15), memif=(.60, .28, .80), links=(.86, .16, .30), ctl=(.15, .70, .78), clk=(.58, .60, .64),
         si=(.23, .24, .28), cu=(.80, .45, .25), glass=(.45, .70, .72), pcb=(.05, .32, .20), steel=(.70, .72, .76), d1=(.40, .22, .62), d2=(.62, .42, .84), spare=(.96, .80, .92), dark=(.12, .12, .14), blue=(.15, .45, .85), red=(.80, .20, .18), paste=(.86, .86, .80))
f4 = lambda t: tuple(round(float(v), 4) for v in t)


class Scene:
    def __init__(s, key, title, caption, unit, layers, start): s.o = [f'units("{unit}")']; s.m = dict(title=title, caption=caption, mm=1 if unit == 'mm' else 1e-3, layers=layers, start=start, parts={}); s.key = key; s.b = {}

    def add(s, name, layer, title, detail, status, col, boxes=None, cyls=None, cut='', metal=.1, rough=.5):
        """boxes: (x, y, z bottom, w, d, h) with one common size per call; cyls: (x, y, z bottom, r, h)."""
        assert layer in dict((l[0], 1) for l in s.m['layers']), layer
        P = boxes or cyls; sizes = {}
        for p in P: sizes.setdefault(f4(p[3:]), []).append((p[0], p[1], p[2] + p[-1]/2))
        n = 0
        for q, at in sizes.items():
            for i in range(0, len(at), 500):
                nm = f'{name}_{n}'; n += 1; pos = [f4(a) for a in at[i:i+500]]; pos = pos[0] if len(pos) == 1 else pos
                e = f'box({q[0]}, {q[1]}, {q[2]}, at={pos})' if boxes else f'cyl({q[0]}, {q[1]}, segs={6 if len(at) > 40 else 40}, at={pos})'
                s.o.append(f'{nm} = {e}{cut} | mat("{nm}", color={col}, metallic={metal}, roughness={rough})'); s.m['parts'][nm] = dict(t=title, d=detail, s=status, l=layer)
        if boxes: s.b.setdefault(layer, []).extend((name, *f4(p)) for p in boxes)

    def clash(s, layer, skip=()):
        """Overlapping boxes in one layer."""
        b = [p for p in s.b[layer] if p[0] not in skip]; e = 1e-3; bad = []
        for i, p in enumerate(b):
            for q in b[i+1:]:
                if all(abs(p[k] - q[k]) < (p[k+3] + q[k+3])/2 - e for k in (1, 2)) and p[3] < q[3] + q[6] - e and q[3] < p[3] + p[6] - e: bad.append((p[0], q[0]))
        return bad

    def save(s):
        open(f'{HERE}/{s.key}.sculta', 'w').write('\n'.join(s.o) + '\n')
        r = subprocess.run([SCULTA, 'eval', '--scene', '--out', f'{HERE}/{s.key}.glb'], stdin=open(f'{HERE}/{s.key}.sculta'), capture_output=True, text=True); assert r.returncode == 0, (r.stdout + r.stderr)[-1500:]; s.m['bytes'] = os.path.getsize(f'{HERE}/{s.key}.glb'); return s.m


# ---- floor plan of one compute tile, mm. Four bank slots of 1.0 x 0.625, each with a block of rows; the rest fills the strips between the blocks.
TX, TY, SX, SY = 2., 1.25, 1., .625
k = (AREA['compute']/400)**.5; RW, RH = SX*k, SY*k
rest = [(n, AREA[n]/160) for n in AREA if n != 'compute']; W = sum(a for _, a in rest)/(4*SY); assert W < SX - RW


def tile():
    """name -> rectangles (x centre, y centre, w, d) from the tile corner."""
    r = {'rows': [((i + .5)*SX - (W + .02)/2, (j + .5)*SY, RW, RH) for i in range(2) for j in range(2)]}; y, slot = 0., 0
    for n, a in rest:
        h = a/W
        while h > 1e-9:
            t = min(h, SY - y); i, j = divmod(slot, 2); r.setdefault(n, []).append(((i + 1)*SX - W/2 - .01, j*SY + y + t/2, W, t)); y += t; h -= t
            if y > SY - 1e-9: y, slot = 0., slot + 1
    return r


T = tile()
for n, v in T.items(): assert abs(sum(w*d for *_, w, d in v)*160 - AREA['compute' if n == 'rows' else n]) < .01, n
NOTE = dict(rows=('Compute rows', '146 mm² per die in 7 nm class logic. 288 rows of 64 multipliers in each tile, measured at gate level.'), sram=('Working memory', '27 mm², 64 MB per die. The size is still a judgement.'), vector=('Vector units', '21 mm². Softmax, norms and position maths.'),
            net=('On-chip network', '21 mm². Joins the 160 tiles.'), memif=('Memory interface', '16 mm². Talks to the two DRAM layers above.'), links=('Die and module links', '11 mm². To the other dies and the link chiplets.'), ctl=('Control', '9 mm². Sequencer, expert routing and start signals.'), clk=('Clock, power, test', '20 mm².'))
AR = ' Area is ours; its exact place in the tile is assumed.'


# ---- 1. one compute tile, um
def tile_scene():
    s = Scene('tile', 'Compute tile', 'One of 15,360 tiles, 2.0 x 1.25 mm, with its share of both DRAM layers. Heights are exaggerated.', 'um', [['si', 'Compute die', 0, 0], ['d1', 'DRAM layer 1', 190, 560], ['d2', 'DRAM layer 2', 330, 1020]], .8)
    c = lambda x, y: (x*1e3 - 1000, y*1e3 - 625)
    s.add('silicon', 'si', 'Compute die, one tile', '2,000 x 1,250 µm of a 20 x 20 mm die. Really 0.1 mm thick. About a third is empty and carries power wiring.', 'calc', C['si'], [(0, 0, 0, 2000, 1250, 90)], metal=.3)
    for n, v in T.items():
        if n == 'rows':
            pr, pl = RH*1e3/72, RW*1e3/8
            for b, (x, y, *_ ) in enumerate(v):
                X, Y = c(x, y); s.add(f'rows{b}', 'si', 'Compute rows', '72 of the tile\'s 288 rows. Each stripe is one row, cut into eight groups of eight multipliers. A row holds its weights still while up to 32 tokens pass through. 1.0 GHz at 0.7 V.', 'calc', C['rows'], [(X + (g - 3.5)*pl, Y + (r - 35.5)*pr, 90, pl - 8, pr*.72, 40) for r in range(72) for g in range(8)])
        else: s.add(n, 'si', NOTE[n][0], NOTE[n][1].replace(' mm²', ' mm² per die', 1) + AR, 'place', C[n], [(*c(x, y), 90, w*1e3 - 6, d*1e3 - 6, 34) for x, y, w, d in v])
    for L, col, th, tr in (('d1', C['d1'], 60, '0.04 mm'), ('d2', C['d2'], 100, '0.3 mm')):
        nm = 'DRAM layer ' + L[1]; s.add(L + '_die', L, nm, f'Really {tr} thick. Faces down onto the bonds; its banks are drawn on top so you can see them.', 'calc', tuple(v*.55 for v in col), [(0, 0, 0, 2000, 1250, th)], metal=.3)
        q = 511/13; s.add(L + '_cells', L, f'{nm}: memory banks', 'Four banks over each tile, 935 x 511 µm and 16 MiB each. Every bank is cut into 13 blocks of rows, with sense amplifiers between them.', 'calc', col, [(*c((i + .5)*SX, (j + .5)*SY - .035 + (b - 6)*q/1e3), th, 935, q*.72, 24) for i in range(2) for j in range(2) for b in range(13)])
        s.add(L + '_vias', L, f'{nm}: vertical wires', ('184 signal and 12 power vias per bank, 5 µm copper at 9 µm spacing. They carry layer 2\'s data through layer 1. Drawn taller than they are.' if L == 'd1' else 'Same mask as layer 1, so the vias exist here too, but nothing uses them. They still make its bonds line up with layer 1.'), 'calc', C['cu'],
              cyls=[(*c((i + .5)*SX + (a - 13.5)*.009, (j + 1)*SY - .036 + (b - 3)*.009), -60 if L == 'd1' else -10, 2.5, th + (130 if L == 'd1' else 50)) for i in range(2) for j in range(2) for a in range(28) for b in range(7)], metal=.9, rough=.3)
    assert not s.clash('si'), s.clash('si')[:3]; return s


# ---- 2. one die stack, mm
def stack_scene():
    s = Scene('stack', 'M-X stack', 'One compute die under two custom DRAM layers, 20 x 20 mm. Heights are exaggerated.', 'mm', [['die', 'Compute die', 0, 0], ['d1', 'DRAM layer 1', 1., 7.5], ['d2', 'DRAM layer 2', 1.8, 14], ['tim', 'Paste', 2.7, 19.5], ['cp', 'Cold plate', 2.95, 23]], .85)
    s.add('die', 'die', 'Compute die', '20 x 20 mm, 7 nm class, 160 tiles. Really 0.1 mm thick. At the full 25 kW it runs at 65 C with 40 C water.', 'calc', C['si'], [(0, 0, 0, 20, 20, .6)], metal=.3)
    for n, v in T.items(): s.add(n, 'die', *((NOTE[n][0], NOTE[n][1] + ('' if n == 'rows' else AR))), 'calc' if n == 'rows' else 'place', C[n], [(i*TX + x - 10, j*TY + y - 10, .6, w - .03, d - .03, .16) for i in range(10) for j in range(16) for x, y, w, d in v])
    spare = {round((i + .5)*640/43) for i in range(43)}; assert len(spare) == 43
    for L, col, th, tr, x in (('d1', C['d1'], .4, '0.04 mm', 'Its vias carry layer 2\'s wires down to the compute die.'), ('d2', C['d2'], .6, '0.3 mm', 'The hottest DRAM point is 63 C at full load. The limit is 85 C.')):
        nm = 'DRAM layer ' + L[1]; s.add(L + '_die', L, nm, f'20 x 20 mm, 10.7 GB, really {tr} thick. {x}', 'calc', tuple(v*.5 for v in col), [(0, 0, 0, 20, 20, th)], metal=.3)
        at = [((i + .5)*SX - 10, (j + .5)*SY - 10, th, .935, .511, .12) for i in range(20) for j in range(32)]; s.add(L + '_banks', L, f'{nm}: banks', '597 working banks of 16 MiB, each with its own wires straight down. Drawn on top so you can see them; they really face down.', 'calc', col, [p for i, p in enumerate(at) if i not in spare])
        s.add(L + '_spare', L, f'{nm}: spare banks', '43 of the 640 banks are spares. One replaces a bank whose bonds are bad. Which positions are spare is only an example here.', 'place', C['spare'], [p for i, p in enumerate(at) if i in spare])
    s.add('paste', 'tim', 'Thermal paste', 'Between DRAM 2 and the cold plate, 12 mm²K/W in the plan. Its value needs a test part.', 'place', C['paste'], [(0, 0, 0, 20, 20, .15)], rough=.9)
    s.add('plate', 'cp', 'Copper cold plate, cut to one die', '3 mm of copper with 40 C water in it. We use a published 0.43 K per W/cm² from chip to water. If the water stops, DRAM reaches 95 C in about 0.7 seconds.', 'place', C['cu'], [(0, 0, 0, 20, 20, 1.)], metal=.8, rough=.35)
    s.add('fins', 'cp', 'Water channels', 'Water flows between the fins. Fin size is only an example.', 'place', C['cu'], [((i - 19.5)*.5, 0, 1., .2, 20, 1.6) for i in range(40)], metal=.8, rough=.35)
    return s


# ---- 3. one module, mm
GAP, REG, CAP = 2., 9.15, (1.3, .8); D = 20 + GAP; BX, BY = 80., 64.          # A: 2 mm between dies; 16 regulators of 9.15 mm (1,340 mm2); 0402 capacitors with clearance
dies = [(x*D/2, y*D/2) for x in (-1, 1) for y in (-1, 1)]


def caps(gap=GAP):
    """Places for capacitors of 1.0 x 0.5 mm in the strips between and around one die's four regulators. gap: mm between dies."""
    d = 20 + gap; mid = 1.7; e = (d - 2*REG - mid)/2; o = []; w, t = CAP; n = int(d/w + 1e-9)
    for a in range(n):
        p = (a - (n - 1)/2)*w
        for q in (-.4, .4):
            o.append((q, p, 0))
            if abs(p) > .8 + w/2: o.append((p, q, 1))
        if e >= t - 1e-9:
            for q in (-1, 1):
                o.append((q*(d/2 - e/2), p, 0))
                if abs(p) < d/2 - e - w/2: o.append((p, q*(d/2 - e/2), 1))
    return o


def cap_boxes(z, h, cx, cy): p = caps()[:100]; return [(cx + x, cy + y, z, *((1., .5) if r else (.5, 1.)), h) for x, y, r in p]


assert len(caps()) >= 100 > len(caps(1.)), (len(caps()), len(caps(1.)))
regs = [(x + i*(REG + 1.7)/2, y + j*(REG + 1.7)/2) for x, y in dies for i in (-1, 1) for j in (-1, 1)]


def module_scene():
    s = Scene('module', 'XPU module', 'One of 24 modules: four stacks on a glass-core base, 80 GB of fast memory. Heights are exaggerated.', 'mm', [['low', 'Lower cooling', -7, -26], ['reg', 'Regulators', -2.6, -14], ['base', 'Glass-core base', 0, 0], ['die', 'Compute dies', 1.6, 11], ['d1', 'DRAM layer 1', 2.4, 19], ['d2', 'DRAM layer 2', 3., 26], ['cp', 'Cold plate', 4.2, 48]], .85)
    s.add('low', 'low', 'Cooling for the regulators', 'About 100 W per module comes off the regulators under the base. How to remove it is not designed yet. This plate marks the space.', 'open', C['cu'], [(0, 0, 0, 46, 46, 3)], metal=.8, rough=.4)
    s.add('reg', 'reg', 'Voltage regulators', '48 V in, 0.7 V out, rated for 2,000 A per module. About 1,340 mm² in total, drawn as 16 blocks. 88% efficient in the plan.', 'calc', C['dark'], [(x, y, 0, REG, REG, 2.4) for x, y in regs])
    s.add('caps', 'reg', 'Capacitors', '100 of 15 µF under each die. Drawing them showed that the dies must sit at least 2 mm apart: at 1 mm only 60 fit between the regulators in this layout.', 'calc', (.82, .66, .42), [p for x, y in dies for p in cap_boxes(1.6, .8, x, y)])
    s.add('base', 'base', 'Glass-core base', 'Carries the dies and brings power up from below. 80 x 64 mm is my assumption; it has room for the socket contacts around the edge.', 'place', C['glass'], [(0, 0, 0, BX, BY, 1.4)], rough=.25)
    n = [(x, y) for x in range(-38, 39) for y in range(-30, 31) if (abs(x) > 24 or abs(y) > 24) and x % 2 == 0 and y % 2 == 0]
    s.add('pads', 'base', 'Socket contacts', '48 V at about 20 A, 96 link lanes and the host connection enter here. 0.7 V cannot use the socket: 2,000 A would need about 4,000 contacts. The pattern is an example.', 'place', (.92, .76, .30), cyls=[(x, y, -.25, .4, .25) for x, y in n], metal=.9, rough=.3)
    s.add('die', 'die', 'Compute dies', 'Four dies, 20 x 20 mm each, 640 tiles together. 23.6 POPS per module.', 'calc', C['si'], [(x, y, 0, 20, 20, .5) for x, y in dies], metal=.3)
    s.add('rows', 'die', 'Compute tiles', '160 per die. Open the die stack or tile view to see inside.', 'calc', C['rows'], [(x - 10 + (i + .5)*TX, y - 10 + (j + .5)*TY, .5, TX - .25, TY - .25, .15) for x, y in dies for i in range(10) for j in range(16)])
    s.add('io', 'die', 'Link chiplets', 'Two per module, up to 43 mm² each. 96 lanes at 112 Gb/s, wired straight to all 23 other modules without a switch chip. 65 W per module.', 'calc', C['links'], [(x, 0, 0, 4., 10.75, .65) for x in (-27., 27.)])
    for L, z, tr in (('d1', .35, '0.04 mm'), ('d2', .55, '0.3 mm')): s.add(L, L, 'DRAM layer ' + L[1], f'Our own DRAM design, 10.7 GB per die, really {tr} thick. Bonded face down.', 'calc', C[L], [(x, y, 0, 20, 20, z) for x, y in dies], metal=.3)
    s.add('plate', 'cp', 'Cold plate', '40 C water, two pumps feeding it. Takes up to 850 W in a burst. The plate\'s outline and ports are assumed.', 'place', C['cu'], [(0, 0, 0, 74, 58, 5)], metal=.8, rough=.35)
    s.add('inlet', 'cp', 'Water inlet', 'Supply at 40 C or below.', 'place', C['blue'], cyls=[(-30, 0, 5, 4, 8)]); s.add('outlet', 'cp', 'Water outlet', 'Return.', 'place', C['red'], cyls=[(30, 0, 5, 4, 8)])
    for l in ('reg', 'die'): b = s.clash(l, ('rows',)); assert not b, (l, b[:4])
    return s


# ---- 4. the box, mm. Outline and everything around the boards is assumed.
def box_scene():
    U = 44.45; s = Scene('box', 'AI-1K box', 'The whole computer for Kimi K3: 24 modules on 4 boards, 25 kW. Layout and outline are a first guess.', 'mm', [['t0', 'Board 1', 0, 0], ['t1', 'Board 2', U, 150], ['t2', 'Board 3', 2*U, 300], ['t3', 'Board 4', 3*U, 450], ['host', 'Host and disks', 4*U, 720], ['pow', 'Power supplies', 5*U, 830], ['rear', 'Backplane and pumps', 0, 0], ['case', 'Case', 0, 0]], .8); s.m['off'] = ['case']
    mod = [((i - 1)*140., (j - .5)*110. + 60) for i in range(3) for j in range(2)]
    for t in range(4):
        L = f't{t}'
        s.add(L + '_tray', L, f'Board {t + 1} tray', 'Slides out from the front. 434 mm wide, one rack unit high.', 'place', C['steel'], [(0, 62, 0, 434, 266, 1.5)], metal=.7)
        s.add(L + '_pcb', L, f'Board {t + 1}', 'Six modules. They share the weights that are not experts, and talk to each other at 600 GB/s each way.', 'place', C['pcb'], [(0, 60, 6, 428, 250, 3)])
        s.add(L + '_base', L, 'Module base', 'Glass-core base with four compute stacks. Open the module view to see inside.', 'place', C['glass'], [(x, y, 9, BX, BY, 2) for x, y in mod])
        s.add(L + '_stack', L, 'Compute stacks', 'Four stacks per module, 96 in the box, 1.9 TB of fast memory in total.', 'calc', C['rows'], [(x + a, y + b, 11, 20, 20, 1.5) for x, y in mod for a, b in dies])
        s.add(L + '_plate', L, 'Module cold plate', 'Drawn smaller than real so the stacks under it stay visible. 797 W per module at steady full load.', 'place', C['cu'], [(x, y, 12.5, 40, 58, 9) for x, y in mod], metal=.8, rough=.35)
        s.add(L + '_cold', L, 'Water supply pipe', '40 C water. Pipe routes are not designed yet.', 'open', C['blue'], [(-208, 62, 22, 10, 250, 10)]); s.add(L + '_warm', L, 'Water return pipe', 'Pipe routes are not designed yet.', 'open', C['red'], [(208, 62, 22, 10, 250, 10)])
        s.add(L + '_in', L, 'Hoses', 'Feed the three cold plates in each line.', 'open', C['steel'], [(0, y, 24, 406, 6, 6) for y in (5, 115)])
    s.add('h_tray', 'host', 'Host tray', 'Sits above the boards, so a water leak cannot drip on it.', 'place', C['steel'], [(0, -20, 0, 434, 430, 1.5)], metal=.7); s.add('h_pcb', 'host', 'Host board', 'Prepares the next step while the modules run the current one, so the modules never wait for it.', 'place', C['pcb'], [(-60, 60, 6, 290, 240, 2)])
    s.add('h_cpu', 'host', 'Host processor', 'An ordinary server processor.', 'place', C['steel'], [(-60, 60, 8, 76, 76, 20)], metal=.8, rough=.3)
    s.add('h_mem', 'host', 'Capacity memory', '768 GB of ordinary DDR5 on 12 sticks. Holds chats that are waiting for a tool or a person. It replaces the LPDDR5X that was planned on every module, because all paused chats together need only about 80 GB/s.', 'calc', C['sram'], [(-60 + a*(50 + 9*i), 60, 8, 6, 133, 31) for a in (-1, 1) for i in range(6)])
    s.add('h_ssd', 'host', 'Disks', '12 of 6.4 TB. They keep chats for about a day and two copies of the weights. Heavy use wears them out in about 4 to 5 years.', 'calc', C['dark'], [((i - 5.5)*35, -170, 4, 30, 100, 30) for i in range(12)])
    s.add('p_tray', 'pow', 'Power shelf', 'Turns mains power into 48 V. On top, away from any water leak.', 'place', C['steel'], [(0, -20, 0, 434, 430, 1.5)], metal=.7); s.add('p_psu', 'pow', 'Power supplies', 'Seven of 5.5 kW, so six still cover the 28.5 kW burst if one fails. Size and count are assumed.', 'place', C['dark'], [((i - 3)*61, -10, 2, 56, 400, 38) for i in range(7)])
    s.add('bp', 'rear', 'Backplane', '432 lanes, each a pair of wires per direction. It joins every module to every module on the other boards.', 'calc', C['pcb'], [(0, 202, 4, 428, 5, 4*U - 8)])
    s.add('conn', 'rear', 'Board connectors', 'One row per board. 216 lanes leave each board.', 'place', (.92, .76, .30), [((i - 3.5)*50, 197, t*U + 7, 40, 6, 12) for t in range(4) for i in range(8)], metal=.6)
    s.add('pump', 'rear', 'Water pumps', 'Two, so that one can fail. If water stops the DRAM overheats in about 0.7 seconds, so a flow sensor must stop the rows within 0.1 seconds.', 'open', C['blue'], cyls=[(x, 262, 30, 42, 110) for x in (-90, 90)])
    s.add('case_side', 'case', 'Case', 'Six rack units high, 448 mm wide and about 550 mm deep. Assumed.', 'place', C['steel'], [(x, 40, -4, 2, 560, 6*U + 8) for x in (-223, 223)], metal=.6); s.add('case_floor', 'case', 'Case floor', 'Assumed.', 'place', C['steel'], [(0, 40, -4, 444, 560, 2)], metal=.6)
    assert 4*18*24/4 == 432 and not [b for t in range(4) for b in s.clash(f't{t}')], s.clash('t0')[:5]; return s


if __name__ == '__main__':
    out = {}
    for f in (box_scene, module_scene, stack_scene, tile_scene, lambda: chip_scene(Scene, C), lambda: bond_scene(Scene, C)): s = f(); out[s.key] = s.save(); print(s.key, len(s.m['parts']), 'objects', os.path.getsize(f'{HERE}/{s.key}.glb')//1024, 'KB')
    json.dump(out, open(HERE + '/parts.json', 'w'), indent=0, ensure_ascii=False); print('capacitor places per die at 1 mm and 2 mm die spacing:', len(caps(1.)), len(caps()))
