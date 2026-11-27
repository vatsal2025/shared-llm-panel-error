from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from pathlib import Path

import aiohttp

sys.path.insert(0, str(Path(__file__).parent))

from scoring import extract, permutation, render

ROOT = Path(__file__).parent
DATA = Path(os.environ["FTX_DATA"]) if os.environ.get("FTX_DATA") else ROOT / "data"
RAW = DATA / "raw"

POOL = ["gpt-5-4", "deepseek-v3-2", "kimi-k2-6", "grok-4", "llama-3-3-70b"]
ARM_POOL = ["gpt-5-4", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1", "llama-3-3-70b"]
EXT_POOL = ["phi-4-reasoning", "gpt-oss-120b", "llama-4-maverick", "mai-thinking-1", "gemma-4-31b-it"]
LAB = {
    "gpt-5-4": "OpenAI", "gpt-oss-120b": "OpenAI", "deepseek-v3-2": "DeepSeek", "kimi-k2-6": "Moonshot",
    "grok-4": "xAI", "llama-3-3-70b": "Meta", "llama-4-maverick": "Meta", "phi-4-reasoning": "Microsoft",
    "mai-thinking-1": "Microsoft", "gemma-4-31b-it": "Google",
}
GOOGLE_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
GOOGLE_CONCURRENCY = 3
AGGREGATOR = "gpt-5-4"

SYSTEM = "You are an expert problem solver. Think carefully, reason step by step, and be precise."

STRATEGIES = {
    "backward": "Method: work backward. First list every candidate answer you consider plausible, then test each candidate against all the constraints of the problem, and keep only the one that survives.",
    "elimination": "Method: refutation. Before choosing, actively try to prove each candidate answer WRONG. Choose the answer you could not refute, and say why the most tempting alternative fails.",
    "formal": "Method: formalise first. Translate the problem into explicit variables, equations, logical statements or a table before doing any reasoning, then solve the formal version mechanically.",
    "decompose": "Method: decompose. Break the problem into the smallest independent sub-questions, answer each one separately with a short justification, and only then combine them.",
    "skeptic": "Method: assume your first instinct is wrong. Write down the answer most people would give, then search specifically for the trap, edge case or misreading that would make it incorrect before committing to a final answer.",
}

POT_INSTR = (
    "Solve this by writing a single self-contained Python 3 program (standard library and sympy only) "
    "that computes the answer and prints ONLY the final answer on the last line of output. "
    "For multiple-choice questions the program must print the option letter. "
    "Return the program in one ```python code block and nothing else after it."
)


def load_items(path):
    return {r["qid"]: r for r in (json.loads(l) for l in open(path, encoding="utf-8") if l.strip())}


TAG = ""
MODEL_CONC = {}
MODEL_TIMEOUT = {"mai-thinking-1": 1200, "phi-4-reasoning": 1500, "kimi-k2-6": 420}
MAX_OVERRIDE = 0
ALIASES = {k: v.split("|") for k, v in (x.split("=") for x in os.environ.get("FTX_ALIASES", "").split(",") if x)}
_rr = defaultdict(int)


def deployment_for(model):
    names = ALIASES.get(model)
    if not names:
        return None, model
    _rr[model] += 1
    pick = names[_rr[model] % len(names)]
    if ":" in pick:
        tag, name = pick.split(":", 1)
        return tag, name
    return None, pick


def arm_files(arm):
    return [p for p in [RAW / f"{arm}.jsonl", *sorted(RAW.glob(f"{arm}__*.jsonl"))] if p.exists()]


def out_file(arm):
    return RAW / (f"{arm}__{TAG}.jsonl" if TAG else f"{arm}.jsonl")


def load_raw(arm):
    out = {}
    for p in arm_files(arm):
        for l in open(p, encoding="utf-8"):
            if l.strip():
                try:
                    r = json.loads(l)
                except ValueError:
                    continue
                if r.get("text") or r.get("final") == "__exec_fail__":
                    out[(r["qid"], r["model"], r["s"])] = r
    return out


def run_python(code, timeout=15):
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "p.py"
        f.write_text(code, encoding="utf-8")
        try:
            p = subprocess.run([sys.executable, str(f)], cwd=d, capture_output=True, text=True, timeout=timeout)
            lines = [l for l in p.stdout.strip().split("\n") if l.strip()]
            if not lines:
                return None
            return re.sub(r"^\s*\**\s*answer\s*\**\s*[:：]\s*", "", lines[-1].strip(), flags=re.I)
        except Exception:
            return None


def code_block(text):
    m = re.findall(r"```(?:python|py)?\s*\n([\s\S]*?)```", text or "")
    return m[-1] if m else None


class Client:
    def __init__(self, endpoint, key, concurrency):
        self.endpoint = endpoint
        self.key = key
        self.concurrency = concurrency
        self.sem = {}
        self.session = None
        self.tokens = defaultdict(int)
        self.fail = defaultdict(int)
        self.gkey = os.environ.get("GEMINI_API_KEY")

    def route(self, model):
        if model.startswith(("gemma-", "gemini-")):
            return GOOGLE_ENDPOINT, {"Authorization": f"Bearer {self.gkey}", "Content-Type": "application/json"}, "max_tokens", GOOGLE_CONCURRENCY
        return self.endpoint, {"api-key": self.key, "Content-Type": "application/json"}, "max_completion_tokens", MODEL_CONC.get(model, self.concurrency)

    async def __aenter__(self):
        self.session = aiohttp.ClientSession(connector=aiohttp.TCPConnector(limit=0, ttl_dns_cache=3600, keepalive_timeout=120))
        return self

    async def __aexit__(self, *a):
        await self.session.close()

    async def chat(self, model, user, max_tokens=12000, temperature=1.0):
        endpoint, headers, tok_field, conc = self.route(model)
        tag, dep = deployment_for(model)
        if tag:
            endpoint = os.environ[f"FTX_EP_{tag}"]
            headers = {"api-key": os.environ[f"FTX_KEY_{tag}"], "Content-Type": "application/json"}
        body = {
            "model": dep,
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
            tok_field: max_tokens,
            "temperature": temperature,
        }
        if model not in self.sem:
            self.sem[model] = asyncio.Semaphore(conc)
        async with self.sem[model]:
            last = None
            for attempt in range(10):
                t0 = time.time()
                try:
                    async with self.session.post(
                        endpoint, json=body, headers=headers,
                        timeout=aiohttp.ClientTimeout(total=MODEL_TIMEOUT.get(model, 900)),
                    ) as r:
                        if r.status == 429:
                            last = "429"
                            ra = r.headers.get("retry-after-ms") or r.headers.get("x-ms-retry-after-ms")
                            wait = float(ra) / 1000 if ra else float(r.headers.get("retry-after") or 5)
                            await asyncio.sleep(min(60, wait) + random.random() * 2)
                            continue
                        if r.status == 400:
                            j = await r.text()
                            if "temperature" in j and "temperature" in body:
                                body.pop("temperature")
                                continue
                            last = f"400 {j[:200]}"
                            break
                        if r.status != 200:
                            last = f"{r.status}"
                            await asyncio.sleep(min(60, 3 * 2 ** attempt))
                            continue
                        j = await r.json()
                        msg = (j.get("choices") or [{}])[0].get("message", {}) or {}
                        txt = re.sub(r"<thought>[\s\S]*?</thought>", "", msg.get("content") or "")
                        u = j.get("usage") or {}
                        tok = u.get("total_tokens") or 0
                        self.tokens[model] += tok
                        return {"text": txt, "tokens": tok, "completion_tokens": u.get("completion_tokens") or 0,
                                "latency": round(time.time() - t0, 2), "finish": (j.get("choices") or [{}])[0].get("finish_reason")}
                except Exception as e:
                    last = type(e).__name__
                    await asyncio.sleep(min(60, 3 * 2 ** attempt))
            self.fail[model] += 1
            return {"text": "", "tokens": 0, "error": last}


def prompt_for(arm, it, model, s):
    perm = None
    strategy = None
    if arm == "perm" and it["options"]:
        perm = permutation(it, f"{model}|{s}")
    if arm.startswith("strat_"):
        strategy = STRATEGIES[arm[6:]]
    if arm == "pot":
        return render(it, None, POT_INSTR), None
    return render(it, perm, strategy), perm


def max_tokens_for(it, model=""):
    if MAX_OVERRIDE:
        return MAX_OVERRIDE
    if model.startswith(("mai-", "phi-")):
        return 8000
    if model.startswith("kimi"):
        return 16000
    return 24000 if it["bench"] in ("aime", "livebench", "math500", "gpqa_diamond") else 12000


async def gen(client, arm, it, model, s, out_f, lock):
    user, perm = prompt_for(arm, it, model, s)
    res = await client.chat(model, user, max_tokens_for(it, model))
    rec = {"qid": it["qid"], "bench": it["bench"], "model": model, "arm": arm, "s": s, "perm": perm, **res}
    if arm == "pot" and res.get("text"):
        code = code_block(res["text"])
        out = await asyncio.to_thread(run_python, code) if code else None
        rec["exec_out"] = out
        rec["ans"] = extract(it, f"Answer: {out}") if out else None
        if out is None:
            rec["final"] = "__exec_fail__"
    else:
        rec["ans"] = extract(it, res.get("text", ""), perm)
    async with lock:
        out_f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        out_f.flush()
    return rec


def tail(t, n=1800):
    t = t or ""
    return t if len(t) <= n else "..." + t[-n:]


def debate_prompt(it, own, others):
    base = render(it)
    peer = "\n\n".join(f"Agent {i+1} concluded '{o['ans']}'. Their reasoning (end):\n{tail(o['text'], 1200)}" for i, o in enumerate(others))
    return (
        f"{base}\n\nYou previously answered '{own['ans']}' with this reasoning (end):\n{tail(own['text'], 1200)}\n\n"
        f"Other agents answered as follows.\n\n{peer}\n\n"
        "Using the other agents' reasoning as additional evidence, re-examine the problem and give your updated answer. "
        + "Keep the required final line format."
    )


def moa_prompt(it, resps):
    base = render(it)
    body = "\n\n".join(f"Response {i+1} (final answer '{r['ans']}'):\n{tail(r['text'], 1500)}" for i, r in enumerate(resps))
    return (
        f"{base}\n\nBelow are responses from several independent models. Critically evaluate them; they may all be wrong. "
        f"Synthesise the single most accurate answer.\n\n{body}\n\nKeep the required final line format."
    )


async def run_arm(items, arm, models, k, client, limit_q=None):
    RAW.mkdir(parents=True, exist_ok=True)
    have = load_raw(arm)
    lock = asyncio.Lock()
    jobs = []
    with open(out_file(arm), "a", encoding="utf-8") as f:
        for it in items:
            if arm == "pot" and it["fmt"] not in ("num", "math", "mc", "letter", "label"):
                continue
            if arm == "perm" and not it["options"]:
                continue
            for m in models:
                for s in range(k):
                    if (it["qid"], m, s) not in have:
                        jobs.append(gen(client, arm, it, m, s, f, lock))
        print(f"[{arm}] {len(jobs)} calls to make ({len(have)} cached)", flush=True)
        done = 0
        t0 = time.time()
        for c in asyncio.as_completed(jobs):
            await c
            done += 1
            if done % 200 == 0 or done == len(jobs):
                print(f"[{arm}] {done}/{len(jobs)}  {time.time()-t0:.0f}s  tokens={dict(client.tokens)}  fail={dict(client.fail)}", flush=True)


async def run_debate(items, models, client):
    r1 = load_raw("cot")
    have = load_raw("debate")
    lock = asyncio.Lock()

    async def one(it, m, f):
        own = r1.get((it["qid"], m, 0))
        others = [r1.get((it["qid"], o, 0)) for o in models if o != m]
        if not own or any(o is None for o in others):
            return
        res = await client.chat(m, debate_prompt(it, own, others), max_tokens_for(it, m))
        rec = {"qid": it["qid"], "bench": it["bench"], "model": m, "arm": "debate", "s": 0, **res, "ans": extract(it, res.get("text", ""))}
        async with lock:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()

    with open(out_file("debate"), "a", encoding="utf-8") as f:
        jobs = [one(it, m, f) for it in items for m in models if (it["qid"], m, 0) not in have]
        print(f"[debate] {len(jobs)} calls", flush=True)
        done = 0
        for c in asyncio.as_completed(jobs):
            await c
            done += 1
            if done % 200 == 0:
                print(f"[debate] {done}/{len(jobs)} tokens={dict(client.tokens)}", flush=True)


async def run_moa(items, models, client):
    r1 = load_raw("cot")
    have = load_raw("moa")
    lock = asyncio.Lock()

    async def one(it, f):
        resps = [r1.get((it["qid"], m, 0)) for m in models]
        if any(r is None for r in resps):
            return
        res = await client.chat(AGGREGATOR, moa_prompt(it, resps), max_tokens_for(it, AGGREGATOR))
        rec = {"qid": it["qid"], "bench": it["bench"], "model": AGGREGATOR, "arm": "moa", "s": 0, **res, "ans": extract(it, res.get("text", ""))}
        async with lock:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()

    with open(out_file("moa"), "a", encoding="utf-8") as f:
        jobs = [one(it, f) for it in items if (it["qid"], AGGREGATOR, 0) not in have]
        print(f"[moa] {len(jobs)} calls", flush=True)
        for c in asyncio.as_completed(jobs):
            await c


def select(items, benches, per_bench, seed=7):
    import random
    out = []
    by = defaultdict(list)
    for it in items.values():
        if not benches or it["bench"] in benches:
            by[it["bench"]].append(it)
    for b in sorted(by):
        rows = sorted(by[b], key=lambda x: x["qid"])
        if per_bench:
            random.Random(seed).shuffle(rows)
            rows = rows[:per_bench]
        out.extend(rows)
    return out


def length_failures(arm, models):
    resolved = set()
    truncated = set()
    longest = defaultdict(int)
    for p in arm_files(arm):
        for l in open(p, encoding="utf-8"):
            try:
                r = json.loads(l)
            except ValueError:
                continue
            if r["model"] not in models:
                continue
            k = (r["qid"], r["model"], r["s"])
            if r.get("ans") is not None or r.get("finish") == "stop":
                resolved.add(k)
            if r.get("finish") == "length":
                truncated.add(k)
                longest[k] = max(longest[k], r.get("completion_tokens") or 0)
    cap = MAX_OVERRIDE or 0
    return [k for k in truncated - resolved if not (cap and longest[k] >= 0.95 * cap)]


async def run_retry_length(items, arm, models, client):
    keys = [k for k in length_failures(arm, models) if k[0] in items]
    lock = asyncio.Lock()
    print(f"[{arm} retry-length] {len(keys)} calls at max_tokens={MAX_OVERRIDE}", flush=True)
    with open(out_file(arm), "a", encoding="utf-8") as f:
        jobs = [gen(client, arm, items[q], m, s, f, lock) for q, m, s in keys]
        done = 0
        for c in asyncio.as_completed(jobs):
            await c
            done += 1
            if done % 50 == 0 or done == len(jobs):
                print(f"[{arm} retry-length] {done}/{len(jobs)} tokens={dict(client.tokens)}", flush=True)


async def amain(a):
    key = os.environ.get("AZURE_AI_KEY")
    endpoint = os.environ.get("AZURE_AI_ENDPOINT")
    if not key or not endpoint:
        sys.exit("AZURE_AI_KEY / AZURE_AI_ENDPOINT not set")
    items = load_items(a.items)
    sel = select(items, a.bench.split(",") if a.bench else None, a.per_bench)
    models = a.models.split(",") if a.models else POOL
    print(f"items {len(sel)} | models {models} | arm {a.arm} | k {a.k}", flush=True)
    async with Client(endpoint, key, a.concurrency) as c:
        if a.retry_length:
            await run_retry_length(items, a.arm, models, c)
        elif a.arm == "debate":
            await run_debate(sel, models, c)
        elif a.arm == "moa":
            await run_moa(sel, models, c)
        else:
            await run_arm(sel, a.arm, models, a.k, c)
        print(f"DONE tokens={dict(c.tokens)} fail={dict(c.fail)}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--items", default=str(DATA / "items.jsonl"))
    ap.add_argument("--arm", default="cot")
    ap.add_argument("--k", type=int, default=1)
    ap.add_argument("--models", default="")
    ap.add_argument("--bench", default="")
    ap.add_argument("--per-bench", type=int, default=0)
    ap.add_argument("--concurrency", type=int, default=16)
    ap.add_argument("--tag", default="")
    ap.add_argument("--model-concurrency", default="")
    ap.add_argument("--retry-length", type=int, default=0)
    args = ap.parse_args()
    MAX_OVERRIDE = args.retry_length
    TAG = args.tag
    MODEL_CONC = {k: int(v) for k, v in (x.split("=") for x in args.model_concurrency.split(",") if x)}
    asyncio.run(amain(args))
