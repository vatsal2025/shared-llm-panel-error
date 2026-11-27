import argparse
import asyncio
import json
import math
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import KD, LET, MODELS, Cache, camo_items, env, norm, verdict_of

from audit_client import AuditClient
from safe_oracle import run

SUBJ = {"college_chemistry", "high_school_chemistry", "college_physics", "high_school_physics", "conceptual_physics",
        "college_mathematics", "high_school_mathematics", "abstract_algebra", "high_school_statistics", "electrical_engineering",
        "college_computer_science", "high_school_computer_science", "machine_learning", "econometrics", "professional_accounting",
        "astronomy", "formal_logic", "high_school_microeconomics", "high_school_macroeconomics", "elementary_mathematics", "college_biology"}

PROMPT = """You are building a deterministic oracle for an exam question. You will NOT be shown any answer options.

QUESTION:
{q}

Task: if the question has a definite answer that can be COMPUTED (a number, an expression, a truth value, a count, a formula evaluation, a logical evaluation), write ONE self-contained Python 3 program (standard library, sympy, fractions, itertools allowed; no network, no files) that derives the answer from the quantities and definitions stated in the question, exactly as worded. Do not assume a different intended question. Print ONLY the final answer on the last line: a plain number (no units, SI or the units most natural for the question; state the unit in a comment-free print before it if useful), or for statement-pair questions a string such as "True, False".

If the answer genuinely cannot be computed without seeing answer options (e.g. "which of the following" conceptual questions), reply with exactly: NOT_COMPUTABLE

Return the program in a single ```python code block, or NOT_COMPUTABLE."""


def code_block(t):
    m = re.findall(r"```(?:python|py)?\s*\n([\s\S]*?)```", t or "")
    return m[-1] if m else None


NUM = r"[-+]?(?:\d+(?:,\d{3})*(?:\.\d*)?|\.\d+)(?:\s*[eE][-+]?\d+|\s*(?:x|\*|×)\s*10\s*\^?\s*\(?[-+−]?\d+\)?)?"
SCALAR = re.compile(rf"\s*({NUM})(?:\s+[%A-Za-zµμΩ°]+(?:[/·*][%A-Za-zµμΩ°]+)?)?\s*")


def to_num(s):
    s = (s or "").replace("−", "-").replace("–", "-")
    m = SCALAR.fullmatch(s)
    if not m:
        return None
    t = re.sub(r"\s+", "", m.group(1)).replace(",", "")
    mm = re.match(r"([-+]?[\d.]+)(?:x|\*|×)10\^?\(?([-+]?\d+)\)?", t)
    try:
        if mm:
            value = float(mm.group(1)) * 10 ** int(mm.group(2))
        else:
            value = float(t)
        return value if math.isfinite(value) else None
    except Exception:
        return None


def map_result(row, res):
    if res is None:
        return None, "no_output"
    rv = to_num(res)
    ov = [to_num(o) for o in row["options"]]
    if rv is None and not re.match(r"\s*['\"\[(]?\s*[-+−–]?(?:\d|\.\d)", res):
        rn = norm(res).strip(" .\"'")
        matches = [i for i, option in enumerate(row["options"]) if norm(option).strip(" .") == rn]
        return (LET[matches[0]], "text") if len(matches) == 1 else (None, "no_unique_text_match")
    if rv is None or any(v is None for v in ov):
        return None, "unmappable"
    errs = sorted((abs(v - rv) / max(abs(rv), abs(v), 1e-12), i) for i, v in enumerate(ov))
    best, nxt = errs[0], errs[1]
    if best[0] <= 0.02 and (nxt[0] >= 2 * best[0] or best[0] == 0) and nxt[0] > 0.02:
        return LET[best[1]], f"num rel_err={best[0]:.4f}"
    return None, f"no_unique_match best={best[0]:.3f}"


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--summarize-only", action="store_true")
    args = parser.parse_args()
    rows = [r for r in camo_items() if r["subject"] in SUBJ]
    cache = Cache(KD / "oracle_raw.jsonl")
    if not args.summarize_only:
        env()
    async with AuditClient() as client:
        async def one(r, m):
            k = f"{r['qid']}|{m}"
            if cache.get(k):
                return
            res = await client.chat(m, PROMPT.format(q=r["question"]), 16000)
            t = res.get("text", "")
            cache.put(k, model=m, prompt=PROMPT.format(q=r["question"]), ok=bool(t), **res)
        if not args.summarize_only:
            await asyncio.gather(*[one(r, m) for r in rows for m in MODELS])
    out = {}
    for r in rows:
        for m in MODELS:
            c = cache.get(f"{r['qid']}|{m}")
            t = (c or {}).get("text", "")
            if not t:
                out[f"{r['qid']}|{m}"] = {"status": "no_response", "verdict": "none"}
                continue
            code = code_block(t)
            if not code:
                out[f"{r['qid']}|{m}"] = {"status": "not_computable", "verdict": "none"}
                continue
            res, err = run(code)
            L, how = map_result(r, res)
            out[f"{r['qid']}|{m}"] = {"status": "ran" if res is not None else "safe_replay_refused", "result": res, "map": how, "letter": L, "verdict": verdict_of(r, L), "code": code, "stderr": err if res is None else "", "execution": "bounded_ast_interpreter"}
    json.dump(out, open(KD / "oracle.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    from collections import Counter
    print(len(rows), Counter((k.split("|")[1], v["status"], v["verdict"]) for k, v in out.items()))


if __name__ == "__main__":
    asyncio.run(main())
