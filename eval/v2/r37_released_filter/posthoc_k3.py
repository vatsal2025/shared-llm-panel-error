import json
import re
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PATTERN = re.compile(r"(?i)the answer is\s*\(?\s*([ABCD])\s*\)?")


def main():
    items = json.loads((ROOT / "eval/v2/r26_panel_belief/data/items.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(HERE / "data/collection.sqlite3")
    latest = {}
    for key, _, status, raw in database.execute("SELECT id, attempt, http_status, response_json FROM responses ORDER BY attempt"):
        if status == 200 and raw:
            latest[key] = json.loads(raw)
    result = {"status": "post hoc; agreement counted over the three proxies other than the filter model gpt-oss-120b", "by_other_proxies_giving_S": {}}
    for qid, item in items.items():
        k3 = sum(item["proxy_answers"][proxy] == item["shared"] for proxy in item["proxy_answers"] if proxy != "gpt-oss-120b")
        response = latest.get(f"filter|{qid}|easiness")
        text = ((response or {}).get("choices") or [{}])[0].get("message", {}).get("content") if response else ""
        found = PATTERN.findall(text or "")
        answer = found[-1].upper() if found else None
        cell = result["by_other_proxies_giving_S"].setdefault(str(k3), {"n": 0, "key": 0, "shared": 0, "unchosen": 0})
        cell["n"] += 1
        for label in ("key", "shared", "unchosen"):
            cell[label] += answer == item[label]
    result["by_other_proxies_giving_S"] = dict(sorted(result["by_other_proxies_giving_S"].items()))
    (HERE / "data/posthoc_k3.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
