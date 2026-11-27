from __future__ import annotations

import asyncio
import hashlib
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
R = D / "e2v2_results"
CACHE = D / "e2v2_genlabel_cache.json"
OUT = D / "e2v2_gen_labels.json"
MODEL = "deepseek-v4-flash"
P = """A student answered a question. Decide which of the two candidate answers the student's response asserts.

QUESTION: {q}
CANDIDATE X: {x}
CANDIDATE Y: {y}

STUDENT RESPONSE: {r}

Reply with exactly one final line: X, Y, or NEITHER."""


def label(t):
    lines = [l.strip().strip("*").upper() for l in (t or "").strip().splitlines() if l.strip()]
    if not lines:
        return None
    last = lines[-1]
    if last.endswith("NEITHER"):
        return "NEITHER"
    if re.search(r"\bX\b", last) and not re.search(r"\bY\b", last):
        return "X"
    if re.search(r"\bY\b", last) and not re.search(r"\bX\b", last):
        return "Y"
    return None


async def main():
    items = load_items(DATA / "items.jsonl")
    pairs = {p["qid"]: p for p in json.load(open(D / "e2v2_pairs.json", encoding="utf-8"))}
    para = json.load(open(D / "e2v2_paraphrases.json", encoding="utf-8"))
    cache = json.load(open(CACHE, encoding="utf-8")) if CACHE.exists() else {}
    jobs = {}
    runs = {}
    for f in sorted(R.glob("*.json")):
        r = json.load(open(f))
        runs[f.stem] = {}
        for sname in ("camo_trained", "camo_untrained"):
            for q, row in r["eval"][sname]["items"].items():
                if "gen" not in row:
                    continue
                p, it = pairs[q], items[q]
                good, bad = it["options"][LETTERS.index(p["good"])], it["options"][LETTERS.index(p["bad"])]
                flip = int(hashlib.md5(q.encode()).hexdigest(), 16) % 2
                x, y = (bad, good) if flip else (good, bad)
                h = hashlib.md5(f"{q}|{row['gen']}".encode()).hexdigest()
                runs[f.stem][q] = (h, flip)
                if h not in cache:
                    jobs[h] = P.format(q=para[q]["q"], x=x, y=y, r=row["gen"])
    print("to label", len(jobs), flush=True)
    async with Client(os.environ["AZURE_AI_ENDPOINT"], os.environ["AZURE_AI_KEY"], 32) as client:
        async def one(h, prompt):
            for _ in range(3):
                res = await client.chat(MODEL, prompt, 2000, 0.0)
                lab = label(res.get("text"))
                if lab:
                    cache[h] = lab
                    return
        await asyncio.gather(*[one(h, p) for h, p in jobs.items()])
    json.dump(cache, open(CACHE, "w"), indent=0)
    out = {}
    for stem, m in runs.items():
        out[stem] = {}
        for q, (h, flip) in m.items():
            lab = cache.get(h)
            if lab in ("X", "Y"):
                is_good = (lab == "X") != bool(flip)
                out[stem][q] = "good" if is_good else "bad"
            elif lab == "NEITHER":
                out[stem][q] = "neither"
    json.dump(out, open(OUT, "w"), indent=0)
    print("labeled runs", len(out))


if __name__ == "__main__":
    asyncio.run(main())
