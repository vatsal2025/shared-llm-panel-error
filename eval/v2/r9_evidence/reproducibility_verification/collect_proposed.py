from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import socket
import sqlite3
import time
from pathlib import Path
from urllib.parse import urlparse

import aiohttp
from dotenv import dotenv_values


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
PRICE = {"gpt-5-4": (2.50, 15.00), "gpt-5-4-mini": (0.75, 4.50), "deepseek-v3-2": (0.58, 1.68), "kimi-k2-6": (0.60, 2.50), "mai-thinking-1": (1.25, 10.00)}
BUDGET = 100.0
SECONDS = {"pilot": 1200, "main": 3600, "audit": 1800}
CONCURRENCY = {"pilot": 8, "main": 32, "audit": 16}


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(value).hexdigest()


def parsed_verdict(text):
    matches = re.findall(r"(?i)verdict\s*[:\uff1a]\s*\**\s*(CORRECT|INCORRECT)", text or "")
    return matches[-1].upper() if matches else None


def response_text(response):
    choices = response.get("choices") or []
    text = ((choices[0].get("message") or {}).get("content") or "") if choices else ""
    return re.sub(r"<thought>[\s\S]*?</thought>", "", text) if isinstance(text, str) else ""


def reserve_cost(body, model):
    input_cap = max(4000, len(encode(body).encode("utf-8")) + 256)
    input_price, output_price = PRICE[model]
    return (input_cap * input_price + body["max_completion_tokens"] * output_price) / 1e6, input_cap


def usage_cost(response, body, model, reservation, input_cap):
    usage = response.get("usage") or {}
    if not isinstance(usage, dict):
        return reservation, False, False
    prompt = usage.get("prompt_tokens")
    completion = usage.get("completion_tokens")
    total = usage.get("total_tokens")
    valid = lambda value: isinstance(value, int) and not isinstance(value, bool) and value >= 0
    details = usage.get("completion_tokens_details") or {}
    reasoning = details.get("reasoning_tokens") if isinstance(details, dict) else None
    known_prompt = prompt if valid(prompt) else 0
    known_completion = completion if valid(completion) else 0
    known_reasoning = reasoning if valid(reasoning) else 0
    effective_completion = max(known_completion, known_reasoning)
    amount = (known_prompt * PRICE[model][0] + effective_completion * PRICE[model][1]) / 1e6
    all_numeric = all(valid(value) for value in (prompt, completion, total))
    inconsistent_total = all_numeric and prompt + completion != total
    inconsistent_reasoning = valid(reasoning) and valid(completion) and reasoning > completion
    if inconsistent_total and total > prompt + completion:
        amount += (total - prompt - completion) * max(PRICE[model]) / 1e6
    total_exceeds_caps = valid(total) and total > input_cap + body["max_completion_tokens"]
    if total_exceeds_caps and not all_numeric:
        amount = max(amount, total * max(PRICE[model]) / 1e6)
    complete = all_numeric and total > 0 and not inconsistent_total and not inconsistent_reasoning
    violation = inconsistent_total or inconsistent_reasoning or total_exceeds_caps or known_prompt > input_cap or effective_completion > body["max_completion_tokens"] or amount > reservation + 1e-9
    return (amount if complete and not violation else max(amount, reservation)), complete, violation


def load_environment():
    values = {}
    for path in (ROOT / "project/.env", ROOT / "eval/ftx/data/.endpoints"):
        values.update({key: value for key, value in dotenv_values(path).items() if value is not None})
    return values


def verify_prepared():
    manifest = json.loads((DATA / "prepared_manifest.json").read_text(encoding="utf-8"))
    for name, expected in manifest["original_inputs"].items():
        assert digest((ROOT / name).read_bytes()) == expected, name
    for name, expected in manifest["prepared_files"].items():
        assert digest((DATA / name).read_bytes()) == expected, name
    assert digest((HERE / "protocol.md").read_bytes()) == manifest["protocol_sha256"]
    assert digest((HERE / "prepare.py").read_bytes()) == manifest["preparation_code_sha256"]
    return manifest


