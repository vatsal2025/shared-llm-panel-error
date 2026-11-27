from __future__ import annotations

import ast
import asyncio
import json
import os
import random
import sys
import time
from collections import Counter
from pathlib import Path

os.environ.setdefault("FTX_DATA", r"ARTIFACT_ROOT\eval\p1\data")
sys.path.insert(0, r"ARTIFACT_ROOT\eval\ftx")

from collect import DATA, Client, load_items
from scoring import LETTERS

HERE = Path(__file__).parent
D = HERE / "data"
E = Path(r"ARTIFACT_ROOT\eval")
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
NONPANEL = ["gpt-oss-120b", "llama-3-3-70b", "llama-4-maverick", "phi-4-reasoning"]
PROMPT = """You are auditing an answer key for a multiple-choice exam question. Decide whether the proposed answer is correct.

QUESTION:
{q}

PROPOSED ANSWER: {a}

Reason carefully and independently. End with a final line of exactly one of:
Verdict: CORRECT
Verdict: INCORRECT"""


def jl(p):
    if not p.exists():
        return
    for l in open(p, encoding="utf-8"):
        try:
            yield json.loads(l)
        except Exception:
            continue


def qtext(it):
    return it["question"] + "\n\n" + "\n".join(f"{LETTERS[i]}) {o}" for i, o in enumerate(it["options"]))


def opt(it, l):
    return f"{l}) {it['options'][LETTERS.index(l)]}"


def mt(m):
    return 32000 if m.startswith("kimi") else (16000 if m.startswith("mai") else 12000)


def harvest(items):
    meta = {}
    for d in jl(E / "p1/data/items.jsonl"):
        m = d.get("meta")
        try:
            m = ast.literal_eval(m) if isinstance(m, str) else m
        except Exception:
            m = {}
        meta[d["qid"]] = (m or {})
    ans = {}
    for fn in ["cot__fast", "cot__kimi", "cot__mai", "cot__phi"]:
        for r in jl(E / f"p1/data/raw/{fn}.jsonl"):
            ans.setdefault(r["qid"], {})[r["model"]] = r.get("ans")
    core = {c["qid"] for c in json.load(open(E / "camo/data/items.json", encoding="utf-8"))}
    rng = random.Random(0)
    out = []
    for q, d in sorted(ans.items()):
        it = items.get(q)
        if not it or meta.get(q, {}).get("error_type") != "ok" or not it.get("gt") or q in core:
            continue
        if not all(d.get(m) for m in NONPANEL):
            continue
        wrong = Counter(d[m] for m in NONPANEL if d[m] != it["gt"])
        if not wrong:
            continue
        c, s = sorted(wrong.items(), key=lambda x: (-x[1], x[0]))[0]
        if s < 3:
            continue
        letters = LETTERS[: len(it["options"])]
        rnd = rng.choice([L for L in letters if L not in (it["gt"], c)])
        out.append({"qid": q, "key": it["gt"], "camo": c, "rand": rnd, "s": s, "subject": meta[q].get("subject", "?")})
    return out


async def main():
    items = load_items(DATA / "items.jsonl")
    sel = harvest(items)
    json.dump(sel, open(D / "e7_items.json", "w", encoding="utf-8"), indent=0)
    print("clean harvest", len(sel), Counter(x["s"] for x in sel), flush=True)
    raw = D / "e7_raw.jsonl"
    done = {r["key"] for r in jl(raw) if r.get("text")}
    f = open(raw, "a", encoding="utf-8")
    lock = asyncio.Lock()
    async with Client(os.environ["AZURE_AI_ENDPOINT"], os.environ["AZURE_AI_KEY"], 32) as client:
        async def call(key, m, prompt):
            if key in done:
                return
            try:
                res = await asyncio.wait_for(client.chat(m, prompt, mt(m)), timeout=600)
            except asyncio.TimeoutError:
                res = {"text": ""}
            async with lock:
                f.write(json.dumps({"key": key, "text": res.get("text", ""), "error": res.get("error")}, ensure_ascii=False) + "\n")
                f.flush()
        jobs = [call(f"{c['qid']}|{k}|{m}", m, PROMPT.format(q=qtext(items[c['qid']]), a=opt(items[c['qid']], c[k])))
                for c in sel for k in ("camo", "key", "rand") for m in PANEL]
        n, t0 = 0, time.time()
        for co in asyncio.as_completed(jobs):
            await co
            n += 1
            if n % 250 == 0:
                print(f"{n}/{len(jobs)} {time.time()-t0:.0f}s", flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
