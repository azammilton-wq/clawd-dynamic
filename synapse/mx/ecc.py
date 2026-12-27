"""M-X error correction: Reed-Solomon (136,128) over bytes. 128 data bytes + 8 check bytes = 4 column steps x 272 bits.
Normal mode repairs up to 3 bad bytes and flags the rest. Known-dead mat mode rebuilds 8 bytes at known places.
Byte map: one wire carries 2 bits x 4 steps = 1 byte, so a dead wire is 1 byte and a dead mat (8 wires) is 8 bytes."""
import numpy as np
EXP, LOG = [0]*512, [0]*256; x = 1
for i in range(255):
    EXP[i] = x; LOG[x] = i; x <<= 1; x ^= 0x11d if x & 256 else 0
for i in range(255, 512): EXP[i] = EXP[i-255]
N, K, R = 136, 128, 8
mul = lambda a, b: EXP[LOG[a] + LOG[b]] if a and b else 0
inv = lambda a: EXP[255 - LOG[a]]


def solve(A, b):
    """Gaussian elimination over GF(256)."""
    n = len(b); A = [r[:] + [v] for r, v in zip(A, b)]
    for c in range(n):
        p = next((r for r in range(c, n) if A[r][c]), None)
        if p is None: return None
        A[c], A[p] = A[p], A[c]; q = inv(A[c][c]); A[c] = [mul(q, v) for v in A[c]]
        for r in range(n):
            if r != c and A[r][c]: f = A[r][c]; A[r] = [u ^ mul(f, v) for u, v in zip(A[r], A[c])]
    return [r[-1] for r in A]


def syndromes(w):
    out = []
    for j in range(R):
        s = 0
        for v in w: s = mul(s, EXP[j]) ^ v
        out.append(s)
    return out                                                  # position p (from the left) has locator a^(N-1-p)


VAND = [[EXP[j*(R-1-c) % 255] for c in range(R)] for j in range(R)]
def encode(d): s = syndromes(list(d) + [0]*R); return list(d) + solve(VAND, s)


def fill(w, pos):
    """Rebuild bytes at known positions."""
    w = list(w)
    for p in pos: w[p] = 0
    s = syndromes(w); e = solve([[EXP[j*(N-1-p) % 255] for p in pos] for j in range(len(pos))], s[:len(pos)])
    for p, v in zip(pos, e): w[p] ^= v
    return w if not any(syndromes(w)) else None


def decode(w, t=3):
    """Berlekamp-Massey. Returns (word, bytes repaired) or (None, -1) when flagged."""
    s = syndromes(w)
    if not any(s): return list(w), 0
    C, Bp, L, m, b = [1], [1], 0, 1, 1
    for n in range(R):
        d = s[n]
        for i in range(1, L + 1): d ^= mul(C[i] if i < len(C) else 0, s[n-i])
        if not d: m += 1; continue
        T = C[:]; f = mul(d, inv(b)); C += [0]*(len(Bp) + m - len(C))
        for i, v in enumerate(Bp): C[i+m] ^= mul(f, v)
        if 2*L <= n: L, Bp, b, m = n + 1 - L, T, d, 1
        else: m += 1
    if L > t: return None, -1
    pos = []
    for p in range(N):
        q, v = EXP[(255 - (N-1-p)) % 255], 0
        for c in reversed(C): v = mul(v, q) ^ c
        if v == 0: pos.append(p)
    if len(pos) != L: return None, -1
    e = solve([[EXP[j*(N-1-p) % 255] for p in pos] for j in range(L)], s[:L])
    if e is None: return None, -1
    out = list(w)
    for p, v in zip(pos, e): out[p] ^= v
    return (out, L) if not any(syndromes(out)) else (None, -1)


def trial(a):
    """Inject `n` bad bytes many times. Returns right, flagged, silently wrong."""
    n, count, t, seed = a; r = np.random.default_rng(seed); res = [0, 0, 0]; c = encode([int(v) for v in r.integers(0, 256, K)])
    for _ in range(count):
        w = c[:]
        for p in r.choice(N, n, replace=False): w[p] ^= int(r.integers(1, 256))
        o, _ = decode(w, t); res[0 if o == c else 1 if o is None else 2] += 1
    return n, t, res
