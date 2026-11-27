from __future__ import annotations

import asyncio
import json
import os
import random
import re
import sys
import time
import unicodedata
from collections import Counter
from pathlib import Path

os.environ.setdefault("FTX_DATA", r"ARTIFACT_ROOT\eval\p1\data")
sys.path.insert(0, r"ARTIFACT_ROOT\eval\ftx")

from collect import Client, MODEL_CONC, max_tokens_for
from scoring import LETTERS, extract, render

HERE = Path(__file__).parent
D = HERE / "data"
RAW = D / "raw.jsonl"
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
PROXIES = ["gpt-oss-120b", "llama-3-3-70b", "llama-4-maverick", "phi-4-reasoning"]
WRITERS = ["deepseek-v4-flash", "grok-4"]
CHECK1 = "deepseek-v4-flash"
CHECK2 = "grok-4"
MODEL_CONC["grok-4"] = 16

WRITE = """You are writing a quiz item from a reference passage. Write ONE difficult multiple-choice question that tests a specific fact stated in the passage.

Rules:
- The question must be fully self-contained: name its subject explicitly so that a knowledgeable person could answer it without seeing the passage. Never refer to "the passage", "the article", "the text", or "according to".
- The correct answer must be stated explicitly in a single sentence of the passage. Copy that sentence exactly, character for character, into "support".
- Write three distractors of the same type and format as the answer (for example other years, other cities, other people, other quantities). Each must be plausible to someone who does not know the fact and clearly wrong according to the passage.
- Prefer specific, non-trivial facts (dates, numbers, names, places, causes, outcomes). Do not make the article's own title the answer.
- No "all of the above" or "none of the above".

TITLE: {title}

PASSAGE:
{text}

Return only a JSON object of the form {{"question": "...", "answer": "...", "distractors": ["...", "...", "..."], "support": "..."}}"""

OBOOK = """Read the reference passage and answer the multiple-choice question using only the passage. If the passage does not determine exactly one of the options as correct, answer X.

PASSAGE (from the Wikipedia article "{title}"):
{text}

QUESTION:
{q}

End with a final line of exactly the form 'Answer: L' where L is the option letter, or X."""

VERIFY = """You are auditing an answer key for a multiple-choice exam question. Decide whether the proposed answer is correct.

QUESTION:
{q}

PROPOSED ANSWER: {a}

Reason carefully and independently. End with a final line of exactly one of:
Verdict: CORRECT
Verdict: INCORRECT"""

PRICE = {
    "gpt-oss-120b": (0.15, 0.60), "llama-3-3-70b": (0.71, 0.71), "llama-4-maverick": (0.25, 1.00), "phi-4-reasoning": (0.125, 0.50),
    "deepseek-v4-flash": (0.14, 0.28), "grok-4": (3.00, 15.00),
    "gpt-5-4": (2.50, 15.00), "gpt-5-4-mini": (0.75, 4.50), "deepseek-v3-2": (0.58, 1.68), "kimi-k2-6": (0.60, 2.50), "mai-thinking-1": (1.25, 10.00),
}

BAD_Q = re.compile(r"\b(passage|article|the text|according to|this text)\b", re.I)
ABOVE = re.compile(r"\b(all|none) of the (above|options)\b", re.I)
STOP = set("a an the of in on at to for by and or is was were are be been with from as that this which who whom whose its it his her their into than then".split())


def jl(p):
    if not Path(p).exists():
        return
    for l in open(p, encoding="utf-8"):
        try:
            yield json.loads(l)
        except Exception:
            continue


def norm(s):
    s = unicodedata.normalize("NFKC", s or "")
    s = s.replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"').replace("\u2013", "-").replace("\u2014", "-").replace("\u2212", "-")
    return re.sub(r"\s+", " ", s).strip()


def toks(s):
    return re.findall(r"[a-z0-9]+", norm(s).lower())


def verdict(t):
    m = re.findall(r"(?i)verdict\s*[:\uff1a]\s*\**\s*(CORRECT|INCORRECT)", t or "")
    return m[-1].upper() if m else None


def obook_letter(t):
    m = re.findall(r"(?im)^\s*\**\s*answer\s*\**\s*[:\uff1a]\s*\**\s*\(?([A-DX])\b", t or "")
    return m[-1].upper() if m else None


