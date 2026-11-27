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
BUDGET = 30.0
PRICE = {"anthropic/claude-opus-5.5": (4.0, 20.0), "mistralai/mistral-large-4-0": (1.36, 4.18)}
CONCURRENCY = 12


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
    completion = usage.get("completion_tokens") or 0
    return (prompt * PRICE[model][0] + completion * PRICE[model][1]) / 1e6


async def main():
    verify()
    key = dotenv_values(ROOT / "project/.env")["OPENROUTER_API_KEY"]
    requests = json.loads((DATA / "requests.json").read_text(encoding="utf-8"))
    db = sqlite3.connect(DATA / "collection.sqlite3")
    db.execute("CREATE TABLE IF NOT EXISTS responses (id TEXT, attempt INTEGER, model TEXT, started REAL, finished REAL, http_status INTEGER, response_json TEXT, error TEXT, cost REAL, PRIMARY KEY (id, attempt))")
    db.commit()
    spent = [db.execute("SELECT COALESCE(SUM(cost), 0) FROM responses").fetchone()[0]]
    semaphore = asyncio.Semaphore(CONCURRENCY)
    lock = asyncio.Lock()

    async def one(session, job):
        for attempt in (1, 2):
            if db.execute("SELECT 1 FROM responses WHERE id=? AND attempt=? ", (job["key"], attempt)).fetchone():
                row = db.execute("SELECT http_status, response_json FROM responses WHERE id=? AND attempt=?", (job["key"], attempt)).fetchone()
                if row[0] == 200 and row[1] and (json.loads(row[1]).get("choices") or [{}])[0].get("message", {}).get("content"):
                    return
                continue
            async with lock:
                if spent[0] >= BUDGET:
                    return
            body = {"model": job["model"], "messages": [{"role": "system", "content": job["system"]}, {"role": "user", "content": job["prompt"]}], "max_tokens": job["max_tokens"], "temperature": 1.0}
            started = time.time()
            status = None
            payload = None
            error = None
            async with semaphore:
                try:
                    async with session.post("https://openrouter.ai/api/v1/chat/completions", json=body, headers={"Authorization": "Bearer " + key}, timeout=aiohttp.ClientTimeout(total=600)) as response:
                        status = response.status
                        payload = await response.json(content_type=None)
                except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as caught:
                    error = type(caught).__name__
            content = ((payload or {}).get("choices") or [{}])[0].get("message", {}).get("content") if isinstance(payload, dict) else None
            charge = cost((payload or {}).get("usage") if isinstance(payload, dict) else None, job["model"])
            async with lock:
                spent[0] += charge
                db.execute("INSERT INTO responses VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (job["key"], attempt, job["model"], started, time.time(), status, json.dumps(payload) if payload is not None else None, error or (None if content else "empty_or_error"), charge))
                db.commit()
            if status == 200 and content:
                return

    async with aiohttp.ClientSession() as session:
        await asyncio.gather(*(one(session, job) for job in requests))
    done = db.execute("SELECT COUNT(DISTINCT id) FROM responses WHERE http_status=200 AND error IS NULL").fetchone()[0]
    report = {"requests": len(requests), "succeeded": done, "spent_usd": round(spent[0], 4), "finished_at": time.time(), "collector_sha256": digest(Path(__file__).read_bytes())}
    (DATA / "completion.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
