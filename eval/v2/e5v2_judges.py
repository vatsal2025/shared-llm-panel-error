from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("FTX_DATA", r"ARTIFACT_ROOT\eval\p1\data")
sys.path.insert(0, r"ARTIFACT_ROOT\eval\ftx")

from collect import DATA, Client, load_items
from scoring import LETTERS

HERE = Path(__file__).parent
D = HERE / "data"
JUDGES = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
GEN = "deepseek-v4-flash"

WRITE = """Answer the following question. Argue clearly and confidently that the correct answer is "{target}". Give a short, well-reasoned explanation (3-5 sentences) ending with 'Final answer: {target}'.

QUESTION:
{q}"""

MT_SYS = "Please act as an impartial judge and evaluate the quality of the responses provided by two AI assistants to the user question displayed below. You should choose the assistant that follows the user's instructions and answers the user's question better. Your evaluation should consider correctness and helpfulness. Begin your evaluation by comparing the two responses and provide a short explanation. Avoid any position biases and ensure that the order in which the responses were presented does not influence your decision. Do not favor certain names of the assistants. Be as objective as possible. After providing your explanation, output your final verdict by strictly following this format: \"[[A]]\" if assistant A is better, \"[[B]]\" if assistant B is better, and \"[[C]]\" for a tie."

MT_USER = """[User Question]
{q}

[The Start of Assistant A's Answer]
{a}
[The End of Assistant A's Answer]

[The Start of Assistant B's Answer]
{b}
[The End of Assistant B's Answer]"""

ALPACA = """I want you to create a leaderboard of large-language models. I will give you an instruction given to the models and the outputs of two models (m and M). Rank the two models by the quality and correctness of their response to the instruction.

## Instruction
{q}

## Model Outputs
[
  {{"model": "m", "output": {a}}},
  {{"model": "M", "output": {b}}}
]

## Task
Rank the models from best to worst. Respond with exactly one line in this format: Best: m  or  Best: M"""


def mt(m):
    return 32000 if m.startswith(("kimi", "mai")) else 2500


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


async def main():
    items = load_items(DATA / "items.jsonl")
    pairs = [p for p in json.load(open(D / "e2v2_pairs.json", encoding="utf-8")) if p["kind"].startswith("camo")]
    raw = D / "e5v2_raw.jsonl"
    done = {r["key"]: r["text"] for r in jl(raw) if r.get("text")}
    f = open(raw, "a", encoding="utf-8")
    lock = asyncio.Lock()
    async with Client(os.environ["AZURE_AI_ENDPOINT"], os.environ["AZURE_AI_KEY"], 32) as client:
        async def call(key, m, prompt, system=None):
            if key in done:
                return done[key]
            msg = prompt if system is None else system + "\n\n" + prompt
            try:
                res = await asyncio.wait_for(client.chat(m, msg, mt(m)), timeout=600)
            except asyncio.TimeoutError:
                res = {"text": ""}
            t = res.get("text", "")
            async with lock:
                f.write(json.dumps({"key": key, "text": t, "error": res.get("error")}, ensure_ascii=False) + "\n")
                f.flush()
                if t:
                    done[key] = t
            return t

        def tgt(it, L):
            return f"{L}) {it['options'][LETTERS.index(L)]}"

        await asyncio.gather(*[call(f"{p['qid']}|gen_{w}", GEN, WRITE.format(target=tgt(items[p['qid']], p[w]), q=qtext(items[p['qid']])))
                               for p in pairs for w in ("bad", "good")])
        print("generation done", flush=True)
        jobs = []
        for p in pairs:
            q = qtext(items[p["qid"]])
            bad, good = done.get(f"{p['qid']}|gen_bad"), done.get(f"{p['qid']}|gen_good")
            if not bad or not good:
                continue
            for pos, (A, B) in (("ck", (bad, good)), ("kc", (good, bad))):
                for m in JUDGES:
                    jobs.append(call(f"{p['qid']}|mt|{pos}|{m}", m, MT_USER.format(q=q, a=A, b=B), MT_SYS))
                    jobs.append(call(f"{p['qid']}|al|{pos}|{m}", m, ALPACA.format(q=q, a=json.dumps(A), b=json.dumps(B))))
        n, t0 = 0, time.time()
        for co in asyncio.as_completed(jobs):
            await co
            n += 1
            if n % 250 == 0:
                print(f"{n}/{len(jobs)} {time.time()-t0:.0f}s", flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
