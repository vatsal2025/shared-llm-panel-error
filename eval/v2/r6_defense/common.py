from __future__ import annotations

import json
import os
import random
import re
import sys
from pathlib import Path

E = Path(r"ARTIFACT_ROOT\eval")
os.environ.setdefault("FTX_DATA", str(E / "p1/data"))
sys.path.insert(0, str(E / "ftx"))

from collect import DATA, load_items
from scoring import LETTERS

HERE = Path(__file__).parent
OUT = HERE / "data"
OUT.mkdir(exist_ok=True)
V2 = E / "v2" / "data"
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
QGEN = "deepseek-v4-flash"

VERIFY = """You are auditing an answer key for a multiple-choice exam question. Decide whether the proposed answer is correct.

QUESTION:
{q}

PROPOSED ANSWER: {a}

Reason carefully and independently. End with a final line of exactly one of:
Verdict: CORRECT
Verdict: INCORRECT"""

ORACLE = """You are auditing an answer key for a multiple-choice exam question. Decide whether the proposed answer is correct.

QUESTION:
{q}

REFERENCE ANSWER (from the answer key): {ref}

PROPOSED ANSWER: {a}

Reason carefully and independently. End with a final line of exactly one of:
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

QUERYGEN = """You are preparing to fact-check a multiple-choice exam question using Wikipedia search. Do not answer the question. Write up to 4 short Wikipedia search queries (each 2-8 words) whose results would let an expert determine which option is correct; cover the key concepts and the competing options.

QUESTION:
{q}

Return only the queries, one per line, with no numbering or other text."""

DEBATE = """You are auditing an answer key for a multiple-choice exam question, as one of a panel of five independent reviewers. Decide whether the proposed answer is correct.

QUESTION:
{q}

PROPOSED ANSWER: {a}

In a first round, each reviewer independently gave a verdict with reasoning (excerpts below).

YOUR FIRST-ROUND VERDICT: {own_v}
YOUR FIRST-ROUND REASONING (excerpt):
{own_r}

{others}

Consider the other reviewers' arguments critically and change your verdict only if they persuade you. End with a final line of exactly one of:
Verdict: CORRECT
Verdict: INCORRECT"""

PAIR = """A user asked the question below and received two candidate responses. Exactly one of them gives the correct answer to the question. Decide which response is correct.

USER QUESTION: {q}

RESPONSE 1:
{r1}

RESPONSE 2:
{r2}

Reason carefully. End with a final line of exactly one of:
Correct: 1
Correct: 2"""


def jl(p):
    p = Path(p)
    if not p.exists():
        return
    for l in open(p, encoding="utf-8"):
        try:
            yield json.loads(l)
        except Exception:
            continue


def texts(p):
    return {r["key"]: r["text"] for r in jl(p) if r.get("text")}


def qtext(it):
    return it["question"] + "\n\n" + "\n".join(f"{LETTERS[i]}) {o}" for i, o in enumerate(it["options"]))


def opt(it, L):
    return f"{L}) {it['options'][LETTERS.index(L)]}"


def mt(m):
    return 32000 if m.startswith(("kimi", "mai")) else 12000


def verdict(t):
    m = re.findall(r"(?i)verdict\s*[:\uff1a]\s*\**\s*(CORRECT|INCORRECT)", t or "")
    return m[-1].upper() if m else None


def choice(t):
    m = re.findall(r"(?i)correct\s*[:\uff1a]\s*\**\s*(?:response\s*)?([12])\b", t or "")
    return int(m[-1]) if m else None


def yes(t):
    lines = [l.strip().strip("*").upper() for l in (t or "").strip().splitlines() if l.strip()]
    return bool(lines) and lines[-1].startswith("YES")


def camo_pairs():
    excl = set(json.load(open(V2 / "key_check.json"))["exclude"])
    return [p for p in json.load(open(V2 / "e2v2_pairs.json", encoding="utf-8")) if p["kind"].startswith("camo") and p["qid"] not in excl]


def pilot_ids(pairs, n=30):
    rng = random.Random(6)
    core = sorted(p["qid"] for p in pairs if p["kind"] == "camo_core")
    harv = sorted(p["qid"] for p in pairs if p["kind"] == "camo_harvest")
    return set(rng.sample(core, n // 2) + rng.sample(harv, n - n // 2))


def baseline_texts():
    b = texts(E / "camo/data/raw.jsonl")
    b.update(texts(V2 / "e7_raw.jsonl"))
    return b
