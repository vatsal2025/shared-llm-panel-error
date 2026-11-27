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
BUDGET = 15.0
PRICE = {"gpt-4o": (2.5, 10.0), "cohere-command-a": (2.5, 10.0), "mistral-large-3": (2.0, 6.0)}
CONCURRENCY = {"gpt-4o": 12, "cohere-command-a": 12, "mistral-large-3": 12}
ATTEMPTS = 6
GOOGLE = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"


def digest(value):
    return hashlib.sha256(value).hexdigest()


def verify():
    manifest = json.loads((DATA / "prepared_manifest.json").read_text(encoding="utf-8"))
    assert digest((DATA / "requests.json").read_bytes()) == manifest["requests_sha256"]
    for name, value in (("protocol.md", "protocol_sha256"), ("analyze.py", "analysis_code_sha256"), ("collect.py", "collector_code_sha256"), ("prepare.py", "preparation_code_sha256")):
        assert digest((HERE / name).read_bytes()) == manifest[value], name
    for name, value in manifest["original_inputs"].items():
        assert digest((ROOT / name).read_bytes()) == value, name


def content_of(payload):
    if not isinstance(payload, dict):
        return None
    choices = payload.get("choices") or [{}]
    return (choices[0].get("message") or {}).get("content")


def cost(payload, model):
    usage = (payload or {}).get("usage") or {}
    return ((usage.get("prompt_tokens") or 0) * PRICE[model][0] + (usage.get("completion_tokens") or 0) * PRICE[model][1]) / 1e6


async def main():
    verify()
    environment = dotenv_values(ROOT / "project/.env")
    requests = json.loads((DATA / "requests.json").read_text(encoding="utf-8"))
    db = sqlite3.connect(DATA / "collection.sqlite3")
    db.execute("CREATE TABLE IF NOT EXISTS responses (id TEXT, attempt INTEGER, model TEXT, started REAL, finished REAL, http_status INTEGER, response_json TEXT, error TEXT, cost REAL, PRIMARY KEY (id, attempt))")
    db.commit()
    spent = [db.execute("SELECT COALESCE(SUM(cost), 0) FROM responses").fetchone()[0]]
    semaphores = {model: asyncio.Semaphore(limit) for model, limit in CONCURRENCY.items()}
    lock = asyncio.Lock()

    async def one(session, job):
        for attempt in range(1, ATTEMPTS + 1):
            row = db.execute("SELECT http_status, response_json FROM responses WHERE id=? AND attempt=?", (job["key"], attempt)).fetchone()
            if row is not None:
                if row[0] == 200 and content_of(json.loads(row[1]) if row[1] else None):
                    return
                continue
            async with lock:
                if spent[0] >= BUDGET:
                    return
            google = job["model"].startswith("gemini")
            url = GOOGLE if google else environment["AZURE_AI_ENDPOINT"]
            headers = {"Authorization": "Bearer " + environment["GEMINI_API_KEY"]} if google else {"api-key": environment["AZURE_AI_KEY"]}
            body = {"model": job["model"], "messages": [{"role": "user", "content": job["prompt"]}], "max_tokens": 300, "temperature": 0}
            started = time.time()
            status = None
            payload = None
            error = None
            async with semaphores[job["model"]]:
                try:
                    async with session.post(url, json=body, headers=headers, timeout=aiohttp.ClientTimeout(total=180)) as response:
                        status = response.status
                        payload = await response.json(content_type=None)
                except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as caught:
                    error = type(caught).__name__
            if isinstance(payload, list) and payload:
                payload = payload[0]
            content = content_of(payload)
            charge = cost(payload if isinstance(payload, dict) else None, job["model"])
            async with lock:
                spent[0] += charge
                db.execute("INSERT INTO responses VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (job["key"], attempt, job["model"], started, time.time(), status, json.dumps(payload) if payload is not None else None, error or (None if status == 200 and content else "empty_or_error"), charge))
                db.commit()
            if status == 200 and content:
                return
            if status is not None and status != 429 and status < 500 and status != 200:
                return
            await asyncio.sleep(min(60, 5 * 2 ** (attempt - 1)))

    async with aiohttp.ClientSession() as session:
        await asyncio.gather(*(one(session, job) for job in requests))
    done = db.execute("SELECT COUNT(DISTINCT id) FROM responses WHERE http_status=200 AND error IS NULL").fetchone()[0]
    report = {"requests": len(requests), "succeeded": done, "spent_usd": round(spent[0], 4), "finished_at": time.time(), "collector_sha256": digest(Path(__file__).read_bytes())}
    (DATA / "completion.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
