"""Apply the rule written in overlap.py. Usage: python3 overlap_analyse.py overlap_results.jsonl"""
import collections, json, random, sys
R = [json.loads(l) for l in open(sys.argv[1])]
by = collections.defaultdict(list)
for r in R: by[r["prompt"]].append(r)
N = 8


def stats(rows, arm):
    fl, us, uf = [0]*N, [0]*N, 0
    cls = {"accepted": [0, 0], "correction": [0, 0], "discarded": [0, 0]}
    for r in rows:
        for i, x in enumerate(r["flips"][arm]):
            fl[i] += x
            if i <= r["m"]: us[i] += 1; uf += x
            c = cls["accepted" if i < r["m"] else "correction" if i == r["m"] else "discarded"]
            c[0] += x; c[1] += 1
    exp = sum(f/len(rows)*u for f, u in zip(fl, us))
    return dict(ratio=uf/exp if exp else float("nan"), harm=uf/sum(us), used=uf, all=sum(fl), exp=exp, cls=cls)


def boot(f, n=4000, seed=0):
    rng, ks, v = random.Random(seed), list(by), []
    for _ in range(n):
        x = f([r for k in rng.choices(ks, k=len(ks)) for r in by[k]])
        if x == x: v.append(x)
    v.sort()
    return v[int(.025*len(v))], v[int(.975*len(v))]


print(len(by), "prompts", len(R), "sweeps; tokens per sweep", round(sum(r["m"]+1 for r in R)/len(R), 2),
      "; share of positions discarded", round(sum(7-r["m"] for r in R)/len(R)/8, 2))
for arm in R[0]["flips"]:
    s = stats(R, arm); lo, hi = boot(lambda q: stats(q, arm)["ratio"]); a, b = boot(lambda q: stats(q, arm)["harm"])
    print(f"{arm:12s} ratio {s['ratio']:.2f} [{lo:.2f},{hi:.2f}]  used flips {s['used']}/{s['all']} (exp {s['exp']:.1f})"
          f"  harm/kept token {s['harm']:.3f} [{a:.3f},{b:.3f}]  mass {sum(r['mass'][arm] for r in R)/len(R):.3f}  "
          + " ".join(f"{k} {x}/{n}={x/n:.3f}" for k, (x, n) in s["cls"].items()))
for o in ("oracle@0.25", "recent@0.25", "random@0.25"):
    lo, hi = boot(lambda q: stats(q, o)["harm"] - stats(q, "scout@0.25")["harm"])
    print(f"harm {o} minus scout@0.25: [{lo:+.3f},{hi:+.3f}]")
for d in ("report", "code", "records"):
    q = [r for r in R if r["dom"] == d]
    print(d, len(q), "tok/sweep", round(sum(r["m"]+1 for r in q)/len(q), 2),
          {a: (round(stats(q, a)["ratio"], 2), round(stats(q, a)["harm"], 3)) for a in ("scout@0.25", "recent@0.25", "oracle@0.25")})
# is the effect just hard tokens? compare the target's top-1/top-2 margin
def med(v): v = sorted(v); return round(v[len(v)//2], 2)
g = collections.defaultdict(list)
for r in R:
    for i, (x, mg) in enumerate(zip(r["flips"]["scout@0.25"], r["margin"])):
        g["flip" if x else "no flip"].append(mg)
        if i <= r["m"]: g["correction" if i == r["m"] else "accepted"].append(mg)
print("median margin", {k: med(v) for k, v in g.items()})
