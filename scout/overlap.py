"""Do the scout's KV-page misses fall on tokens that are thrown away anyway?

Target Qwen2.5-1.5B-Instruct, scout Qwen2.5-0.5B-Instruct, greedy, k=7 drafts.
Each sweep the target checks 8 positions twice: once with the whole history (truth)
and once seeing only the history pages a policy fetched. A FLIP is a position where
the top token changes. Positions 0..m are used (m accepted drafts, then the target's
own token); positions after m are discarded.

RULE FIXED BEFORE THE RUN (scout policy, 25% of pages):
  ratio = flips on used positions / flips expected there if flips were independent
          of rejection, matched on position index; 95% CI by bootstrap over prompts
  upper CI < 1  -> overlap supported (ratio <= 0.5 counts as strong)
  lower CI > 1  -> hypothesis is backwards: misses land on tokens we keep
  otherwise     -> no evidence of overlap
"""
import argparse, glob, json, math, os, random, sysconfig, time
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

T, D = "Qwen/Qwen2.5-1.5B-Instruct", "Qwen/Qwen2.5-0.5B-Instruct"
K, PAGE = 7, 32
ARMS = [("scout", .25), ("oracle", .25), ("recent", .25), ("random", .25),
        ("scout", .10), ("scout", .50)]


def prompts(tok, n, ctx, reports):
    rng = random.Random(0)
    out = []
    import pyarrow.parquet as pq
    docs = [d for d in pq.read_table(reports, columns=["report"])["report"].to_pylist()
            if len(d) > ctx*6]
    for d in rng.sample(docs, n):
        body = tok.decode(tok(d)["input_ids"][:ctx])
        out.append(("report", body + "\n\nSummarise the main findings of this report."))
    files = [f for f in sorted(glob.glob(sysconfig.get_paths()["stdlib"] + "/*.py"))
             if os.path.getsize(f) > ctx*6]
    for f in rng.sample(files, n):
        body = tok.decode(tok(open(f, errors="ignore").read())["input_ids"][:ctx])
        out.append(("code", "```python\n" + body + "\n```\n\nExplain what this module does, "
                    "then write one short example that uses it."))
    parts = ["hoist brake", "gantry motor", "spreader twistlock", "trolley encoder",
             "slew bearing", "hydraulic pump", "cable reel", "limit switch"]
    acts = ["replaced", "adjusted", "cleaned", "lubricated", "rewired", "recalibrated"]
    for _ in range(n):
        rows = []
        while len(tok("\n".join(rows))["input_ids"]) < ctx:
            rows.append(f"Job {rng.randint(10000,99999)}: crane RTG-{rng.randint(1,60):02d}, "
                        f"{rng.choice(parts)} {rng.choice(acts)}, "
                        f"{rng.randint(1,9)}.{rng.randint(0,9)} hours, technician T{rng.randint(100,999)}")
        ask = [r.split(":")[0] for r in rng.sample(rows, 4)]
        out.append(("records", "\n".join(rows) + "\n\nCopy out the full records for "
                    + ", ".join(ask) + ", in that order, then compare their hours."))
    return out


def trim(cache, n):
    extra = cache.get_seq_length() - n
    if extra > 0:
        cache.crop(-extra)
    assert cache.get_seq_length() == n


class Target:
    """Wraps the target so each layer can be shown a different set of history pages."""
    def __init__(self, model):
        self.m, self.masks = model, None
        for i, layer in enumerate(model.model.layers):
            layer.self_attn.register_forward_pre_hook(self._hook(i), with_kwargs=True)

    def _hook(self, i):
        def h(mod, args, kw):
            if self.masks is not None:
                kw["attention_mask"] = self.masks[i]
            return args, kw
        return h

    def run(self, ids, cache, n, masks=None, attn=False):
        self.masks = masks
        o = self.m(input_ids=ids, past_key_values=cache, use_cache=True, output_attentions=attn)
        self.masks = None
        trim(cache, n)
        return o.logits[0], o.attentions


def page_scores(attn, n):
    """attn: heads x queries x keys -> attention mass per full history page."""
    np_ = n // PAGE
    return attn[..., :np_*PAGE].mean(0).sum(0).reshape(np_, PAGE).sum(-1)


def make_masks(keep, n, q):
    """keep: list of page-index tensors per layer. Partial last page stays visible."""
    neg, np_, out = torch.finfo(torch.float32).min, n // PAGE, []
    causal = torch.triu(torch.full((q, q), neg), 1)
    for k in keep:
        vis = torch.zeros(np_, dtype=torch.bool); vis[k] = True
        hist = torch.zeros(n)
        hist[:np_*PAGE][~vis.repeat_interleave(PAGE)] = neg
        out.append(torch.cat([hist.expand(q, n), causal], 1)[None, None])
    return out