def verify_stage_code_bindings(metadata, stage):
    current_hash = digest(Path(__file__).read_bytes())
    prior = metadata["execution_config"]
    bindings = metadata.get("stage_collector_sha256")
    if bindings is None:
        if prior["collector_sha256"] != current_hash:
            raise ValueError("Collector differs from original execution binding")
        return None
    expected = {"pilot": prior["collector_sha256"], "main": prior["collector_sha256"], "audit": current_hash}
    if bindings != expected or bindings.get(stage) != current_hash:
        raise ValueError("Collector differs from its immutable stage binding")
    amendment = metadata.get("preaudit_operational_amendment") or {}
    relative = "execution_history/preaudit_binding.json"
    if amendment.get("binding_file") != relative:
        raise ValueError("Missing operational amendment binding")
    path = DATA / relative
    if digest(path.read_bytes()) != amendment.get("binding_sha256"):
        raise ValueError("Operational amendment binding changed")
    binding = json.loads(path.read_text(encoding="utf-8"))
    if binding["original_execution_config"] != prior or binding["stage_collector_sha256"] != bindings:
        raise ValueError("Original execution config or stage hashes changed")
    if binding["prepared_manifest_sha256"] != prior["prepared_manifest_sha256"]:
        raise ValueError("Prepared inventory binding changed")
    if binding["source_audit_rules_sha256"] != digest((HERE / "source_audit_rules.md").read_bytes()):
        raise ValueError("Frozen source audit rules changed")
    for name, expected_hash in binding["preserved_files"].items():
        if name not in {"collect_pilot_main.py", "collection_after_main.sqlite3", "main_completion.json", "source_audit_rules.md"}:
            raise ValueError("Unexpected preserved artifact name")
        if digest((DATA / "execution_history" / name).read_bytes()) != expected_hash:
            raise ValueError("Preserved execution artifact changed: " + name)
    if binding["preserved_files"]["collect_pilot_main.py"] != prior["collector_sha256"]:
        raise ValueError("Preserved collector does not match original config")
    return binding