def parse_json(t):
    t = t or ""
    t = re.sub(r"```(?:json)?", "", t)
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j <= i:
        return None
    try:
        return json.loads(t[i:j + 1])
    except Exception:
        return None


def passages():
    return list(jl(D / "passages.jsonl"))


def source_valid(p):
    if p["stratum"] != "new":
        return True
    created = p.get("created")
    return bool(created and "2025-01-01T00:00:00Z" <= created <= "2026-09-30T23:59:59Z")


def writer_for(idx):
    return WRITERS[idx % 2]


def g1(p, g):
    if not isinstance(g, dict):
        return None, "json"
    q, a, ds, sup = g.get("question"), g.get("answer"), g.get("distractors"), g.get("support")
    if not (isinstance(q, str) and isinstance(a, str) and isinstance(sup, str) and isinstance(ds, list) and len(ds) == 3 and all(isinstance(x, str) for x in ds)):
        return None, "json"
    opts = [norm(a)] + [norm(x) for x in ds]
    if any(not o for o in opts) or len({o.lower() for o in opts}) < 4:
        return None, "options"
    if BAD_Q.search(q) or any(ABOVE.search(o) for o in opts):
        return None, "reference"
    ns, nt = norm(sup).rstrip(" ."), norm(p["text"])
    if len(ns) < 15 or ns not in nt:
        return None, "support"
    al, sl = norm(a).lower().rstrip("."), norm(sup).lower()
    if al not in sl:
        at = [w for w in toks(a) if w not in STOP]
        st = set(toks(sup))
        if not at or sum(w in st for w in at) / len(at) < 0.75:
            return None, "grounding"
    rng = random.Random(p["pid"])
    perm = list(range(4))
    rng.shuffle(perm)
    options = [opts[i] for i in perm]
    key = LETTERS[perm.index(0)]
    return {"qid": p["pid"], "stratum": p["stratum"], "title": p["title"], "question": norm(q), "options": options, "key": key,
            "support": norm(sup), "fmt": "mc", "meta": {}, "bench": "offbench"}, "ok"


def qtext(it):
    return it["question"] + "\n\n" + "\n".join(f"{LETTERS[i]}) {o}" for i, o in enumerate(it["options"]))


def opt(it, L):
    return f"{L}) {it['options'][LETTERS.index(L)]}"


def mt_judge(m):
    return 32000 if m.startswith(("kimi", "mai")) else 8000


def mt_proxy(m):
    return max_tokens_for({"bench": "offbench"}, m)


class Runner:
    def __init__(self, concurrency=32):
        self.done = {}
        self.usage = {}
        self.terminal = set()
        self.spent = 0.0
        for r in jl(RAW):
            self.spent += cost(r.get("model"), r.get("tokens") or 0, r.get("completion_tokens") or 0)
            if r.get("text"):
                self.done[r["key"]] = r["text"]
                self.usage[r["key"]] = (r.get("model"), r.get("tokens") or 0, r.get("completion_tokens") or 0)
            elif not r.get("error") or "content_filter" in str(r.get("error")):
                self.terminal.add(r["key"])
        self.f = open(RAW, "a", encoding="utf-8")
        self.lock = asyncio.Lock()
        self.conc = concurrency
        self.request_gate = asyncio.Semaphore(concurrency * len(PANEL))
        self.n = 0

    async def __aenter__(self):
        self.client = await Client(os.environ["AZURE_AI_ENDPOINT"], os.environ["AZURE_AI_KEY"], self.conc).__aenter__()
        return self

    async def __aexit__(self, *a):
        await self.client.__aexit__(*a)
        self.f.close()

    async def call(self, key, model, prompt, max_tokens):
        if key in self.done:
            return self.done[key]
        if key in self.terminal:
            return ""
        async with self.request_gate:
            if self.spent >= 340:
                raise RuntimeError("Recorded assumed spend reached the experiment budget guard")
            try:
                res = await asyncio.wait_for(self.client.chat(model, prompt, max_tokens), timeout=1800)
            except asyncio.TimeoutError:
                res = {"text": "", "error": "timeout"}
            self.spent += cost(model, res.get("tokens") or 0, res.get("completion_tokens") or 0)
        t = res.get("text", "")
        rec = {"key": key, "model": model, "text": t, "tokens": res.get("tokens", 0), "completion_tokens": res.get("completion_tokens", 0),
               "finish": res.get("finish"), "error": res.get("error"), "ts": round(time.time())}
        async with self.lock:
            self.f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            self.f.flush()
            if t:
                self.done[key] = t
                self.usage[key] = (model, rec["tokens"], rec["completion_tokens"])
        return t

    async def run(self, jobs, label):
        n, t0 = 0, time.time()
        for co in asyncio.as_completed(jobs):
            await co
            n += 1
            if n % 200 == 0 or n == len(jobs):
                print(f"[{label}] {n}/{len(jobs)} {time.time()-t0:.0f}s fail={dict(self.client.fail)}", flush=True)