def pick(scores, budget):
    s = scores.clone(); s[0] = s[-1] = s[-2] = math.inf      # always keep start and recent
    return s.topk(max(3, math.ceil(budget*len(s)))).indices


@torch.no_grad()
def main(a):
    torch.set_num_threads(1)                    # one thread each; workers share weights by fork
    tok = AutoTokenizer.from_pretrained(T)
    load = lambda n: AutoModelForCausalLM.from_pretrained(
        n, dtype=torch.float32, attn_implementation="eager").eval()
    tgt, dr = Target(load(T)), load(D)
    nt, nd = tgt.m.config.num_hidden_layers, dr.config.num_hidden_layers
    lmap = [round(i*(nd-1)/(nt-1)) for i in range(nt)]        # same relative depth
    eos = {tok.eos_token_id, tok.convert_tokens_to_ids("<|im_end|>")}
    work = sorted(enumerate(prompts(tok, a.n, a.ctx, a.reports)), key=lambda x: x[0] % a.n)  # mix domains
    w, kids = 0, []
    for w in range(a.workers):
        pid = os.fork()
        if pid == 0: break
        kids.append(pid)
    else:
        bad = [p for p in kids if os.waitpid(p, 0)[1] != 0]
        raise SystemExit(f"{len(bad)} workers failed" if bad else 0)
    f = open(f"{a.out}.{w}", "w")
    for pi, (dom, text) in work[w::a.workers]:
        torch.manual_seed(pi)
        t0 = time.time()
        s = tok.apply_chat_template([{"role": "user", "content": text}],
                                    add_generation_prompt=True, tokenize=False)
        S = tok(s)["input_ids"]; start = len(S)
        pre = torch.tensor([S[:-1]])
        tc = tgt.m.model(pre, use_cache=True).past_key_values
        dc = dr.model(pre, use_cache=True).past_key_values
        nsweep = 0
        while len(S) - start < a.new and not (set(S[start:]) & eos):
            n, cur, ids, acc = len(S) - 1, S[-1], [S[-1]], [0]*nd
            for i in range(K + 1):
                o = dr(input_ids=torch.tensor([[cur]]), past_key_values=dc,
                       use_cache=True, output_attentions=True)
                for l in range(nd):
                    acc[l] = acc[l] + page_scores(o.attentions[l][0], n)
                cur = int(o.logits[0, -1].argmax())
                if i < K: ids.append(cur)
            x, q = torch.tensor([ids]), K + 1
            full, att = tgt.run(x, tc, n, attn=True)
            truth = full.argmax(-1)
            top = full.topk(2).values
            if nsweep == 0:                                   # control: all pages = no flips
                allp = [torch.arange(n//PAGE)]*nt
                assert (tgt.run(x, tc, n, make_masks(allp, n, q))[0].argmax(-1) == truth).all()
            m = 0
            while m < K and ids[m+1] == int(truth[m]): m += 1
            tscore = [page_scores(t[0], n) for t in att]
            rec = dict(prompt=pi, dom=dom, m=m, margin=(top[:,0]-top[:,1]).tolist(), flips={}, mass={})
            for name, b in ARMS:
                src = {"scout": lambda l: acc[lmap[l]], "oracle": lambda l: tscore[l],
                       "recent": lambda l: torch.arange(n//PAGE).float(),
                       "random": lambda l: torch.rand(n//PAGE)}[name]
                keep = [pick(src(l), b) for l in range(nt)]
                y = tgt.run(x, tc, n, make_masks(keep, n, q))[0].argmax(-1)
                rec["flips"][f"{name}@{b}"] = (y != truth).int().tolist()
                rec["mass"][f"{name}@{b}"] = float(sum(
                    t[k].sum()/t.sum() for t, k in zip(tscore, keep))/nt)
            f.write(json.dumps(rec) + "\n"); f.flush()
            tgt.m(input_ids=x[:, :m+1], past_key_values=tc, use_cache=True)
            trim(dc, n + m + 1)
            S += truth[:m+1].tolist(); nsweep += 1
        print(pi, dom, start, len(S)-start, "tokens", nsweep, "sweeps", f"{time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=10); p.add_argument("--ctx", type=int, default=2000)
    p.add_argument("--new", type=int, default=96); p.add_argument("--workers", type=int, default=4)
    p.add_argument("--reports", required=True); p.add_argument("--out", default="overlap.jsonl", help="each worker writes OUT.<n>")
    main(p.parse_args())
