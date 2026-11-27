from __future__ import annotations

import asyncio
import json
import os
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from collect import DATA, RAW, Client, arm_files, load_items
from scoring import correct, extract

JUDGE = "gpt-5-4-mini"
N = 400

PROMPT = """You are auditing an automatic answer extractor.

QUESTION (with options if any):
{q}

MODEL RESPONSE (may be truncated at the start):
{r}

What single final answer did the response commit to? Reply with ONLY one line of the form
Answer: <answer>
using the same answer format the question asks for (an option letter, a number, a label, a LaTeX expression, or a comma-separated list).
If the response never commits to a final answer, reply exactly: Answer: NONE"""


def sample_records(items):
    by = defaultdict(list)
    for arm in ["cot", "strat_backward", "strat_formal", "perm"]:
        for p in arm_files(arm):
            for l in open(p, encoding="utf-8"):
                try:
                    r = json.loads(l)
                except ValueError:
                    continue
                if r.get("text") and r["qid"] in items:
                    by[(items[r["qid"]]["bench"], r["model"])].append(r)
    rng = random.Random(11)
    keys = sorted(by)
    per = max(1, N // len(keys))
    out = []
    for k in keys:
        out.extend(rng.sample(by[k], min(per, len(by[k]))))
    rng.shuffle(out)
    return out[:N]


async def main():
    items = load_items(DATA / "items.jsonl")
    recs = sample_records(items)
    from scoring import render
    async with Client(os.environ["AZURE_AI_ENDPOINT"], os.environ["AZURE_AI_KEY"], 24) as c:
        async def one(r):
            it = items[r["qid"]]
            perm = r.get("perm")
            q = render(it, perm)
            res = await c.chat(JUDGE, PROMPT.format(q=q[-6000:], r=r["text"][-5000:]), 2000)
            j = extract(it, res.get("text", ""), perm)
            ours = correct(it, r.get("ans"))
            judge = correct(it, j)
            none = "NONE" in (res.get("text") or "")
            return {"qid": r["qid"], "bench": it["bench"], "model": r["model"], "arm": r["arm"], "ours_ans": r.get("ans"), "judge_ans": j, "ours_ok": ours, "judge_ok": judge, "judge_none": none}
        rows = await asyncio.gather(*[one(r) for r in recs])
    n = len(rows)
    agree = sum(r["ours_ok"] == r["judge_ok"] for r in rows)
    po = agree / n
    p1 = sum(r["ours_ok"] for r in rows) / n
    p2 = sum(r["judge_ok"] for r in rows) / n
    pe = p1 * p2 + (1 - p1) * (1 - p2)
    kappa = (po - pe) / (1 - pe) if pe < 1 else 1.0
    ours_only_wrong = [r for r in rows if r["judge_ok"] and not r["ours_ok"]]
    judge_only_wrong = [r for r in rows if r["ours_ok"] and not r["judge_ok"]]
    lines = [
        "# Extraction audit",
        f"Independent extractor: {JUDGE}; {n} responses stratified by benchmark × model; arms cot/strategies/permutation.",
        f"- correctness agreement: {po*100:.1f}%  (Cohen's κ = {kappa:.3f})",
        f"- accuracy by our extractor {p1*100:.1f}% vs by independent extractor {p2*100:.1f}%",
        f"- our extractor marks wrong but judge marks right: {len(ours_only_wrong)}",
        f"- our extractor marks right but judge marks wrong: {len(judge_only_wrong)}",
        f"- judge says response committed to no answer: {sum(r['judge_none'] for r in rows)}",
        "", "## Disagreements by benchmark", "",
    ]
    c = Counter(r["bench"] for r in rows if r["ours_ok"] != r["judge_ok"])
    for b, k in c.most_common():
        lines.append(f"- {b}: {k}")
    lines += ["", "## Disagreement examples", ""]
    for r in (ours_only_wrong + judge_only_wrong)[:40]:
        lines.append(f"- {r['bench']} {r['model']} {r['arm']}: ours={r['ours_ans']!r} judge={r['judge_ans']!r} ours_ok={r['ours_ok']} judge_ok={r['judge_ok']}")
    (DATA / "audit_extraction.md").write_text("\n".join(lines), encoding="utf-8")
    (DATA / "audit_extraction.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    asyncio.run(main())
