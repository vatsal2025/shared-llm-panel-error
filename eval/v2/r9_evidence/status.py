import json
import sqlite3
import time
from collections import Counter
from pathlib import Path

from collect import parsed_verdict, response_text


data = Path(__file__).resolve().parent / "data"
connection = sqlite3.connect(f"file:{(data / 'collection.sqlite3').as_posix()}?mode=ro", uri=True)
try:
    groups = {}
    for stage, model, admitted, finished, status, response, error, cost, complete in connection.execute("SELECT stage, model, admitted, finished, http_status, response_json, error, charged, complete_usage FROM requests"):
        row = groups.setdefault(f"{stage}|{model}", {"admitted": 0, "finished": 0, "http_200": 0, "format_parsed": 0, "pending": 0, "complete_usage": 0, "assumed_committed_usd": 0.0, "errors": Counter(), "finish_reasons": Counter()})
        row["admitted"] += 1
        row["finished"] += finished is not None
        row["pending"] += finished is None
        row["http_200"] += status == 200
        row["complete_usage"] += complete
        row["assumed_committed_usd"] += cost
        if error:
            row["errors"][error] += 1
        if response:
            value = json.loads(response)
            choices = value.get("choices") or []
            if choices:
                row["finish_reasons"][str(choices[0].get("finish_reason"))] += 1
            if stage != "audit":
                row["format_parsed"] += parsed_verdict(response_text(value)) is not None
    for row in groups.values():
        row["assumed_committed_usd"] = round(row["assumed_committed_usd"], 4)
    for name, row in groups.items():
        if name.startswith("audit|"):
            row["format_parsed"] = None
            row["format_note"] = "Audit JSON schema is evaluated only after all collection closes"
    metadata = {key: json.loads(value) for key, value in connection.execute("SELECT key, value FROM metadata") if key.startswith(("start:", "stop_all", "failures:"))}
    print(json.dumps({"checked_at": time.time(), "groups": groups, "metadata": metadata}, indent=2))
finally:
    connection.close()
