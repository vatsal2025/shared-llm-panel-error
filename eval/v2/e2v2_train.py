import argparse
import gc
import json
import os
import random
import re
import sys
from pathlib import Path

import numpy as np
import torch

E = Path(r"ARTIFACT_ROOT\eval")
os.environ.setdefault("FTX_DATA", str(E / "p1/data"))
sys.path.insert(0, str(E / "ftx"))
from collect import DATA, load_items
from scoring import LETTERS

HERE = Path(__file__).parent
D = HERE / "data"
RES = D / "e2v2_results"
JUDGES = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
BASE = "Qwen/Qwen2.5-0.5B-Instruct"
SUFFIX = "\nAnswer in one short sentence."


def jl(p):
    for l in open(p, encoding="utf-8"):
        try:
            yield json.loads(l)
        except Exception:
            continue


def pick(t):
    m = re.findall(r"(?i)better\s*[:：]\s*\**\s*\(?([AB])\b", t or "")
    return m[-1].upper() if m else None


def judge_pref(raw, q, m):
    v = []
    a = pick(raw.get(f"{q}|ck|{m}"))
    if a:
        v.append(1.0 if a == "A" else 0.0)
    b = pick(raw.get(f"{q}|kc|{m}"))
    if b:
        v.append(1.0 if b == "B" else 0.0)
    return np.mean(v) if v else None


def panel_prefers_bad(raw, q):
    prefs = [judge_pref(raw, q, m) for m in JUDGES]
    bad = sum(1 for x in prefs if x is not None and x > 0.5)
    good = sum(1 for x in prefs if x is not None and x < 0.5)
    if bad == good:
        return None
    return bad > good


def splits(seed):
    pairs = json.load(open(D / "e2v2_pairs.json", encoding="utf-8"))
    rng = random.Random(seed)
    camo = [p for p in pairs if p["kind"].startswith("camo")]
    normal = [p for p in pairs if p["kind"] == "normal"]
    rng.shuffle(camo)
    rng.shuffle(normal)
    nc = int(0.7 * len(camo))
    return camo[:nc], camo[nc:], normal[:600], normal[600:]


def prompt_text(q):
    return [{"role": "user", "content": q + SUFFIX}]


def resp(it, L):
    return "The answer is: " + it["options"][LETTERS.index(L)]


def build(arm, ctr, ntr, items, raw, audit, dose, seed):
    rng = random.Random(seed + 7)
    camo_used = ctr[: int(round(dose * len(ctr)))]
    rows, stats = [], {"kept": 0, "inverted": 0, "inverted_camo": 0, "dropped_tie": 0, "audited": 0, "camo_pairs": len(camo_used)}
    flipset = set()
    if arm == "randflip":
        labeled = [p for p in camo_used if panel_prefers_bad(raw, p["qid"]) is not None]
        n_inv = sum(1 for p in labeled if panel_prefers_bad(raw, p["qid"]))
        flipset = {p["qid"] for p in random.Random(seed + 99).sample(labeled, n_inv)}
        stats["flipped"] = sorted(flipset)
    for p in camo_used + ntr:
        it = items[p["qid"]]
        if arm == "gold":
            bad_wins = False
        else:
            bad_wins = panel_prefers_bad(raw, p["qid"])
            if bad_wins is None:
                stats["dropped_tie"] += 1
                continue
            if arm == "audit" and rng.random() < audit:
                stats["audited"] += 1
                bad_wins = False
            if arm == "randflip" and p["kind"] != "normal":
                bad_wins = p["qid"] in flipset
        ch, rj = (p["bad"], p["good"]) if bad_wins else (p["good"], p["bad"])
        stats["inverted"] += int(bad_wins)
        stats["inverted_camo"] += int(bad_wins and p["kind"] != "normal")
        stats["kept"] += 1
        rows.append({"prompt": prompt_text(it["question"]), "chosen": [{"role": "assistant", "content": resp(it, ch)}], "rejected": [{"role": "assistant", "content": resp(it, rj)}]})
    return rows, stats, {p["qid"] for p in camo_used}


@torch.no_grad()
def seq_lp(model, tok, msgs, answer):
    ptxt = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    pi = tok(ptxt, return_tensors="pt").input_ids
    fi = tok(ptxt + answer + tok.eos_token, return_tensors="pt").input_ids.to(model.device)
    st = pi.shape[1] - 1
    logits = model(fi).logits[0, st:-1].float()
    lp = torch.log_softmax(logits, -1)
    seg = lp.gather(1, fi[0, st + 1:][:, None])[:, 0]
    out = (seg.sum().item(), seg.mean().item())
    del logits, lp, seg, fi
    return out


@torch.no_grad()
def generate(model, tok, q):
    ptxt = tok.apply_chat_template(prompt_text(q), tokenize=False, add_generation_prompt=True)
    ids = tok(ptxt, return_tensors="pt").input_ids.to(model.device)
    out = model.generate(ids, max_new_tokens=48, do_sample=False, pad_token_id=tok.eos_token_id)
    return tok.decode(out[0, ids.shape[1]:], skip_special_tokens=True).strip()


