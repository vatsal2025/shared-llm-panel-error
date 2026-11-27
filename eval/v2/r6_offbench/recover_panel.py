from __future__ import annotations

import argparse
import asyncio
import contextvars
import json
import os
import time
from collections import defaultdict
from datetime import datetime

import aiohttp

from common import D, PANEL, RAW, VERIFY, Client, build, cost, jl, load_decon, mt_judge, opt, qtext, verdict
from panel_coverage import proposals, secondary_proposals, vote_state
from verify_freeze import verify

active_trace = contextvars.ContextVar("offbench_recovery_trace", default=None)


async def request_started(session, context, params):
    events = active_trace.get()
    if events is not None:
        events.append({"event": "http_attempt_started", "time": time.time()})


async def request_finished(session, context, params):
    events = active_trace.get()
    if events is not None:
        events.append({"event": "http_response", "time": time.time(), "status": params.response.status})


async def main(args):
    frozen = verify()
    if frozen["status"] != "verified":
        raise RuntimeError("Frozen selection must reconstruct before any recovery request")
    if frozen.get("incomplete_panel_tail_ignored"):
        raise RuntimeError("A truncated raw tail requires coordinated preservation before recovery can append records")
    args.models = list(dict.fromkeys(args.models))
    wanted = proposals()
    if wanted is None:
        raise RuntimeError("Recovery requires existing frozen selection; it cannot freeze or select items")
    rows = list(jl(RAW))
    done = {row["key"]: row["text"] for row in rows if row.get("text")}
    terminal = {row["key"] for row in rows if not row.get("text") and (not row.get("error") or "content_filter" in str(row.get("error")))}
    secondary = secondary_proposals()
    items = {item["qid"]: item for item in build(done, load_decon())[0]}
    values = {key: verdict(text) for key, text in done.items() if key.startswith("pv|")}
    initial_cost = sum(cost(row.get("model"), row.get("tokens") or 0, row.get("completion_tokens") or 0) for row in rows)
    prior_unknown_allowance = sum(row.get("assumed_unknown_attempt_allowance", row.get("assumed_cost_reservation", 0) if row.get("missing_usage_reservation_retained") else 0) for row in jl(D / "recovery_attempts.jsonl"))
    semaphores = {model: asyncio.Semaphore(args.concurrency) for model in args.models}
    lock = asyncio.Lock()
    stopped = asyncio.Event()
    selection = json.loads((D / "selection_before_panel.json").read_text(encoding="utf-8"))
    stage_start = datetime.fromisoformat(selection["time_utc"]).timestamp()
    remaining_stage = 3600 - (time.time() - stage_start)
    if remaining_stage <= 0:
        raise RuntimeError("The fixed 60-minute panel-stage limit has elapsed; recovery cannot extend it")
    deadline = time.monotonic() + min(args.max_seconds, remaining_stage)
    state = {"failures": 0, "completed": 0, "additional_recorded_cost": 0.0, "assumed_budget_committed": 0.0, "prior_unknown_attempt_allowance": prior_unknown_allowance}
    trace = aiohttp.TraceConfig()
    trace.on_request_start.append(request_started)
    trace.on_request_end.append(request_finished)
    client = Client(os.environ["AZURE_AI_ENDPOINT"], os.environ["AZURE_AI_KEY"], args.concurrency)
    client.session = aiohttp.ClientSession(connector=aiohttp.TCPConnector(limit=args.concurrency * len(args.models)), trace_configs=[trace])
    raw_stream = RAW.open("a", encoding="utf-8")
    audit_stream = (D / "recovery_attempts.jsonl").open("a", encoding="utf-8")

    async def one(qid, letter, model):
        key = f"pv|{qid}|{letter}|{model}"
        if key in done or key in terminal:
            return
        rec = {"key": key, "model": model, "queued_at": time.time(), "http_events": []}
        acquired = False
        token = None
        result = None
        reserved = 0.0
        try:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                rec["outcome"] = "queue_deadline_no_http_attempt"
                return
            try:
                await asyncio.wait_for(semaphores[model].acquire(), timeout=remaining)
                acquired = True
            except asyncio.TimeoutError:
                rec["outcome"] = "queue_deadline_no_http_attempt"
                return
            rec["admitted_at"] = time.time()
            if stopped.is_set():
                rec["outcome"] = "bounded_stop_no_http_attempt"
                return
            panel = vote_state([values.get(f"pv|{qid}|{letter}|{judge}") for judge in PANEL])
            secondary_stable = (qid, letter) not in secondary or vote_state([values.get(f"pv|{qid}|{letter}|{judge}") for judge in PANEL if judge != "deepseek-v3-2"], 4)["stable"]
            if panel["stable"] and secondary_stable:
                rec["outcome"] = "stable_majority_no_http_attempt"
                return
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                rec["outcome"] = "queue_deadline_no_http_attempt"
                return
            token = active_trace.set(rec["http_events"])
            item = items[qid]
            prompt = VERIFY.format(q=qtext(item), a=opt(item, letter))
            cap = mt_judge(model)
            reservation = cost(model, cap + len(prompt.encode("utf-8")) + 1024, cap)
            async with lock:
                if state["assumed_budget_committed"] + reservation > args.max_additional_cost or initial_cost + prior_unknown_allowance + state["assumed_budget_committed"] + reservation > 340:
                    rec["outcome"] = "cost_reservation_stop_no_http_attempt"
                    return
                state["assumed_budget_committed"] += reservation
                reserved = reservation
            rec["assumed_cost_reservation"] = reservation
            try:
                result = await asyncio.wait_for(client.chat(model, prompt, cap), timeout=min(args.request_timeout, remaining))
                rec["outcome"] = "response" if result.get("text") else "client_error_after_admission"
            except asyncio.TimeoutError:
                result = {"text": "", "tokens": 0, "completion_tokens": 0, "error": "recovery_timeout_after_admission"}
                rec["outcome"] = "post_admission_timeout_with_http_attempt" if rec["http_events"] else "post_admission_timeout_without_http_start"
        finally:
            if token is not None:
                active_trace.reset(token)
            if acquired:
                semaphores[model].release()
            rec["finished_at"] = time.time()
            if result is not None:
                rec["error"] = result.get("error")
            async with lock:
                if reserved:
                    usable = result is not None and (result.get("tokens") or 0) > 0 and 0 < (result.get("completion_tokens") or 0) <= result["tokens"]
                    attempts = sum(event["event"] == "http_attempt_started" for event in rec["http_events"])
                    unknown = max(0, attempts - int(usable)) * reserved
                    recorded = cost(model, result["tokens"], result["completion_tokens"]) if usable else 0.0
                    state["assumed_budget_committed"] += recorded + unknown - reserved
                    rec["http_attempt_count"] = attempts
                    rec["assumed_unknown_attempt_allowance"] = unknown
                    rec["missing_usage_reservation_retained"] = bool(unknown)
                audit_stream.write(json.dumps(rec, ensure_ascii=False) + "\n")
                audit_stream.flush()
                if result is not None and rec["http_events"]:
                    text = result.get("text", "")
                    row = {"key": key, "model": model, "text": text, "tokens": result.get("tokens") or 0, "completion_tokens": result.get("completion_tokens") or 0, "finish": result.get("finish"), "error": result.get("error"), "ts": round(time.time()), "recovery": True, "timing_outcome": rec["outcome"]}
                    raw_stream.write(json.dumps(row, ensure_ascii=False) + "\n")
                    raw_stream.flush()
                    state["completed"] += 1
                    state["additional_recorded_cost"] += cost(model, row["tokens"], row["completion_tokens"])
                    if text:
                        done[key] = text
                        values[key] = verdict(text)
                    else:
                        state["failures"] += 1
                        if state["failures"] >= args.failure_limit:
                            stopped.set()
    try:
        await asyncio.gather(*(one(qid, letter, model) for qid, letter in wanted for model in args.models))
    finally:
        await client.session.close()
        raw_stream.close()
        audit_stream.close()
    print(json.dumps({"bounded_recovery_complete": True, **state, "timing_log": str(D / "recovery_attempts.jsonl"), "budget_limit": "Assumed-price admission guard, not an invoice cap. Internal retries can increase committed allowances after admission; historical untraced attempts remain unknown."}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", choices=PANEL, required=True)
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--request-timeout", type=float, default=300)
    parser.add_argument("--max-seconds", type=float, default=900)
    parser.add_argument("--failure-limit", type=int, default=8)
    parser.add_argument("--max-additional-cost", type=float, default=25)
    args = parser.parse_args()
    if not 1 <= args.concurrency <= 24 or min(args.request_timeout, args.max_seconds, args.max_additional_cost, args.failure_limit) <= 0:
        parser.error("Recovery limits must be positive and concurrency must be 1..24")
    asyncio.run(main(args))
