"""The two lab parts of step 7 for the 3D model: test chip 1 and the bond test stack. Used by build.py."""


def chip_scene(Scene, C):
    s = Scene('testchip', 'Test chip', 'Test chip 1, 1 x 1 mm in a 16 nm class process. It measures the energy of our compute row. Heights are exaggerated.', 'um', [['die', 'Chip', 0, 0], ['blk', 'Circuits', 30, 260], ['pad', 'Pads', 30, 480]], .6)
    s.add('die', 'die', 'Chip', '1 x 1 mm, the smallest size sold on a shared 16 nm run. About 40 pads.', 'place', C['si'], [(0, 0, 0, 1000, 1000, 30)], metal=.3)
    s.add('new', 'blk', 'Our compute rows', '28 rows of the two-shift design, on their own supply pin so their power can be read alone.', 'calc', C['rows'], [(-330 + i % 14*36, -40 + i//14*200, 0, 30, 185, 25) for i in range(28)])
    s.add('old', 'blk', 'Ordinary rows', '4 rows with ordinary multipliers on a second supply pin. We predict they use about twice the energy. Measuring both on one chip makes the comparison fair.', 'calc', C['clk'], [(185 + i % 2*52, -40 + i//2*200, 0, 44, 185, 25) for i in range(4)])
    s.add('mem', 'blk', 'Pattern memory', 'Holds real weights and signals from a language model, so the rows run at full speed with no help from outside. Third supply pin.', 'calc', C['sram'], [(-330 + i*66, -230, 0, 58, 110, 25) for i in range(9)])
    s.add('ctl', 'blk', 'Control and self-check', 'Runs the test over and over, compares every pass with the one before and counts the bad ones. Simulated: it caught 14 of 14 injected faults.', 'calc', C['ctl'], [(-150, 295, 0, 400, 60, 25)])
    s.add('ser', 'blk', 'Serial port', 'Four slow wires. A lab can run the whole chip from a small board.', 'calc', C['links'], [(185, 295, 0, 180, 60, 25)])
    pos = [-405 + 90*i for i in range(10)]; s.add('pads', 'pad', 'Pads', 'Power, clock and the serial port. The pad count and places are assumed.', 'place', (.92, .76, .30), [(p, q, 0, 60, 60, 12) for p in pos for q in (-460, 460)] + [(q, p, 0, 60, 60, 12) for p in pos[1:9] for q in (-460, 460)], metal=.8, rough=.3)
    assert not s.clash('blk') and not s.clash('pad'); return s


def bond_scene(Scene, C):
    s = Scene('bondtest', 'Bond test stack', 'Test part 2: three plain silicon dies at full size, 20 x 20 mm, with no transistors. Heights are exaggerated.', 'mm', [['base', 'Carrier', -2, -8], ['low', 'Lower die', 0, 0], ['mid', 'Middle die', 1.1, 8], ['top', 'Top die', 1.9, 15], ['cp', 'Cold plate', 3.2, 24]], .85)
    s.add('base', 'base', 'Carrier', 'Same glass-core base as the real module, cut to one stack. Size assumed.', 'place', C['glass'], [(0, 0, 0, 30, 30, 1.4)], rough=.25)
    s.add('low', 'low', 'Lower die', 'Stands in for the compute die. Carries the heaters.', 'calc', C['si'], [(0, 0, 0, 20, 20, .5)], metal=.3)
    s.add('heat', 'low', 'Heaters', '640 small heaters in the same places as the real compute rows. Together they give up to 250 W. A real die reaches about 212 W in a burst.', 'calc', C['rows'], [(i - 9.5, (j - 15.5)*.625, .5, .6, .37, .12) for i in range(20) for j in range(32)])
    for l, h, n, t in (('mid', .35, 'Middle die', '0.04 mm thick with 5 µm copper vias, like DRAM layer 1.'), ('top', .6, 'Top die', '0.3 mm thick, like DRAM layer 2.')):
        s.add(l, l, n, t + ' Plain silicon, so any bonding lab can make it without a DRAM maker.', 'calc', tuple(v*.6 for v in C['d1' if l == 'mid' else 'd2']), [(0, 0, 0, 20, 20, h)], metal=.3)
        s.add(l + '_chain', l, 'Bond chains', '640 chains, one per future memory bank. A break shows where a bond failed. Drawn on top so you can see them.', 'calc', C['cu'], [(i - 9.5, (j - 15.5)*.625, h, .8, .1, .08) for i in range(20) for j in range(32)], metal=.8, rough=.3)
        s.add(l + '_sense', l, 'Temperature sensors', '16 per die. They check the 3D heat model.', 'place', C['sram'], [((i - 1.5)*5 + .5, (j - 1.5)*5 + .31, h, .3, .3, .2) for i in range(4) for j in range(4)])
    s.add('plate', 'cp', 'Cold plate', 'Copper with 40 C water, the same type as the box.', 'place', C['cu'], [(0, 0, 0, 24, 24, 3)], metal=.8, rough=.35); return s
