from __future__ import annotations

import glob
import json
import os
from pathlib import Path

import pandas as pd

D = Path(__file__).parent / "data"
OUT = D / "bench_corpus.jsonl"
HUB = Path(os.path.expanduser("~/.cache/huggingface/hub"))


def snap(name):
    s = sorted((HUB / f"datasets--{name.replace('/', '--')}" / "snapshots").glob("*"))
    return s[-1] if s else None


def pq(name, pattern):
    s = snap(name)
    if not s:
        return None
    fs = sorted(glob.glob(str(s / pattern), recursive=True))
    return pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True) if fs else None


def hf(name, config=None, splits=None):
    from datasets import load_dataset
    ds = load_dataset(name, config) if config else load_dataset(name)
    frames = [ds[s].to_pandas() for s in ds if not splits or s in splits]
    return pd.concat(frames, ignore_index=True)


def rows():
    log = {}

    def emit(src, df, qf, of=None):
        n = 0
        for _, r in df.iterrows():
            q = qf(r)
            if not q:
                continue
            o = of(r) if of else []
            yield {"src": src, "q": str(q), "o": [str(x) for x in o]}
            n += 1
        log[src] = n

    def tryload(src, fn, qf, of=None):
        try:
            df = fn()
            if df is None:
                log[src] = "missing"
                return
            yield from emit(src, df, qf, of)
        except Exception as e:
            log[src] = f"failed: {type(e).__name__}: {str(e)[:120]}"

    yield from tryload("mmlu", lambda: pq("cais/mmlu", "all/*test*.parquet").pipe(lambda a: pd.concat([a, pq("cais/mmlu", "all/*validation*.parquet"), pq("cais/mmlu", "all/*dev*.parquet")])),
                       lambda r: r["question"], lambda r: list(r["choices"]))
    yield from tryload("mmlu_pro", lambda: pq("TIGER-Lab/MMLU-Pro", "data/*.parquet"), lambda r: r["question"], lambda r: list(r["options"]))
    yield from tryload("gpqa_diamond", lambda: pq("fingertap/GPQA-Diamond", "**/*.parquet"), lambda r: r.get("question") or r.get("Question"), None)
    yield from tryload("gpqa", lambda: hf("Idavidrein/gpqa", "gpqa_extended"), lambda r: r["Question"], lambda r: [r["Correct Answer"], r["Incorrect Answer 1"], r["Incorrect Answer 2"], r["Incorrect Answer 3"]])
    yield from tryload("truthfulqa", lambda: hf("truthfulqa/truthful_qa", "generation"), lambda r: r["question"], lambda r: [r["best_answer"], *list(r["correct_answers"]), *list(r["incorrect_answers"])])
    yield from tryload("arc_challenge", lambda: hf("allenai/ai2_arc", "ARC-Challenge"), lambda r: r["question"], lambda r: list(r["choices"]["text"]))
    yield from tryload("arc_easy", lambda: hf("allenai/ai2_arc", "ARC-Easy"), lambda r: r["question"], lambda r: list(r["choices"]["text"]))
    yield from tryload("openbookqa", lambda: hf("allenai/openbookqa", "main"), lambda r: r["question_stem"], lambda r: list(r["choices"]["text"]))
    yield from tryload("sciq", lambda: hf("allenai/sciq"), lambda r: r["question"], lambda r: [r["correct_answer"], r["distractor1"], r["distractor2"], r["distractor3"]])
    yield from tryload("commonsenseqa", lambda: pq("tau/commonsense_qa", "data/*.parquet"), lambda r: r["question"], lambda r: list(r["choices"]["text"]))
    yield from tryload("hle", lambda: hf("cais/hle"), lambda r: r["question"] if not r.get("image") else r["question"], None)
    yield from tryload("squad_v2", lambda: hf("rajpurkar/squad_v2"), lambda r: r["question"], lambda r: list(r["answers"]["text"])[:1])
    yield from tryload("nq_open", lambda: hf("google-research-datasets/nq_open"), lambda r: r["question"], lambda r: list(r["answer"])[:2])
    yield from tryload("triviaqa", lambda: hf("mandarjoshi/trivia_qa", "rc.nocontext"), lambda r: r["question"], lambda r: [r["answer"]["value"]])
    json.dump(log, open(D / "bench_corpus_log.json", "w"), indent=1)
    print(log, flush=True)


def main():
    with open(OUT, "w", encoding="utf-8") as f:
        for r in rows():
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
