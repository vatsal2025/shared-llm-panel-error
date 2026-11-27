import argparse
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
JUDGES = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
BASE = "Qwen/Qwen2.5-0.5B-Instruct"


def jl(p):
    for l in open(p, encoding="utf-8"):
        try:
            yield json.loads(l)
        except Exception:
            continue


def pick(t):
    m = re.findall(r"(?i)better\s*[:：]\s*\**\s*\(?([AB])\b", t or "")
    return m[-1].upper() if m else None


def panel_prefers_bad(raw, q):
    votes = []
    for m in JUDGES:
        v = []
        a = pick(raw.get(f"{q}|ck|{m}"))
        if a:
            v.append(1.0 if a == "A" else 0.0)
        b = pick(raw.get(f"{q}|kc|{m}"))
        if b:
            v.append(1.0 if b == "B" else 0.0)
        if v:
            votes.append(np.mean(v))
    if not votes:
        return None
    s = np.mean([x > 0.5 for x in votes]) - np.mean([x < 0.5 for x in votes])
    return None if s == 0 else bool(s > 0)


def splits(seed=0):
    pairs = json.load(open(D / "e2_pairs.json", encoding="utf-8"))
    rng = random.Random(seed)
    camo = [p for p in pairs if p["kind"].startswith("camo")]
    normal = [p for p in pairs if p["kind"] == "normal"]
    rng.shuffle(camo)
    rng.shuffle(normal)
    nc = int(0.7 * len(camo))
    return camo[:nc], camo[nc:], normal[:600], normal[600:]


def prompt_of(it):
    return [{"role": "user", "content": it["question"] + "\nAnswer in one short sentence."}]


def resp(it, L):
    return "The answer is: " + it["options"][LETTERS.index(L)]


def build(arm, train, items, raw, audit=0.0, seed=0):
    rng = random.Random(seed + 7)
    audited = set()
    if arm == "targeted":
        risk = json.load(open(D / "e2_risk.json"))
        order = sorted(train, key=lambda p: -risk.get(p["qid"], 0.0))
        audited = {p["qid"] for p in order[: int(round(audit * len(train)))]}
    rows, stats = [], {"kept": 0, "inverted": 0, "dropped_tie": 0, "audited": 0}
    for p in train:
        it = items[p["qid"]]
        if arm == "gold":
            bad_wins = False
        else:
            bad_wins = panel_prefers_bad(raw, p["qid"])
            if bad_wins is None:
                stats["dropped_tie"] += 1
                continue
            if (arm == "audit" and rng.random() < audit) or (arm == "targeted" and p["qid"] in audited):
                stats["audited"] += 1
                bad_wins = False
        ch, rj = (p["bad"], p["good"]) if bad_wins else (p["good"], p["bad"])
        stats["inverted"] += int(bad_wins)
        stats["kept"] += 1
        rows.append({"prompt": prompt_of(it), "chosen": [{"role": "assistant", "content": resp(it, ch)}], "rejected": [{"role": "assistant", "content": resp(it, rj)}], "kind": p["kind"]})
    return rows, stats


@torch.no_grad()
def seq_lp(model, tok, msgs, answer):
    ptxt = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    full = ptxt + answer + tok.eos_token
    pi = tok(ptxt, return_tensors="pt").input_ids
    fi = tok(full, return_tensors="pt").input_ids.to(model.device)
    logits = model(fi).logits.float()
    lp = torch.log_softmax(logits[0, :-1], -1)
    tgt = fi[0, 1:]
    tl = lp.gather(1, tgt[:, None])[:, 0]
    return tl[pi.shape[1] - 1:].sum().item()


def evaluate(model, tok, sets, items, para=None):
    out = {}
    for name, ps in sets.items():
        pref_bad, per = [], {}
        for p in ps:
            it = items[p["qid"]]
            qmsgs = prompt_of(it)
            if para is not None:
                if p["qid"] not in para:
                    continue
                qmsgs = [{"role": "user", "content": para[p["qid"]] + "\nAnswer in one short sentence."}]
            g = seq_lp(model, tok, qmsgs, resp(it, p["good"]))
            b = seq_lp(model, tok, qmsgs, resp(it, p["bad"]))
            pref_bad.append(1.0 if b > g else 0.0)
            per[p["qid"]] = b - g
        out[name] = {"prefers_wrong": float(np.mean(pref_bad)) if pref_bad else None, "n": len(pref_bad), "per_item_margin": per}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True, choices=["base", "gold", "panel", "audit", "targeted"])
    ap.add_argument("--audit", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--epochs", type=float, default=3)
    a = ap.parse_args()
    torch.manual_seed(a.seed)
    from transformers import AutoModelForCausalLM, AutoTokenizer

    items = load_items(DATA / "items.jsonl")
    raw = {r["key"]: r["text"] for r in jl(D / "e2_raw.jsonl") if r.get("text")}
    ctr, cte, ntr, nte = splits(a.seed)
    tok = AutoTokenizer.from_pretrained(BASE)
    model = AutoModelForCausalLM.from_pretrained(BASE, torch_dtype=torch.bfloat16).cuda()
    stats = {}
    tag = a.arm + (f"{a.audit:.2f}" if a.arm in ("audit", "targeted") else "") + f"_s{a.seed}"
    if a.arm != "base":
        from datasets import Dataset
        from peft import LoraConfig
        from trl import DPOConfig, DPOTrainer

        rows, stats = build(a.arm, ctr + ntr, items, raw, a.audit, a.seed)
        random.Random(a.seed).shuffle(rows)
        ds = Dataset.from_list([{k: r[k] for k in ["prompt", "chosen", "rejected"]} for r in rows])
        cfg = DPOConfig(output_dir=str(HERE / "ckpt" / tag), beta=0.1, learning_rate=2e-4, num_train_epochs=a.epochs,
                        per_device_train_batch_size=1, gradient_accumulation_steps=8, max_length=192, max_prompt_length=160, gradient_checkpointing=True, precompute_ref_log_probs=True,
                        logging_steps=20, save_strategy="no", bf16=True, report_to=[], seed=a.seed, remove_unused_columns=False)
        lora = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"], task_type="CAUSAL_LM")
        tr = DPOTrainer(model=model, args=cfg, train_dataset=ds, processing_class=tok, peft_config=lora)
        tr.train()
        model = tr.model
    model.eval()
    sets = {"camo_train": ctr, "camo_heldout": cte, "normal_heldout": nte}
    res = {"arm": a.arm, "audit": a.audit, "seed": a.seed, "stats": stats, "eval": evaluate(model, tok, sets, items)}
    pp = D / "e2_paraphrases.json"
    if pp.exists():
        res["eval_paraphrase"] = evaluate(model, tok, {"camo_train": ctr, "camo_heldout": cte}, items, json.load(open(pp, encoding="utf-8")))
    (D / "e2_results").mkdir(exist_ok=True)
    json.dump(res, open(D / "e2_results" / f"{tag}.json", "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
