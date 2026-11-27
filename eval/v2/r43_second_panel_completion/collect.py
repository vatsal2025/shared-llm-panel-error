import asyncio
import hashlib
import json
import sqlite3
import time
from pathlib import Path

import aiohttp
from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
BUDGET = 25.0
PRICE = {"gpt-4o": (2.50, 10.00), "mistral-large-3": (2.00, 6.00), "cohere-command-a": (2.50, 10.00)}
CONCURRENCY = {"gpt-4o": 16, "mistral-large-3": 16, "cohere-command-a": 16}


def digest(value):
    return hashlib.sha256(value).hexdigest()


def verify():
    manifest = json.loads((DATA / "prepared_manifest.json").read_text(encoding="utf-8"))
    assert digest((DATA / "requests.json").read_bytes()) == manifest["requests_sha256"]
    for name, value in (("protocol.md", "protocol_sha256"), ("analyze.py", "analysis_code_sha256"), ("collect.py", "collector_code_sha256"), ("prepare.py", "preparation_code_sha256")):
        assert digest((HERE / name).read_bytes()) == manifest[value], name
    for name, value in manifest["original_inputs"].items():
        assert digest((ROOT / name).read_bytes()) == value, name


def cost(usage, model):
    usage = usage or {}
    prompt = usage.get("prompt_tokens") or 0
    completion = max(usage.get("completion_tokens") or 0, (usage.get("total_tokens") or 0) - prompt)
    return (prompt * PRICE[model][0] + completion * PRICE[model][1]) / 1e6


async def main():
    verify()
    environment = dotenv_values(ROOT / "project/.env")
    endpoint = environment["AZURE_AI_ENDPOINT"]
    key = environment["AZURE_AI_KEY"]
    requests = json.loads((DATA / "requests.json").read_text(encoding="utf-8"))
    db = sqlite3.connect(DATA / "collection.sqlite3")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("CREATE TABLE IF NOT EXISTS requests (id TEXT PRIMARY KEY, model TEXT, admitted REAL, finished REAL, http_status INTEGER, response_json TEXT, error TEXT, cost REAL)")
    db.commit()
    spent = [db.execute("SELECT COALESCE(SUM(cost), 0) FROM requests").fetchone()[0]]
    semaphores = {model: asyncio.Semaphore(limit) for model, limit in CONCURRENCY.items()}
    lock = asyncio.Lock()
    done = [0]

    async def one(session, job):
        async with semaphores[job["model"]]:
            async with lock:
                if spent[0] >= BUDGET or db.execute("SELECT 1 FROM requests WHERE id=?", (job["key"],)).fetchone():
                    return
                db.execute("INSERT INTO requests (id, model, admitted) VALUES (?, ?, ?)", (job["key"], job["model"], time.time()))
                db.commit()
            body = {"model": job["model"], "messages": [{"role": "system", "content": job["system"]}, {"role": "user", "content": job["prompt"]}], "max_tokens": job["max_completion_tokens"], "temperature": 1.0}
            status = None
            payload = None
            error = None
            try:
                async with session.post(endpoint, json=body, headers={"api-key": key}, timeout=aiohttp.ClientTimeout(total=300)) as response:
                    status = response.status
                    payload = await response.json(content_type=None)
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as caught:
                error = type(caught).__name__
            if error is None and status != 200:
                error = f"HTTP {status}"
            charge = cost(payload.get("usage") if isinstance(payload, dict) else None, job["model"])
            async with lock:
                spent[0] += charge
                db.execute("UPDATE requests SET finished=?, http_status=?, response_json=?, error=?, cost=? WHERE id=?", (time.time(), status, json.dumps(payload) if payload is not None else None, error, charge, job["key"]))
                db.commit()
                done[0] += 1
                if done[0] % 200 == 0:
                    print(json.dumps({"done": done[0], "spent_usd": round(spent[0], 3)}), flush=True)

    async with aiohttp.ClientSession() as session:
        await asyncio.gather(*(one(session, job) for job in requests))
    admitted = db.execute("SELECT COUNT(*) FROM requests").fetchone()[0]
    ok = db.execute("SELECT COUNT(*) FROM requests WHERE http_status=200").fetchone()[0]
    report = {"requests": len(requests), "admitted": admitted, "http_200": ok, "spent_usd": round(spent[0], 4), "finished_at": time.time(), "collector_sha256": digest(Path(__file__).read_bytes())}
    (DATA / "completion.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
