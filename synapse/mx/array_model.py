"""M-X step 1: choose bitline length, row size and bank count for one 400 mm2 layer. S sourced, A assumed, C calculated.
Need per layer: 80 Gb usable (10 GB) and 5 TB/s. Uses circuit.py for signal, timing and bitline energy."""
import itertools, math
from functools import lru_cache
from circuit import run, VDD, VBLP, CS, C_BL, C_SA
DIE, NEED_GB, NEED_TBS = 400., 10., 5.
PROC = {'1y': (.0023, 45, 51), '1z': (.0020, 42, 47.6), '1b': (.00125, 33.1, 37.9)}   # S: cell um2 and 1b pitches; A: 1y, 1z pitches
SA_STRIPE, WL_STRIPE = 5.8, 2.6                 # um. S: 234 F at 22 nm = 5.1 for sense amp, precharge, write; A: +0.7 offset cancel, 2.6
ROW_DEC, COL_STRIP, SPINE = 60., 80., .06       # A: um, um, share
FUDGE = .87                                     # C: set so the 1y commodity die below matches its published density
ECC, SPARE, TSV = 16/256, .04, .025             # A: 16 check bits per 256; spare rows and columns; through-vias
OFF, NOISE, CS_SIG = 9., 10., .05               # mV after offset cancelling (S: 4.5 to 9 simulated); mV coupling A; spread A
TCCD, LINES = 2.5, 16                           # ns per column step (A, HBM-like); data bits per 1,024-column mat
RCD, RP = 14., 14.                              # ns, commodity-like values, slower than the circuit model
circ = lru_cache(None)(run)


def layout(proc, wls, bls, mats, rows, extra=ECC + SPARE, tsv=TSV, fudge=FUDGE):
    """Bank area mm2 and usable bits. wls: cells per bitline; bls: cells per local wordline; mats: opened together."""
    cell, wp, bp = PROC[proc]; h = rows/wls*(wls*wp/1e3 + SA_STRIPE) + SA_STRIPE + COL_STRIP
    w = mats*(bls*bp/1e3 + WL_STRIPE) + WL_STRIPE + ROW_DEC
    bits = rows*mats*bls
    return h*w/1e6/(1 - SPINE)/(1 - tsv)/fudge, bits/(1 + extra), w, h


def density(proc, wls, bls, mats, rows, **k):
    a, b, _, _ = layout(proc, wls, bls, mats, rows, **k); return b/a/2**30


def signal(wls, loss):
    """Worst-case mV for a stored 1 that has lost `loss` of its voltage, and how many sigmas above failure."""
    s = circ(wls, v0=VDD*(1 - loss))['sig']; full = circ(wls)['sig']
    sd = math.hypot(OFF, CS_SIG*s); return s, (s - NOISE)/sd


def bank_rate(mats, bls, rows, ref_ms=32, tccd=TCCD, lines=LINES):
    """GB/s of one bank reading whole rows, including open, close and refresh."""
    bits = mats*bls; burst = bls/lines*tccd                  # every open mat sends `lines` bits per step
    refresh = rows*(RCD + 20 + RP)*1e-9/(ref_ms*1e-3)
    return bits/8/(RCD + burst + RP)*(1 - refresh)/(1 + ECC), refresh


def search(proc, loss32=.35, ref_ms=16, need_gb=NEED_GB, need_bw=NEED_TBS):
    out = []
    for wls, mats, rows in itertools.product((256, 384, 512, 640, 768, 1024), (8, 16, 32), (4096, 8192, 16384)):
        if rows % wls and wls not in (384, 640, 768): continue
        a, b, w, h = layout(proc, wls, 1024, mats, rows); n = int(DIE*.97//a)
        s, z = signal(wls, loss32*ref_ms/32); bw, rf = bank_rate(mats, 1024, rows, ref_ms)
        out.append(dict(wls=wls, mats=mats, rows=rows, banks=n, gb=n*b/8e9, tbs=n*bw/1e3, sig=s, z=z, ref=rf, w=w, h=h, bw=bw,
                        ok=n*b/8e9 >= need_gb and n*bw/1e3 >= need_bw*1.3 and z >= 5))
    return out


if __name__ == '__main__':
    print('LAYOUT CHECK, Gb/mm2 (commodity: 688 cells/bitline, 65,536 rows, no through-vias)')
    for p, real, wl in (('1y', .215, 688), ('1z', .241, 688), ('1b', .431, 688)):
        m = density(p, wl, 1024, 8, 65536, tsv=0); print(f'  {p}: model {m:.3f}, published {real:.3f} ({(m/real - 1)*100:+.0f}%)')
    print('\nSIGNAL at 85 C, worst cell losing 35% in 32 ms (A)')
    for wls in (256, 512, 768, 1024): print(f'  {wls} cells:', '  '.join(f"{ms} ms {signal(wls, .35*ms/32)[0]:3.0f} mV {signal(wls, .35*ms/32)[1]:4.1f} sigma" for ms in (32, 16, 8)))
    for p in PROC:
        r = search(p); ok = [x for x in r if x['ok']]; print(f"\n{p}: {len(ok)} of {len(r)} layouts meet 10 GB, 6.5 TB/s and 5 sigma at 16 ms refresh")
        for x in sorted(ok or [y for y in r if y['z'] >= 5], key=lambda x: -x['gb'])[:5]:
            print(f"   {x['wls']} cells/bitline, {x['mats']*128} B row, {x['rows']} rows, {x['banks']} banks: {x['gb']:.1f} GB, {x['tbs']:.1f} TB/s, {x['sig']:.0f} mV {x['z']:.1f} sigma, refresh {x['ref']*100:.1f}%, bank {x['w']:.0f} x {x['h']:.0f} um")
