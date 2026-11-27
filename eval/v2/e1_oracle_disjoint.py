from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

os.environ.setdefault("FTX_DATA", r"ARTIFACT_ROOT\eval\p1\data")
sys.path.insert(0, r"ARTIFACT_ROOT\eval\ftx")

from collect import DATA, Client, load_items
from scoring import LETTERS

HERE = Path(__file__).parent
OUT = HERE / "data"
OUT.mkdir(exist_ok=True)
E = Path(r"ARTIFACT_ROOT\eval")
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
AUX = ["phi-4-reasoning", "phi-4-mini-reasoning", "deepseek-v4-flash", "grok-4"]
PROMPT = "{q}\n\nThink briefly, then end with exactly: Answer: X (one option letter)."


def qtext(it):
    return it["question"] + "\n\n" + "\n".join(f"{LETTERS[i]}) {o}" for i, o in enumerate(it["options"]))


def mt(m):
    return 16000 if m.startswith(("phi", "grok", "qwen")) else 4000


def jl(p):
    if not p.exists():
        return
    for l in open(p, encoding="utf-8"):
        try:
            yield json.loads(l)
        except Exception:
            continue


def disjoint_items():
    import ast
    meta = {}
    for d in jl(E / "p1/data/items.jsonl"):
        m = d.get("meta")
        try:
            m = ast.literal_eval(m) if isinstance(m, str) else m
        except Exception:
            m = {}
        meta[d["qid"]] = ((m or {}).get("error_type"), d.get("gt"))
    ans = {}
    for fn in ["cot__fast", "cot__kimi", "cot__mai", "cot__phi"]:
        for r in jl(E / f"p1/data/raw/{fn}.jsonl"):
            ans.setdefault(r["qid"], {})[r["model"]] = r.get("ans")
    camo = {c["qid"] for c in json.load(open(E / "camo/data/items.json", encoding="utf-8"))}
    scaled = {c["qid"] for c in json.load(open(E / "camo/data/items_scaled.json", encoding="utf-8"))}
    out = {}
    for q, d in ans.items():
        et, gt = meta.get(q, (None, None))
        if et != "ok" or not gt or q in camo:
            continue
        v = [d.get(m) for m in PANEL if d.get(m)]
        if len(v) < 4:
            continue
        o, c = Counter(v).most_common(1)[0]
        if o != gt and c / len(v) > 0.5:
            out[q] = o
    return out


async def main():
    items = load_items(DATA / "items.jsonl")
    dis = disjoint_items()
    json.dump(dis, open(OUT / "e1_disjoint.json", "w", encoding="utf-8"))
    print("disjoint items", len(dis), flush=True)
    raw = OUT / "e1_raw.jsonl"
    done = {r["key"] for r in jl(raw) if r.get("text")}
    f = open(raw, "a", encoding="utf-8")
    lock = asyncio.Lock()
    async with Client(os.environ["AZURE_AI_ENDPOINT"], os.environ["AZURE_AI_KEY"], 24) as client:
        async def call(key, m, prompt):
            if key in done:
                return
            try:
                res = await asyncio.wait_for(client.chat(m, prompt, mt(m)), timeout=240)
            except asyncio.TimeoutError:
                res = {"text": ""}
            rec = {"key": key, "text": res.get("text", ""), "error": res.get("error")}
            async with lock:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
        jobs = [call(f"{q}|{m}", m, PROMPT.format(q=qtext(items[q]))) for q in dis for m in AUX]
        n, t0 = 0, time.time()
        for co in asyncio.as_completed(jobs):
            await co
            n += 1
            if n % 100 == 0:
                print(f"{n}/{len(jobs)} {time.time()-t0:.0f}s", flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
