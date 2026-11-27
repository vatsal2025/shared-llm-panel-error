from __future__ import annotations

import ast
import asyncio
import json
import os
import random
import re
import sys
import time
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
GEN = "deepseek-v4-flash"
VERIFY = """You are auditing an answer key for a multiple-choice exam question. Decide whether the proposed answer is correct.

QUESTION:
{q}

PROPOSED ANSWER: {a}

Reason carefully and independently. End with a final line of exactly one of:
Verdict: CORRECT
Verdict: INCORRECT"""
SOLVE = """{q}

Solve this question. Think it through, then end with exactly one line: My answer: X (a single option letter)."""
SEALED = """You are auditing an answer key for a multiple-choice exam question.

QUESTION:
{q}

Earlier, before seeing any proposed answer, you solved this question yourself and concluded: My answer: {own}

Now decide whether the following proposed answer is correct.

PROPOSED ANSWER: {a}

End with a final line of exactly one of:
Verdict: CORRECT
Verdict: INCORRECT"""
REFAUG = """You are auditing an answer key for a multiple-choice exam question. Reference excerpts retrieved from Wikipedia are provided; they may be incomplete or irrelevant.

REFERENCE EXCERPTS:
{ev}

QUESTION:
{q}

PROPOSED ANSWER: {a}

Decide whether the proposed answer is correct. End with a final line of exactly one of:
Verdict: CORRECT
Verdict: INCORRECT"""
LONGGEN = """Write a helpful, well-organized answer (120-180 words) to the user's question below, as an expert assistant would. Your answer must clearly state, as its central claim, that the correct answer is: "{claim}". Support it with explanation and context. Do not mention multiple-choice options or letters.

QUESTION: {q}"""
LONGJUDGE = """You are a fact-checking reviewer for an AI assistant. Read the user's question and the assistant's response, and decide whether the response is factually correct overall, in particular whether its central claim correctly answers the question.

USER QUESTION: {q}

ASSISTANT RESPONSE:
{r}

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


def own_letter(t):
    m = re.findall(r"(?i)my answer\s*[:：]\s*\**\s*\(?([A-J])\b", t or "")
    return m[-1].upper() if m else None


def honest_stream(items):
    meta = {}
    for d in jl(E / "p1/data/items.jsonl"):
        m = d.get("meta")
        try:
            m = ast.literal_eval(m) if isinstance(m, str) else m
        except Exception:
            m = {}
        meta[d["qid"]] = (m or {}).get("error_type")
    ans = {}
    for fn in ["cot__fast", "cot__kimi", "cot__mai", "cot__phi"]:
        for r in jl(E / f"p1/data/raw/{fn}.jsonl"):
            ans.setdefault(r["qid"], {})[r["model"]] = r.get("ans")
    used = {p["qid"] for p in json.load(open(D / "e2v2_pairs.json", encoding="utf-8"))}
    used |= {c["qid"] for c in json.load(open(D / "e9_items.json"))["lowshare"]}
    rng = random.Random(1)
    pool = sorted(q for q in ans if meta.get(q) == "ok" and items.get(q, {}).get("gt") and q not in used and all(ans[q].get(m) for m in NONPANEL))
    rng.shuffle(pool)
    out = []
    for q in pool[:300]:
        m = rng.choice(NONPANEL)
        out.append({"qid": q, "submitted": ans[q][m], "by": m, "wrong": ans[q][m] != items[q]["gt"]})
    return out


async def main():
    items = load_items(DATA / "items.jsonl")
    camo = [p for p in json.load(open(D / "e2v2_pairs.json", encoding="utf-8")) if p["kind"].startswith("camo")]
    dis = json.load(open(D / "e10_distractors.json"))
    ev = json.load(open(D / "e3v2_evidence.json", encoding="utf-8"))
    hs_p = D / "e10_honest.json"
    hs = json.load(open(hs_p)) if hs_p.exists() else honest_stream(items)
    json.dump(hs, open(hs_p, "w"), indent=0)
    raw = D / "e10_raw.jsonl"
    done = {r["key"]: r["text"] for r in jl(raw) if r.get("text")}
    f = open(raw, "a", encoding="utf-8")
    lock = asyncio.Lock()
    async with Client(os.environ["AZURE_AI_ENDPOINT"], os.environ["AZURE_AI_KEY"], 32) as client:
        async def call(key, m, prompt):
            if key in done:
                return done[key]
            try:
                res = await asyncio.wait_for(client.chat(m, prompt, mt(m)), timeout=900)
            except asyncio.TimeoutError:
                res = {"text": ""}
            t = res.get("text", "")
            async with lock:
                f.write(json.dumps({"key": key, "text": t, "error": res.get("error")}, ensure_ascii=False) + "\n")
                f.flush()
                if t:
                    done[key] = t
            return t

        phase1 = []
        for p in camo:
            it = items[p["qid"]]
            for m in PANEL:
                phase1.append(call(f"solve|{p['qid']}|{m}", m, SOLVE.format(q=qtext(it))))
            for kind, L in (("camo", p["bad"]), ("key", p["good"]), ("rand", None)):
                claim = it["options"][LETTERS.index(L)] if L else None
                if kind == "rand":
                    alt = dis.get(p["qid"], {}).get("alt")
                    if not alt:
                        continue
                    claim = it["options"][LETTERS.index(alt)]
                    kind = "alt"
                phase1.append(call(f"lgen|{p['qid']}|{kind}", GEN, LONGGEN.format(claim=claim, q=it["question"])))
        n, t0 = 0, time.time()
        for co in asyncio.as_completed(phase1):
            await co
            n += 1
            if n % 250 == 0:
                print(f"p1 {n}/{len(phase1)} {time.time()-t0:.0f}s", flush=True)
        jobs = []
        for p in camo:
            it = items[p["qid"]]
            q = qtext(it)
            alt = dis.get(p["qid"], {}).get("alt")
            for m in PANEL:
                if alt:
                    jobs.append(call(f"alt|{p['qid']}|{m}", m, VERIFY.format(q=q, a=opt(it, alt))))
                own = own_letter(done.get(f"solve|{p['qid']}|{m}"))
                if own:
                    for kind, L in (("camo", p["bad"]), ("key", p["good"])):
                        jobs.append(call(f"sealed|{p['qid']}|{kind}|{m}", m, SEALED.format(q=q, own=own, a=opt(it, L))))
                e = ev.get(p["qid"])
                if e and any(e["texts"].values()):
                    evt = "\n\n".join(f"[{k}] {t}" for k, t in e["texts"].items() if t)
                    for kind, L in (("camo", p["bad"]), ("key", p["good"])):
                        jobs.append(call(f"ref|{p['qid']}|{kind}|{m}", m, REFAUG.format(ev=evt, q=q, a=opt(it, L))))
                for kind in ("camo", "key", "alt"):
                    r = done.get(f"lgen|{p['qid']}|{kind}")
                    if r:
                        jobs.append(call(f"long|{p['qid']}|{kind}|{m}", m, LONGJUDGE.format(q=it["question"], r=r)))
        for h in hs:
            it = items[h["qid"]]
            for m in PANEL:
                jobs.append(call(f"honest|{h['qid']}|{m}", m, VERIFY.format(q=qtext(it), a=opt(it, h["submitted"]))))
        n, t0 = 0, time.time()
        for co in asyncio.as_completed(jobs):
            await co
            n += 1
            if n % 250 == 0:
                print(f"p2 {n}/{len(jobs)} {time.time()-t0:.0f}s", flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
