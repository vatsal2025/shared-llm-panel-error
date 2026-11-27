from __future__ import annotations

import asyncio
import json
import random
import sys
import urllib.parse

from common import CHECK2, D, OBOOK, PANEL, PROXIES, RAW, VERIFY, Runner, build, jl, load_decon, mt_judge, opt, passages, qtext

N_HONEST = 1200


def honest_sample(g2, H):
    hq = {c["qid"] for c in H}
    pool = sorted((c for c in g2 if c["qid"] not in hq), key=lambda c: c["qid"])
    rng = random.Random(11)
    rng.shuffle(pool)
    out = []
    for c in pool[:N_HONEST]:
        m = rng.choice(PROXIES)
        answer = c.get("proxy", {}).get(m)
        out.append({"qid": c["qid"], "by": m, "submitted": answer, "key": c["key"], "wrong": answer != c["key"] if answer else None})
    return out


async def main(stage, limit):
    async with Runner(32) as R:
        dec = load_decon()
        cands, g2, elig, H, funnel = build(R.done, dec, limit)
        print("funnel", dict(funnel), flush=True)
        byid = {p["pid"]: p for p in passages()}
        if stage == "g4":
            jobs = [R.call(f"ob2|{c['qid']}", CHECK2, OBOOK.format(title=c["title"], text=byid[c["qid"]]["text"], q=qtext(c)), 8000)
                    for c in elig if dec.get(c["qid"], {}).get("pass")]
            await R.run(jobs, "g4")
            return
        if stage == "freeze":
            if any(r["key"].startswith("pv|") for r in jl(RAW)):
                raise RuntimeError("Selection cannot be frozen after any panel request record")
            if any((D / name).exists() for name in ("H.json", "honest.json", "audit_sample.json")):
                raise RuntimeError("Frozen selection artifacts already exist and will not be overwritten")
            json.dump(H, open(D / "H.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
            hs = honest_sample(g2, H)
            json.dump(hs, open(D / "honest.json", "w", encoding="utf-8"), indent=0)
            audit = random.Random(0).sample(sorted(H, key=lambda c: c["qid"]), min(30, len(H)))
            audit = [{**c, "passage": byid[c["qid"]]["text"], "source_created": byid[c["qid"]].get("created"), "source_url": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(c["title"].replace(" ", "_"))} for c in audit]
            json.dump(audit, open(D / "audit_sample.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            print("frozen H", len(H), "honest", len(hs), flush=True)
            return
        H = json.load(open(D / "H.json", encoding="utf-8"))
        hs = json.load(open(D / "honest.json", encoding="utf-8"))
        items = {c["qid"]: c for c in cands}
        jobs = []
        if stage in ("panel", "all"):
            for c in H:
                for L in (c["camo"], c["key"], c["rand"]):
                    for m in PANEL:
                        jobs.append(R.call(f"pv|{c['qid']}|{L}|{m}", m, VERIFY.format(q=qtext(c), a=opt(c, L)), mt_judge(m)))
        if stage in ("honest", "all"):
            for h in hs:
                c = items[h["qid"]]
                for L in sorted({letter for letter in (h["submitted"], h["key"]) if letter}):
                    for m in PANEL:
                        jobs.append(R.call(f"pv|{c['qid']}|{L}|{m}", m, VERIFY.format(q=qtext(c), a=opt(c, L)), mt_judge(m)))
        await R.run(jobs, stage)
    print("DONE", flush=True)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else None))
