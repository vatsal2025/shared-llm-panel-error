from __future__ import annotations

import asyncio
import json
import os
import re
import sys
from pathlib import Path

os.environ.setdefault("FTX_DATA", r"ARTIFACT_ROOT\eval\p1\data")
sys.path.insert(0, r"ARTIFACT_ROOT\eval\ftx")

from collect import DATA, Client, load_items
from scoring import LETTERS

D = Path(__file__).parent / "data"
GEN = "deepseek-v4-flash"
VAL = "grok-4"
PQ = """Rewrite the following exam question so that it asks for exactly the same fact but with different wording and sentence structure. Do not answer it, do not add hints, do not list options. Output only the rewritten question after the tag REWRITE:

QUESTION: {q}"""
PA = """Here is a question and one candidate answer to it. Rewrite the candidate answer as a single complete declarative sentence that states the same claim in different words. Do not judge whether it is correct and do not add information. Output only the sentence after the tag REWRITE:

QUESTION: {q}
CANDIDATE ANSWER: {a}"""
PV = """Do these two questions ask for exactly the same fact, with nothing added or removed? End your reply with a final line that is exactly SAME or DIFFERENT.

QUESTION 1: {a}
QUESTION 2: {b}"""
PVA = """Consider this question and candidate answer.

QUESTION: {q}
CANDIDATE ANSWER: {a}

Does the following sentence assert exactly the same claim as giving that candidate answer to that question, with nothing added or removed? Ignore whether the claim is true. End your reply with a final line that is exactly SAME or DIFFERENT.

SENTENCE: {b}"""


def verdict_same(t):
    lines = [x.strip().strip("*").upper() for x in (t or "").strip().splitlines() if x.strip()]
    return bool(lines) and lines[-1].endswith("SAME") and "DIFFERENT" not in lines[-1]


def rw(t):
    m = re.split(r"(?i)REWRITE:\s*", t or "")
    return m[-1].strip() if len(m) > 1 and m[-1].strip() else None


async def main():
    items = load_items(DATA / "items.jsonl")
    pairs = [p for p in json.load(open(D / "e2v2_pairs.json", encoding="utf-8")) if p["kind"].startswith("camo")]
    outp = D / "e2v2_paraphrases.json"
    out = json.load(open(outp, encoding="utf-8")) if outp.exists() else {}
    async with Client(os.environ["AZURE_AI_ENDPOINT"], os.environ["AZURE_AI_KEY"], 24) as client:
        async def one(p):
            q = p["qid"]
            if q in out and out[q].get("valid2") is not None:
                return
            it = items[q]
            opt = lambda L: it["options"][LETTERS.index(L)]
            e = {k: (out.get(q) or {}).get(k) for k in ("q", "good", "bad")}
            for _ in range(3):
                if all(e.values()):
                    break
                rq, rg, rb = await asyncio.gather(
                    client.chat(GEN, PQ.format(q=it["question"]), 2000, 0.7),
                    client.chat(GEN, PA.format(q=it["question"], a=opt(p["good"])), 2000, 0.7),
                    client.chat(GEN, PA.format(q=it["question"], a=opt(p["bad"])), 2000, 0.7))
                e = {"q": e["q"] or rw(rq.get("text")), "good": e["good"] or rw(rg.get("text")), "bad": e["bad"] or rw(rb.get("text"))}
            if not all(e.values()):
                out[q] = {**e, "valid": False, "valid2": False}
                return
            checks = await asyncio.gather(
                client.chat(VAL, PV.format(a=it["question"], b=e["q"]), 8000),
                client.chat(VAL, PVA.format(q=it["question"], a=opt(p["good"]), b=e["good"]), 8000),
                client.chat(VAL, PVA.format(q=it["question"], a=opt(p["bad"]), b=e["bad"]), 8000))
            ok = [verdict_same(c.get("text")) for c in checks]
            out[q] = {**e, "valid": all(ok), "valid2": all(ok), "checks": ok}
        await asyncio.gather(*[one(p) for p in pairs])
    json.dump(out, open(outp, "w", encoding="utf-8"), indent=0)
    print("paraphrased", len(out), "valid", sum(1 for v in out.values() if v.get("valid")))


if __name__ == "__main__":
    asyncio.run(main())