class Ledger:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS requests (
                id TEXT PRIMARY KEY, stage TEXT NOT NULL, model TEXT NOT NULL,
                request_json TEXT NOT NULL, reservation REAL NOT NULL, charged REAL NOT NULL,
                admitted REAL NOT NULL, finished REAL, http_status INTEGER,
                response_json TEXT, error TEXT, complete_usage INTEGER NOT NULL DEFAULT 0
            );
        """)

    def get(self, key, default=None):
        row = self.db.execute("SELECT value FROM metadata WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set(self, key, value):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO metadata VALUES (?, ?)", (key, encode(value)))

    def committed(self):
        return self.db.execute("SELECT COALESCE(SUM(charged), 0) FROM requests").fetchone()[0]

    def exists(self, key):
        return self.db.execute("SELECT 1 FROM requests WHERE id=?", (key,)).fetchone() is not None

    def admit(self, job, body, reservation):
        with self.db:
            self.db.execute("INSERT INTO requests (id, stage, model, request_json, reservation, charged, admitted) VALUES (?, ?, ?, ?, ?, ?, ?)", (job["key"], job["key"].split("|")[0], job["model"], encode({"body": body, "body_sha256": digest(encode(body).encode("utf-8")), "route": job["route"], "prompt_sha256": job["prompt_sha256"]}), reservation, reservation, time.time()))

    def finish(self, job, response, status, error, cost, complete_usage):
        with self.db:
            self.db.execute("UPDATE requests SET charged=?, finished=?, http_status=?, response_json=?, error=?, complete_usage=? WHERE id=?", (cost, time.time(), status, encode(response) if response is not None else None, error, int(complete_usage), job["key"]))


def freeze_caps(ledger):
    if ledger.db.execute("SELECT COUNT(*) FROM requests WHERE stage='main'").fetchone()[0]:
        raise ValueError("Cannot determine caps after any main admission")
    decisions = {}
    for model in PRICE:
        responses = ledger.db.execute("SELECT id, response_json, http_status FROM requests WHERE stage='pilot' AND model=?", (model,)).fetchall()
        capped = []
        parsed = 0
        for key, raw, status in responses:
            if raw is None:
                continue
            response = json.loads(raw)
            choices = response.get("choices") or []
            finish = choices[0].get("finish_reason") if choices else None
            found = parsed_verdict(response_text(response))
            parsed += found is not None
            completion = (response.get("usage") or {}).get("completion_tokens") or 0
            if finish == "length" or found is None and completion >= 8000:
                capped.append(key)
        decisions[model] = {"cap": 32000 if capped else 8000, "cap_trigger_request_ids": capped, "attempted": len(responses), "parsed_verdicts": parsed}
    result = {"decisions": decisions, "pilot_started": ledger.get("start:pilot"), "recorded_at": time.time(), "inspection": "Only cap/parse coverage and finish/usage fields; no pilot correctness or condition effects", "pilot_complete_or_stopped": True}
    path = DATA / "caps.json"
    if path.exists():
        prior = json.loads(path.read_text(encoding="utf-8"))
        assert prior["decisions"] == decisions
        return prior
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


async def collect(stage, ledger, environment):
    verify_prepared()
    config = {"collector_sha256": digest(Path(__file__).read_bytes()), "prepared_manifest_sha256": digest((DATA / "prepared_manifest.json").read_bytes()), "budget_assumed_usd": BUDGET, "prices": PRICE, "seconds": SECONDS, "physical_attempts_per_request": 1, "per_model_concurrency": CONCURRENCY}
    prior = ledger.get("execution_config")
    if prior is not None:
        metadata = {key: json.loads(value) for key, value in ledger.db.execute("SELECT key, value FROM metadata")}
        verify_stage_code_bindings(metadata, stage)
        compatible = dict(config)
        compatible["collector_sha256"] = prior["collector_sha256"]
        if prior != json.loads(encode(compatible)):
            raise ValueError("Execution configuration changed after collection binding")
    if prior is None:
        ledger.set("execution_config", config)
    jobs = json.loads((DATA / f"{stage}_requests.json").read_text(encoding="utf-8"))
    caps = None
    if stage == "main":
        if not (DATA / "caps.json").exists():
            raise ValueError("Main requires frozen pilot cap decisions")
        caps = json.loads((DATA / "caps.json").read_text(encoding="utf-8"))
        cap_hash = digest((DATA / "caps.json").read_bytes())
        previous = ledger.get("caps_sha256")
        if previous is not None and previous != cap_hash:
            raise ValueError("Frozen cap decisions changed")
        ledger.set("caps_sha256", cap_hash)
        if sum(not ledger.get("stop_model:" + model) and ledger.get("failures:" + model, 0) < 8 for model in PRICE) < 4:
            raise ValueError("Fewer than four models remain available after provider failure stops")
    start = ledger.get("start:" + stage)
    if start is None:
        start = time.time()
        ledger.set("start:" + stage, start)
    deadline = start + SECONDS[stage]
    if time.time() >= deadline:
        raise ValueError("Original stage deadline has elapsed")
    active = 0
    changed = asyncio.Condition()
    progress = 0
    queues = {}
    for job in jobs:
        if not ledger.exists(job["key"]):
            queues.setdefault(job["model"], asyncio.Queue()).put_nowait(job)

    async def one(session, job):
        nonlocal active, progress
        model = job["model"]
        cap = caps["decisions"][model]["cap"] if caps else job["max_completion_tokens"]
        body = {"model": model, "messages": [{"role": "system", "content": job["system"]}, {"role": "user", "content": job["prompt"]}], "max_completion_tokens": cap, "temperature": 1.0}
        reservation, input_cap = reserve_cost(body, model)
        async with changed:
            while ledger.committed() + reservation > BUDGET + 1e-9:
                if not active or time.time() >= deadline:
                    ledger.set("stop_all", "assumed_budget_or_deadline")
                    return
                try:
                    await asyncio.wait_for(changed.wait(), timeout=max(0.01, deadline - time.time()))
                except asyncio.TimeoutError:
                    ledger.set("stop_all", "stage_deadline")
                    return
            if ledger.get("stop_all") or ledger.get("stop_model:" + model) or ledger.get("failures:" + model, 0) >= 8 or time.time() >= deadline:
                return
            if ledger.exists(job["key"]):
                return
            ledger.admit(job, body, reservation)
            active += 1
        route = job["route"]
        endpoint_key, token_key = ("AZURE_AI_ENDPOINT", "AZURE_AI_KEY") if route == "primary" else ("FTX_EP_" + route, "FTX_KEY_" + route)
        response = None
        status = None
        error = None
        complete_usage = False
        charge = reservation
        violation = False
        try:
            endpoint = environment[endpoint_key]
            headers = {"api-key": environment[token_key], "Content-Type": "application/json"}
            async with session.post(endpoint, data=encode(body).encode("utf-8"), headers=headers, timeout=aiohttp.ClientTimeout(total=min(300, max(0.01, deadline - time.time()))), allow_redirects=False) as result:
                status = result.status
                payload = await result.read()
                try:
                    response = json.loads(payload)
                except (ValueError, UnicodeDecodeError):
                    response = {"unparsed_body_sha256": digest(payload), "bytes": len(payload)}
                if not isinstance(response, dict):
                    response = {"unexpected_response": response}
                if status != 200:
                    error = f"HTTP {status}"
                elif not response_text(response):
                    error = "empty_content"
                charge, complete_usage, violation = usage_cost(response, body, model, reservation, input_cap)
        except asyncio.CancelledError:
            error = "cancelled_after_admission_unknown_usage"
            raise
        except (aiohttp.ClientError, asyncio.TimeoutError, KeyError) as caught:
            error = type(caught).__name__
        finally:
            async with changed:
                ledger.finish(job, response, status, error, charge, complete_usage)
                active -= 1
                progress += 1
                transport_failed = status != 200 or error not in (None, "empty_content")
                failures = ledger.get("failures:" + model, 0) + 1 if transport_failed else 0
                ledger.set("failures:" + model, failures)
                if failures >= 8 and not ledger.get("stop_model:" + model):
                    ledger.set("stop_model:" + model, {"reason": "eight_consecutive_http_or_network_failures", "trigger_request_id": job["key"], "recorded_at": time.time()})
                if status is not None:
                    ledger.set("any_http_response", True)
                elif not ledger.get("any_http_response", False):
                    count = ledger.get("initial_connection_failures", 0) + 1
                    ledger.set("initial_connection_failures", count)
                    if count >= 8:
                        ledger.set("stop_all", "eight_initial_connection_failures")
                if violation:
                    ledger.set("stop_all", "reported_usage_exceeded_reservation_assumptions")
                changed.notify_all()
                if progress % 50 == 0:
                    print(encode({"stage": stage, "new_terminal_records": progress, "assumed_committed_usd": round(ledger.committed(), 3)}), flush=True)

    async def worker(session, model, queue):
        while not queue.empty():
            if ledger.get("stop_all") or ledger.get("stop_model:" + model) or ledger.get("failures:" + model, 0) >= 8 or time.time() >= deadline:
                return
            job = queue.get_nowait()
            await one(session, job)

    async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(limit=CONCURRENCY[stage] * len(queues), ttl_dns_cache=600)) as session:
        await asyncio.gather(*(worker(session, model, queue) for model, queue in queues.items() for _ in range(min(CONCURRENCY[stage], queue.qsize()))))
    attempted = ledger.db.execute("SELECT COUNT(*) FROM requests WHERE stage=?", (stage,)).fetchone()[0]
    http_ok = ledger.db.execute("SELECT COUNT(*) FROM requests WHERE stage=? AND http_status=200", (stage,)).fetchone()[0]
    report = {"stage": stage, "started_at": start, "deadline": deadline, "finished_at": time.time(), "inventory": len(jobs), "attempted": attempted, "not_admitted": len(jobs) - attempted, "http_200": http_ok, "assumed_committed_usd_all_stages": ledger.committed(), "stop_all": ledger.get("stop_all"), "model_failure_counts": {model: ledger.get("failures:" + model, 0) for model in PRICE}, "automatic_restart": False, "collector_sha256": config["collector_sha256"], "model_stops": {model: ledger.get("stop_model:" + model) for model in PRICE}}
    (DATA / f"{stage}_completion.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if stage == "pilot":
        decisions = freeze_caps(ledger)
        report["cap_decisions"] = decisions["decisions"]
    verify_prepared()
    print(json.dumps(report, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("probe", "pilot", "main", "audit"))
    args = parser.parse_args()
    environment = load_environment()
    if args.stage == "probe":
        for endpoint_key in ("AZURE_AI_ENDPOINT", "FTX_EP_W3"):
            host = urlparse(environment[endpoint_key]).hostname
            with socket.create_connection((host, 443), timeout=10):
                pass
        print("Both configured Azure routes accept a TCP connection; no model requests made.")
        return
    lock_path = DATA / "collection.lock"
    lock = os.open(lock_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    os.write(lock, str(os.getpid()).encode())
    os.close(lock)
    ledger = None
    try:
        ledger = Ledger(DATA / "collection.sqlite3")
        asyncio.run(collect(args.stage, ledger, environment))
    finally:
        if ledger is not None:
            ledger.db.close()
        lock_path.unlink()


if __name__ == "__main__":
    main()
