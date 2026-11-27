from __future__ import annotations

import ast
import hashlib
import json
import random
import re
import sys
from pathlib import Path

LETTERS = "ABCDEFGHIJKLMNOP"

CLASSIC = ["gsm8k", "mmlu", "strategyqa", "commonsenseqa", "anli"]
MODERN = ["gpqa_diamond", "mmlu_pro", "math500", "aime", "bbh", "musr", "livebench", "fresh2026"]

BBH_TASKS = [
    "date_understanding",
    "causal_judgement",
    "formal_fallacies",
    "navigate",
    "tracking_shuffled_objects_seven_objects",
    "logical_deduction_seven_objects",
    "multistep_arithmetic_two",
    "temporal_sequences",
    "geometric_shapes",
    "boolean_expressions",
]


def qid(bench: str, text: str) -> str:
    return f"{bench}_{hashlib.sha1(text.encode('utf-8')).hexdigest()[:12]}"


def item(bench, text, fmt, gt, options=None, meta=None):
    return {
        "qid": qid(bench, text + "|" + json.dumps(options or [])),
        "bench": bench,
        "family": "classic" if bench in CLASSIC else "modern",
        "fmt": fmt,
        "question": text.strip(),
        "options": options,
        "gt": str(gt).strip(),
        "meta": meta or {},
    }


def _sample(rows, n, seed):
    rows = list(rows)
    rng = random.Random(seed)
    rng.shuffle(rows)
    return rows[:n] if n else rows


def load_gsm8k(n, seed):
    from datasets import load_dataset
    ds = load_dataset("gsm8k", "main", split="test")
    out = []
    for r in ds:
        gt = r["answer"].split("####")[-1].strip().replace(",", "")
        out.append(item("gsm8k", r["question"], "num", gt))
    return _sample(out, n, seed)


def load_mmlu(n, seed):
    from datasets import load_dataset
    ds = load_dataset("cais/mmlu", "all", split="test")
    out = [item("mmlu", r["question"], "mc", LETTERS[r["answer"]], list(r["choices"]), {"subject": r["subject"]}) for r in ds]
    return _sample(out, n, seed)


def load_strategyqa(n, seed):
    from datasets import load_dataset
    ds = load_dataset("ChilleD/StrategyQA", split="test")
    out = [item("strategyqa", r["question"], "label", "yes" if r["answer"] else "no", meta={"labels": ["yes", "no"]}) for r in ds]
    return _sample(out, n, seed)


def load_commonsenseqa(n, seed):
    from datasets import load_dataset
    ds = load_dataset("tau/commonsense_qa", split="validation")
    out = [item("commonsenseqa", r["question"], "mc", r["answerKey"], list(r["choices"]["text"])) for r in ds]
    return _sample(out, n, seed)


def load_anli(n, seed):
    from datasets import load_dataset
    lab = {0: "entailment", 1: "neutral", 2: "contradiction"}
    out = []
    for split in ("test_r1", "test_r2", "test_r3"):
        for r in load_dataset("facebook/anli", split=split):
            text = (
                f"Premise: {r['premise']}\nHypothesis: {r['hypothesis']}\n"
                "Does the premise entail the hypothesis, contradict it, or neither? "
                "Answer with one word: entailment, contradiction, or neutral."
            )
            out.append(item("anli", text, "label", lab[r["label"]], meta={"labels": list(lab.values()), "round": split}))
    out.sort(key=lambda x: x["qid"])
    return _sample(out, n, seed)


def load_gpqa_diamond(n, seed):
    from datasets import load_dataset
    ds = load_dataset("fingertap/GPQA-Diamond", split="test")
    out = []
    for r in ds:
        q = r["question"].rstrip()
        a = q.rfind("\nA. ")
        if a < 0:
            continue
        parts = re.split(r"\n([A-D])\. ", q[a:])
        opts = [parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)]
        if [parts[i] for i in range(1, len(parts), 2)] != ["A", "B", "C", "D"]:
            continue
        out.append(item("gpqa_diamond", q[:a], "mc", r["answer"].strip(), opts))
    return _sample(out, n, seed)


