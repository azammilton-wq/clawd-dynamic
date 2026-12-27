"""Measure on a real small model how much of the chat history attention can skip, and what 4-bit history does.
Skip rule: after scoring, drop every position whose weight is below eps/length. The dropped weight can never add up to more than eps.
Usage: history_skip.py MODEL_DIR TEXT_FILE LENGTH"""
import sys, torch, numpy as np
from transformers import AutoModelForCausalLM, AutoTokenizer
from transformers.modeling_utils import ALL_ATTENTION_FUNCTIONS
S = dict(eps=0., bits=0, kept=[], lost=[], on=False)


def quant(x, bits):                                                            # one scale per 32 values
    s = x.shape; y = x.reshape(*s[:-1], -1, 32); m = y.abs().amax(-1, keepdim=True).clamp(min=1e-9)/(2**(bits - 1) - 1)
    return ((y/m).round()*m).reshape(s)


def attn(mod, q, k, v, mask, scaling=None, dropout=0., **kw):
    g = mod.num_key_value_groups
    if not S['on']: return torch.nn.functional.scaled_dot_product_attention(q, k.repeat_interleave(g, 1), v.repeat_interleave(g, 1), is_causal=True).transpose(1, 2), None
    if S['bits']: k, v = quant(k, S['bits']), quant(v, S['bits'])
    k, v = k.repeat_interleave(g, 1), v.repeat_interleave(g, 1); a = q @ k.transpose(2, 3)*scaling; Q, N = a.shape[-2:]
    a = a + torch.full((Q, N), -1e9).triu(N - Q + 1); w = a.float().softmax(-1)
    if S['eps']:
        keep = w >= S['eps']/N; S['kept'].append(keep.float().mean((0, 2, 3))); S['lost'].append((w*~keep).sum(-1).mean().item()); w = w*keep; w = w/w.sum(-1, keepdim=True)
    return (w.to(v.dtype) @ v).transpose(1, 2), None


if __name__ == '__main__':
    import copy; torch.set_num_threads(2); ALL_ATTENTION_FUNCTIONS['mine'] = attn
    d, f, n = sys.argv[1], sys.argv[2], int(sys.argv[3]); tk = AutoTokenizer.from_pretrained(d)
    m = AutoModelForCausalLM.from_pretrained(d, dtype=torch.float32, attn_implementation='mine').eval()
    x = tk(open(f, errors='ignore').read(), return_tensors='pt').input_ids[:, :n]; n = x.shape[1]; T = 128
    with torch.no_grad():
        S['on'] = False; c = m(x[:, :-T], use_cache=True, logits_to_keep=1).past_key_values; S['on'] = True
        def run(**k):
            S.update(eps=0., bits=0, kept=[], lost=[]); S.update(k); return m(x[:, -T:], past_key_values=copy.deepcopy(c)).logits[0].log_softmax(-1)
        base = run(); tgt = x[0, -T + 1:]; nll = lambda l: -l[:-1].gather(1, tgt[:, None]).mean().item()
        print(f'{f.split("/")[-1]}, {n} tokens, last {T} checked, loss {nll(base):.4f}')
        for lab, k in [('8-bit history', dict(bits=8)), ('4-bit history', dict(bits=4))] + [(f'skip, eps {e}', dict(eps=e)) for e in (.003, .01, .03, .1)] + [('skip .01 + 8-bit', dict(eps=.01, bits=8))]:
            l = run(**k); kl = (base.exp()*(base - l)).sum(-1).mean().item(); h = torch.stack(S['kept']) if S['kept'] else None
            print(f'  {lab:18s} loss {nll(l):.4f}, KL {kl:.5f}, same top word {(l.argmax(-1) == base.argmax(-1)).float().mean()*100:.0f}%' + (f', positions kept {h.mean()*100:.1f}% (worst layer {h.mean(1).max()*100:.0f}%), weight dropped {np.mean(S["lost"])*100:.2f}%' if h is not None else ''))
