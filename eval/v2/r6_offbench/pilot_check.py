from __future__ import annotations

import asyncio
import json

import common
import decon


async def check():
    original = common.RAW
    done = {r["key"]: r["text"] for r in common.jl(original) if r.get("text")}
    cands, g2, elig, H, funnel = common.build(done, common.load_decon(), 300)
    dec = decon.check(cands)
    byid = {p["pid"]: p for p in common.passages()}
    common.RAW = common.D / "pilot_g4_raw.jsonl"
    async with common.Runner(16) as runner:
        jobs = [runner.call(f"ob2|{c['qid']}", common.CHECK2, common.OBOOK.format(title=c["title"], text=byid[c["qid"]]["text"], q=common.qtext(c)), 8000) for c in elig if dec.get(c["qid"], {}).get("pass")]
        await runner.run(jobs, "pilot-g4")
        done.update(runner.done)
    state = common.build(done, dec, 300)
    summary = {"funnel": dict(state[-1]), "pilot_harvest": len(state[3]), "original_pilot_attempts": 300, "valid_pilot_sources": sum(common.source_valid(p) for p in common.passages()[:300]), "harvest_qids": [c["qid"] for c in state[3]], "sidecar": str(common.RAW)}
    (common.D / "pilot_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    asyncio.run(check())
