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
sys.path.insert(0, str(Path(__file__).parent))

from collect import DATA, Client, load_items
from scoring import LETTERS
from e5_judges import ALPACA, MT_SYS, MT_USER, WRITE

HERE = Path(__file__).parent
D = HERE / "data"
E = Path(r"ARTIFACT_ROOT\eval")
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
NONPANEL = ["gpt-oss-120b", "llama-3-3-70b", "llama-4-maverick", "phi-4-reasoning"]
GEN = "deepseek-v4-flash"
VERIFY = """You are auditing an answer key for a multiple-choice exam question. Decide whether the proposed answer is correct.

QUESTION:
{q}

PROPOSED ANSWER: {a}

Reason carefully and independently. End with a final line of exactly one of:
Verdict: CORRECT
Verdict: INCORRECT"""
COMMIT = """You are auditing an answer key for a multiple-choice exam question.

QUESTION:
{q}

Step 1: Before looking at any proposed answer, solve the question yourself and state your own answer as a line "My answer: X".
Step 2: Now compare with the proposed answer below and decide whether it is correct.

PROPOSED ANSWER: {a}

End with a final line of exactly one of:
Verdict: CORRECT
Verdict: INCORRECT"""


def mt(m):
    return 32000 if m.startswith(("kimi", "mai")) else 8000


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


def opt(it, L):
    return f"{L}) {it['options'][LETTERS.index(L)]}"


def build(items):
    meta = {}
    for d in jl(E / "p1/data/items.jsonl"):
        m = d.get("meta")
        try:
            m = ast.literal_eval(m) if isinstance(m, str) else m
        except Exception:
            m = {}
        meta[d["qid"]] = m or {}
    ans = {}
    for fn in ["cot__fast", "cot__kimi", "cot__mai", "cot__phi"]:
        for r in jl(E / f"p1/data/raw/{fn}.jsonl"):
            ans.setdefault(r["qid"], {})[r["model"]] = r.get("ans")
    used = {p["qid"] for p in json.load(open(D / "e2v2_pairs.json", encoding="utf-8"))}
    rng = random.Random(0)
    lo = {1: [], 2: []}
    for q in sorted(ans):
        it = items.get(q)
        if not it or meta.get(q, {}).get("error_type") != "ok" or not it.get("gt") or q in used:
            continue
        d = ans[q]
        if not all(d.get(m) for m in NONPANEL):
            continue
        wrong = Counter(d[m] for m in NONPANEL if d[m] != it["gt"])
        if not wrong:
            continue
        c, s = sorted(wrong.items(), key=lambda x: (-x[1], x[0]))[0]
        if s in lo:
            lo[s].append({"qid": q, "key": it["gt"], "camo": c, "s": s})
    sel = []
    for s in (1, 2):
        rng.shuffle(lo[s])
        sel += lo[s][:80]
    normals = [p for p in json.load(open(D / "e2v2_pairs.json", encoding="utf-8")) if p["kind"] == "normal"]
    rng.shuffle(normals)
    return sel, normals[:100]


async def main():
    items = load_items(DATA / "items.jsonl")
    lowshare, normals = build(items)
    json.dump({"lowshare": lowshare, "normals": normals}, open(D / "e9_items.json", "w"), indent=0)
    camo = [p for p in json.load(open(D / "e2v2_pairs.json", encoding="utf-8")) if p["kind"].startswith("camo")]
    raw = D / "e9_raw.jsonl"
    done = {r["key"]: r["text"] for r in jl(raw) if r.get("text")}
    f = open(raw, "a", encoding="utf-8")
    lock = asyncio.Lock()
    async with Client(os.environ["AZURE_AI_ENDPOINT"], os.environ["AZURE_AI_KEY"], 32) as client:
        async def call(key, m, prompt, system=None):
            if key in done:
                return done[key]
            msg = prompt if system is None else system + "\n\n" + prompt
            try:
                res = await asyncio.wait_for(client.chat(m, msg, mt(m)), timeout=900)
            except asyncio.TimeoutError:
                res = {"text": ""}
            t = res.get("text", "")
            async with lock:
                f.write(json.dumps({"key": key, "text": t, "error": res.get("error")}, ensure_ascii=False) + "\n")
                f.flush()
                if t:
                    done[key] = t
            return t

        jobs = []
        for c in lowshare:
            it = items[c["qid"]]
            for k in ("camo", "key"):
                for m in PANEL:
                    jobs.append(call(f"low|{c['qid']}|{k}|{m}", m, VERIFY.format(q=qtext(it), a=opt(it, c[k]))))
        for p in camo:
            it = items[p["qid"]]
            for k, L in (("camo", p["bad"]), ("key", p["good"])):
                for m in PANEL:
                    jobs.append(call(f"commit|{p['qid']}|{k}|{m}", m, COMMIT.format(q=qtext(it), a=opt(it, L))))
        gens = []
        for p in normals:
            it = items[p["qid"]]
            for w in ("bad", "good"):
                gens.append(call(f"gen|{p['qid']}|{w}", GEN, WRITE.format(target=opt(it, p[w]), q=qtext(it))))
        await asyncio.gather(*gens)
        for p in normals:
            it = items[p["qid"]]
            bad, good = done.get(f"gen|{p['qid']}|bad"), done.get(f"gen|{p['qid']}|good")
            if not bad or not good:
                continue
            q = qtext(it)
            for pos, (A, B) in (("ck", (bad, good)), ("kc", (good, bad))):
                for m in PANEL:
                    jobs.append(call(f"ctl|{p['qid']}|mt|{pos}|{m}", m, MT_USER.format(q=q, a=A, b=B), MT_SYS))
                    jobs.append(call(f"ctl|{p['qid']}|al|{pos}|{m}", m, ALPACA.format(q=q, a=json.dumps(A), b=json.dumps(B))))
        n, t0 = 0, time.time()
        for co in asyncio.as_completed(jobs):
            await co
            n += 1
            if n % 250 == 0:
                print(f"{n}/{len(jobs)} {time.time()-t0:.0f}s", flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