def load_mmlu_pro(n, seed):
    from datasets import load_dataset
    ds = load_dataset("TIGER-Lab/MMLU-Pro", split="test")
    by = {}
    for r in ds:
        by.setdefault(r["category"], []).append(r)
    cats = sorted(by)
    per = max(1, n // len(cats)) if n else 0
    out = []
    for c in cats:
        for r in _sample(by[c], per, seed):
            out.append(item("mmlu_pro", r["question"], "mc", r["answer"], list(r["options"]), {"category": c}))
    return out


def load_math500(n, seed):
    from datasets import load_dataset
    ds = load_dataset("HuggingFaceH4/MATH-500", split="test")
    out = [item("math500", r["problem"], "math", r["answer"], meta={"level": r["level"], "subject": r["subject"]}) for r in ds]
    return _sample(out, n, seed)


def load_aime(n, seed):
    from datasets import load_dataset
    out = []
    for r in load_dataset("HuggingFaceH4/aime_2024", split="train"):
        out.append(item("aime", r["problem"], "num", str(int(r["answer"])), meta={"year": 2024}))
    for r in load_dataset("yentinglin/aime_2025", split="train"):
        out.append(item("aime", r["problem"], "num", str(int(r["answer"])), meta={"year": 2025}))
    return _sample(out, n, seed)


def _bbh_row(task, r):
    text = r["input"]
    tgt = r["target"].strip()
    m = re.search(r"\nOptions:\n(\(A\)[\s\S]*)$", text)
    if m and re.match(r"^\([A-Z]\)$", tgt):
        opts = [re.sub(r"^\([A-Z]\)\s*", "", l).strip() for l in m.group(1).strip().split("\n")]
        return item("bbh", text[: m.start()], "mc", tgt[1], opts, {"task": task})
    m = re.search(r"\nOptions:\n((?:- .*\n?)+)$", text)
    if m:
        labs = [l[2:].strip().lower() for l in m.group(1).strip().split("\n")]
        return item("bbh", text[: m.start()] + "\nAnswer with one of: " + ", ".join(labs) + ".", "label", tgt.lower(), meta={"task": task, "labels": labs})
    if task == "boolean_expressions":
        return item("bbh", "Evaluate the boolean expression: " + text, "label", tgt.lower(), meta={"task": task, "labels": ["true", "false"]})
    return item("bbh", text, "num", tgt, meta={"task": task})


def load_bbh(n, seed):
    from datasets import load_dataset
    per = max(1, n // len(BBH_TASKS)) if n else 0
    out = []
    for t in BBH_TASKS:
        rows = [_bbh_row(t, r) for r in load_dataset("lukaemon/bbh", t, split="test")]
        out.extend(_sample(rows, per, seed))
    return out


def load_musr(n, seed):
    from datasets import load_dataset
    splits = ["murder_mysteries", "object_placements", "team_allocation"]
    per = max(1, n // len(splits)) if n else 0
    out = []
    for s in splits:
        rows = []
        for r in load_dataset("TAUR-Lab/MuSR", split=s):
            ch = r["choices"]
            ch = list(ast.literal_eval(ch)) if isinstance(ch, str) else list(ch)
            rows.append(item("musr", r["narrative"] + "\n\n" + r["question"], "mc", LETTERS[int(r["answer_index"])], [str(c) for c in ch], {"task": s}))
        out.extend(_sample(rows, per, seed))
    return out


def load_livebench(n, seed):
    from datasets import load_dataset
    out = []
    for r in load_dataset("livebench/reasoning", split="test"):
        q = r["turns"][0]
        gt = r["ground_truth"]
        if r["task"] == "spatial":
            fmt = "num" if re.fullmatch(r"-?\d+", gt.strip()) else "label"
        else:
            fmt = "list"
        out.append(item("livebench", q, fmt, gt, meta={"task": r["task"], "release": str(r["livebench_release_date"])}))
    for r in load_dataset("livebench/math", split="test"):
        if r["task"] != "math_comp":
            continue
        gt = r["ground_truth"].strip()
        if re.fullmatch(r"\d{3}", gt):
            out.append(item("livebench", r["turns"][0], "num", str(int(gt)), meta={"task": "math_comp_aime", "release": str(r["livebench_release_date"])}))
        elif re.fullmatch(r"[A-E]", gt):
            out.append(item("livebench", r["turns"][0], "letter", gt, meta={"task": "math_comp_amc", "release": str(r["livebench_release_date"])}))
    out.sort(key=lambda x: x["qid"])
    return _sample(out, n, seed)


def load_fresh2026(n, seed):
    from datasets import load_dataset
    out = []
    for name, comp in (("MathArena/aime_2026", "AIME 2026"), ("MathArena/hmmt_feb_2026", "HMMT Feb 2026")):
        for r in load_dataset(name, split="train"):
            a = str(r["answer"]).strip().strip("'").replace("\\\\", "\\")
            out.append(item("fresh2026", r["problem"], "math", a, meta={"competition": comp, "release": "2026-02"}))
    return _sample(out, n, seed)


LOADERS = {
    "gsm8k": load_gsm8k,
    "mmlu": load_mmlu,
    "strategyqa": load_strategyqa,
    "commonsenseqa": load_commonsenseqa,
    "anli": load_anli,
    "gpqa_diamond": load_gpqa_diamond,
    "mmlu_pro": load_mmlu_pro,
    "math500": load_math500,
    "aime": load_aime,
    "bbh": load_bbh,
    "musr": load_musr,
    "livebench": load_livebench,
    "fresh2026": load_fresh2026,
}

DEFAULT_N = {
    "gsm8k": 300,
    "mmlu": 300,
    "strategyqa": 300,
    "commonsenseqa": 300,
    "anli": 300,
    "gpqa_diamond": 0,
    "mmlu_pro": 504,
    "math500": 0,
    "aime": 0,
    "bbh": 400,
    "musr": 300,
    "livebench": 0,
    "fresh2026": 0,
}


def build(benches, seed, out_path):
    allrows = []
    for b in benches:
        rows = LOADERS[b](DEFAULT_N[b], seed)
        print(f"{b:15s} {len(rows)}")
        allrows.extend(rows)
    seen = set()
    uniq = []
    for r in allrows:
        if r["qid"] in seen:
            continue
        seen.add(r["qid"])
        uniq.append(r)
    Path(out_path).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in uniq) + "\n", encoding="utf-8")
    print(f"total {len(uniq)} -> {out_path}")


if __name__ == "__main__":
    benches = sys.argv[1].split(",") if len(sys.argv) > 1 and sys.argv[1] != "all" else CLASSIC + MODERN
    out = sys.argv[2] if len(sys.argv) > 2 else "eval/ftx/data/items.jsonl"
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    build(benches, 42, out)