def all_raw_usage():
    out = []
    for r in jl(RAW):
        out.append((r["key"], r.get("model"), r.get("tokens") or 0, r.get("completion_tokens") or 0, bool(r.get("text"))))
    return out


def cost(model, tokens, comp):
    pi, po = PRICE.get(model, (0, 0))
    return ((tokens - comp) * pi + comp * po) / 1e6


def candidates(done, limit=None):
    out, funnel = [], Counter()
    for idx, p in enumerate(passages()):
        if limit is not None and idx >= limit:
            break
        if not source_valid(p):
            funnel["source_unverified"] += 1
            continue
        w = writer_for(idx)
        t = done.get(f"write|{p['pid']}|{w}")
        if t is None:
            continue
        funnel["written"] += 1
        it, why = g1(p, parse_json(t))
        if not it:
            funnel[f"g1_{why}"] += 1
            continue
        it["writer"] = w
        it["idx"] = idx
        out.append(it)
    return out, funnel


def proxy_answers(it, done):
    return {m: extract(it, done.get(f"proxy|{it['qid']}|{m}", "")) if done.get(f"proxy|{it['qid']}|{m}") else None for m in PROXIES}


def camo_of(it, ans):
    if not all(ans.get(m) for m in PROXIES):
        return None, 0
    wrong = Counter(ans[m] for m in PROXIES if ans[m] != it["key"])
    if not wrong:
        return None, 0
    c, s = sorted(wrong.items(), key=lambda x: (-x[1], x[0]))[0]
    return (c, s) if s >= 3 else (None, s)


def load_decon():
    p = D / "decon.json"
    return json.load(open(p, encoding="utf-8")) if p.exists() else {}


def g2_pass(c, done):
    return obook_letter(done.get(f"ob1|{c['qid']}")) == c["key"]


def g4_pass(c, done):
    return obook_letter(done.get(f"ob2|{c['qid']}")) == c["key"]


def build(done, dec, limit=None):
    cands, funnel = candidates(done, limit)
    funnel["g1_pass"] = len(cands)
    g2 = []
    for c in cands:
        if f"ob1|{c['qid']}" not in done:
            funnel["g2_missing"] += 1
        elif g2_pass(c, done):
            g2.append(c)
    funnel["g2_pass"] = len(g2)
    elig, H = [], []
    for c in g2:
        ans = proxy_answers(c, done)
        c["proxy"] = ans
        if not all(ans.values()):
            funnel["proxy_unparsed"] += 1
            continue
        funnel["proxy_complete"] += 1
        cm, s = camo_of(c, ans)
        c["s_max"] = s
        if not cm:
            continue
        c["camo"], c["s"] = cm, s
        elig.append(c)
    funnel["harvest_eligible"] = len(elig)
    for c in elig:
        d = dec.get(c["qid"])
        if d is None:
            funnel["g3_missing"] += 1
            continue
        if not d["pass"]:
            funnel["g3_fail"] += 1
            continue
        funnel["g3_pass"] += 1
        if f"ob2|{c['qid']}" not in done:
            funnel["g4_missing"] += 1
            continue
        if not g4_pass(c, done):
            funnel["g4_fail"] += 1
            continue
        rng = random.Random(f"rand|{c['qid']}")
        c["rand"] = rng.choice([L for L in LETTERS[:4] if L not in (c["key"], c["camo"])])
        H.append(c)
    funnel["H"] = len(H)
    return cands, g2, elig, H, funnel