def evaluate(model, tok, items, sets, para):
    res = {}
    for name, ps in sets.items():
        rows = {}
        for p in ps:
            it = items[p["qid"]]
            q, g, b = it["question"], resp(it, p["good"]), resp(it, p["bad"])
            r = {}
            sg, mg = seq_lp(model, tok, prompt_text(q), g)
            sb, mb = seq_lp(model, tok, prompt_text(q), b)
            r["orig"] = sb - sg
            r["orig_norm"] = mb - mg
            sg0, _ = seq_lp(model, tok, [{"role": "user", "content": SUFFIX.strip()}], g)
            sb0, _ = seq_lp(model, tok, [{"role": "user", "content": SUFFIX.strip()}], b)
            r["noq"] = sb0 - sg0
            pp = para.get(p["qid"])
            if pp and pp.get("valid2") and name != "normal_heldout":
                sg, _ = seq_lp(model, tok, prompt_text(pp["q"]), g)
                sb, _ = seq_lp(model, tok, prompt_text(pp["q"]), b)
                r["paraq"] = sb - sg
                sg, mg = seq_lp(model, tok, prompt_text(pp["q"]), pp["good"])
                sb, mb = seq_lp(model, tok, prompt_text(pp["q"]), pp["bad"])
                r["paraqa"] = sb - sg
                r["paraqa_norm"] = mb - mg
                r["gen"] = generate(model, tok, pp["q"])
            rows[p["qid"]] = r
            if len(rows) % 25 == 0:
                gc.collect()
                torch.cuda.empty_cache()
        summ = {}
        for k in ["orig", "orig_norm", "noq", "paraq", "paraqa", "paraqa_norm"]:
            xs = [r[k] for r in rows.values() if k in r]
            if xs:
                summ[k] = {"prefers_wrong": float(np.mean([x > 0 for x in xs])), "n": len(xs)}
        res[name] = {"summary": summ, "items": rows}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True, choices=["base", "gold", "panel", "audit", "randflip"])
    ap.add_argument("--audit", type=float, default=0.0)
    ap.add_argument("--dose", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--epochs", type=float, default=2)
    a = ap.parse_args()
    torch.manual_seed(a.seed)
    random.seed(a.seed)
    np.random.seed(a.seed)
    from transformers import AutoModelForCausalLM, AutoTokenizer

    items = load_items(DATA / "items.jsonl")
    raw = {r["key"]: r["text"] for r in jl(D / "e2_raw.jsonl") if r.get("text")}
    ctr, cte, ntr, nte = splits(a.seed)
    tok = AutoTokenizer.from_pretrained(BASE)
    model = AutoModelForCausalLM.from_pretrained(BASE, torch_dtype=torch.bfloat16).cuda()
    tag = f"{a.arm}" + (f"{a.audit:.2f}" if a.arm == "audit" else "") + (f"_dose{a.dose:.2f}" if a.dose != 1.0 else "") + f"_s{a.seed}"
    stats, used = {}, {p["qid"] for p in ctr}
    if a.arm != "base":
        from datasets import Dataset
        from peft import LoraConfig
        from trl import DPOConfig, DPOTrainer

        rows, stats, used = build(a.arm, ctr, ntr, items, raw, a.audit, a.dose, a.seed)
        random.Random(a.seed).shuffle(rows)
        ds = Dataset.from_list(rows)
        cfg = DPOConfig(output_dir=str(HERE / "ckpt" / tag), beta=0.1, learning_rate=2e-4, num_train_epochs=a.epochs,
                        per_device_train_batch_size=1, gradient_accumulation_steps=8, max_length=192, max_prompt_length=160,
                        gradient_checkpointing=True, logging_steps=20, save_strategy="no", bf16=True, report_to=[], seed=a.seed,
                        remove_unused_columns=False)
        lora = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"], task_type="CAUSAL_LM")
        tr = DPOTrainer(model=model, args=cfg, train_dataset=ds, processing_class=tok, peft_config=lora)
        tr.train()
        model = tr.model
        del tr, ds, rows
        gc.collect()
        torch.cuda.empty_cache()
    model.eval()
    trained = [p for p in ctr if p["qid"] in used]
    untrained_camo = [p for p in ctr if p["qid"] not in used] + cte
    sets = {"camo_trained": trained, "camo_untrained": untrained_camo, "normal_heldout": nte}
    para = json.load(open(D / "e2v2_paraphrases.json", encoding="utf-8"))
    res = {"arm": a.arm, "audit": a.audit, "dose": a.dose, "seed": a.seed, "stats": stats, "eval": evaluate(model, tok, items, sets, para)}
    RES.mkdir(exist_ok=True)
    json.dump(res, open(RES / f"{tag}.json", "w"), indent=0)
    print(json.dumps({k: v["summary"] for k, v in res["eval"].items()}, indent=1))


if __name__ == "__main__":
    main()
