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

HERE = Path(__file__).parent
D = HERE / "data"
MODEL = "deepseek-v4-flash"
P = """Rewrite the following exam question so that it asks for exactly the same fact but with different wording and sentence structure. Do not answer it, do not add hints, do not list options. Output only the rewritten question after the tag REWRITE:

QUESTION: {q}"""


async def main():
    items = load_items(DATA / "items.jsonl")
    pairs = [p for p in json.load(open(D / "e2_pairs.json", encoding="utf-8")) if p["kind"].startswith("camo")]
    out_p = D / "e2_paraphrases.json"
    out = json.load(open(out_p, encoding="utf-8")) if out_p.exists() else {}
    async with Client(os.environ["AZURE_AI_ENDPOINT"], os.environ["AZURE_AI_KEY"], 24) as client:
        async def one(q):
            if q in out:
                return
            r = await client.chat(MODEL, P.format(q=items[q]["question"]), 2000, 0.7)
            t = r.get("text") or ""
            m = re.split(r"(?i)REWRITE:\s*", t)
            if len(m) > 1 and m[-1].strip():
                out[q] = m[-1].strip()
        await asyncio.gather(*[one(p["qid"]) for p in pairs])
    json.dump(out, open(out_p, "w", encoding="utf-8"), indent=0)
    print("paraphrases", len(out), "of", len(pairs))


if __name__ == "__main__":
    asyncio.run(main())
