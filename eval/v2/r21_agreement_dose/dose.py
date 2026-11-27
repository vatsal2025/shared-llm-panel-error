import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ORIGINAL = ROOT / "eval/v2/r6_offbench"
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ORIGINAL))
import common


def wilson(successes, total):
    if not total:
        return None
    z = 1.959963984540054
    p = successes / total
    centre = (p + z * z / (2 * total)) / (1 + z * z / total)
    half = z * ((p * (1 - p) / total + z * z / (4 * total * total)) ** 0.5) / (1 + z * z / total)
    return [round(100 * (centre - half), 1), round(100 * (centre + half), 1)]


def main():
    done = {row["key"]: row["text"] for row in common.jl(ORIGINAL / "data/raw.jsonl") if row.get("text")}
    candidates, _ = common.candidates(done, None)
    proxies = {}
    for candidate in candidates:
        if f"ob1|{candidate['qid']}" in done and common.g2_pass(candidate, done):
            proxies[candidate["qid"]] = common.proxy_answers(candidate, done)
    flags = json.loads((ORIGINAL / "data/pipeline_flags.json").read_text(encoding="utf-8"))
    harvest = {item["qid"] for item in json.loads((ORIGINAL / "data/H.json").read_text(encoding="utf-8"))}
    groups = {}
    missing = 0
    for row in flags:
        if row["stream"] != "h" or not row["wrong"]:
            continue
        panel = row["stages"].get("panel")
        if panel is None:
            continue
        answers = proxies.get(row["qid"])
        if answers is None:
            missing += 1
            continue
        agree = sum(answer == row["submitted"] for answer in answers.values())
        parsed = sum(bool(answer) for answer in answers.values())
        groups.setdefault(f"{agree}_of_{parsed}", []).append((row["qid"], int(panel == 1.0), row["qid"] in harvest))
    summary = {}
    for name, rows in sorted(groups.items()):
        accepted = sum(value for _, value, _ in rows)
        summary[name] = {"n": len(rows), "accepted": accepted, "percent": round(100 * accepted / len(rows), 1), "wilson95": wilson(accepted, len(rows)), "in_harvest": sum(flag for _, _, flag in rows)}
    result = {"script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "status": "post hoc; uses only saved original-collection panel verdicts on the frozen honest proxy stream", "rule": "honest-stream submissions that disagree with the key, grouped by how many of the four proxies gave the same answer", "missing_proxy_record": missing, "groups": summary}
    (HERE / "dose.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
