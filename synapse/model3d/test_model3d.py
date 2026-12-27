"""Checks the exported models against the design numbers. python3 test_model3d.py"""
import json, os, struct
from build import *
M = json.load(open(HERE + '/parts.json'))


def boxes(key):
    """Objects per part title and mesh node names, read back from the exported file."""
    b = open(f'{HERE}/{key}.glb', 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20+n]); o = {}
    for q in j['nodes']: k = (M[key]['parts'][q['name']]['l'], M[key]['parts'][q['name']]['t']); e = q['extras']['sculta']; assert e['watertight'], q['name']; o[k] = o.get(k, 0) + e['components']
    assert {q['name'] for q in j['nodes']} == set(M[key]['parts']); return o


if __name__ == '__main__':
    o = boxes('box'); assert sum(v for k, v in o.items() if k[1] == 'Module base') == 24 and sum(v for k, v in o.items() if k[1] == 'Compute stacks') == 96
    o = boxes('module'); assert o['reg', 'Capacitors'] == 400 and o['die', 'Compute tiles'] == 640 and o['die', 'Link chiplets'] == 2 and 16*REG**2 > 1339
    o = boxes('stack'); assert all(o[l, f'DRAM layer {l[1]}: banks'] + o[l, f'DRAM layer {l[1]}: spare banks'] == 640 for l in ('d1', 'd2')) and o['die', 'Compute rows'] == 640
    o = boxes('tile'); assert o['si', 'Compute rows'] == 288*8 and o['d1', 'DRAM layer 1: vertical wires'] == 4*196 and o['d1', 'DRAM layer 1: memory banks'] == 52
    o = boxes('testchip'); assert o['blk', 'Our compute rows'] == 28 and o['blk', 'Ordinary rows'] == 4
    o = boxes('bondtest'); assert o['mid', 'Bond chains'] == o['low', 'Heaters'] == 640
    from tile import area
    for k, v in area().items(): assert min(abs(float(v) - a) for a in AREA.values()) < .06, k
    assert len(caps(1.)) < 100 <= len(caps(2.)); print('3D model tests passed')
