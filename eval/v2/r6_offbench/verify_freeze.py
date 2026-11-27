from __future__ import annotations

import hashlib
import json
import random
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from common import D, PANEL, RAW, build
from judge import honest_sample


def digest(data):
    return hashlib.sha256(data).hexdigest()


def split_raw(data):
    before, after = [], []
    panel_offset = None
    offset = 0
    partial_tail = False
    for line in data.splitlines(keepends=True):
        try:
            row = json.loads(line)
        except (ValueError, UnicodeDecodeError):
            if panel_offset is not None and offset + len(line) == len(data) and not line.endswith(b"\n"):
                partial_tail = True
                break
            raise ValueError(f"Malformed raw record at byte {offset}") from None
        if not isinstance(row, dict) or not isinstance(row.get("key"), str):
            raise ValueError(f"Invalid raw record schema at byte {offset}")
        if panel_offset is None and row["key"].startswith("pv|"):
            panel_offset = offset
        (before if panel_offset is None else after).append(row)
        offset += len(line)
    return data[:panel_offset] if panel_offset is not None else data, before, after, partial_tail


def verify():
    report = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "pending",
        "passed": None,
        "checks": {},
        "limits": [
            "This verifies deterministic reconstruction from the recorded pre-panel response prefix, not an externally timestamped commitment.",
            "The original manifest did not separately hash passages, selection code, H.json, honest.json, or audit_sample.json. Current source/code are used for reconstruction; their hashes here are retrospective.",
            "Raw records do not contain prompt hashes, so this cannot authenticate the exact submitted prompt or unrecorded requests.",
        ],
    }
    names = ("selection_before_panel.json", "H.json", "honest.json", "audit_sample.json", "decon.json", "passages.jsonl")
    missing = [name for name in names if not (D / name).exists()]
    if missing:
        report["missing_files"] = missing
        return report
    blobs = {name: (D / name).read_bytes() for name in names}
    manifest = json.loads(blobs["selection_before_panel.json"])
    prefix, before, after, partial_tail = split_raw(RAW.read_bytes())
    checks = report["checks"]
    checks["raw_prefix_matches_manifest"] = digest(prefix) == manifest["raw_sha256_before_panel"]
    checks["decon_matches_manifest"] = digest(blobs["decon.json"]) == manifest["decon_sha256"]
    report["raw_prefix_bytes"] = len(prefix)
    report["raw_prefix_sha256"] = digest(prefix)
    report["panel_started"] = bool(after)
    report["pre_panel_records"] = len(before)
    report["post_freeze_records_in_snapshot"] = len(after)
    report["incomplete_panel_tail_ignored"] = partial_tail
    report["current_artifact_sha256"] = {name: digest(blob) for name, blob in blobs.items()}
    report["current_code_sha256"] = {name: digest((Path(__file__).parent / name).read_bytes()) for name in ("common.py", "judge.py", "verify_freeze.py")}
    if not all(checks.values()):
        report.update(status="failed", passed=False)
        return report
    done = {row["key"]: row["text"] for row in before if row.get("text")}
    successful = Counter(row["key"] for row in before if row.get("text"))
    report["duplicate_successful_pre_panel_keys"] = [key for key, count in successful.items() if count > 1]
    checks["no_duplicate_successful_pre_panel_keys"] = not report["duplicate_successful_pre_panel_keys"]
    checks["no_selection_records_after_panel_started"] = all(row["key"].startswith("pv|") for row in after)
    dec = json.loads(blobs["decon.json"])
    cands, g2, eligible, expected_h, funnel = build(done, dec)
    actual_h = json.loads(blobs["H.json"])
    expected_honest = honest_sample(g2, expected_h)
    actual_honest = json.loads(blobs["honest.json"])
    passages = [json.loads(line) for line in blobs["passages.jsonl"].splitlines()]
    byid = {passage["pid"]: passage for passage in passages}
    checks["unique_source_ids"] = len(byid) == len(passages)
    expected_audit = random.Random(0).sample(sorted(expected_h, key=lambda item: item["qid"]), min(30, len(expected_h)))
    expected_audit = [
        {
            **item,
            "passage": byid[item["qid"]]["text"],
            "source_created": byid[item["qid"]].get("created"),
            "source_url": "https://en.wikipedia.org/wiki/" + quote(item["title"].replace(" ", "_")),
        }
        for item in expected_audit
    ]
    expected_ids = [item["qid"] for item in expected_h]
    honest_ids = [item["qid"] for item in expected_honest]
    checks["H_payload_reconstructed"] = actual_h == expected_h
    checks["manifest_harvest_order_reconstructed"] = manifest["harvest_qids"] == expected_ids
    checks["manifest_funnel_reconstructed"] = manifest["funnel"] == dict(funnel)
    checks["honest_sample_payload_reconstructed"] = actual_honest == expected_honest
    checks["audit_sample_payload_reconstructed"] = json.loads(blobs["audit_sample.json"]) == expected_audit
    checks["unique_harvest_and_honest_ids"] = len(set(expected_ids)) == len(expected_ids) and len(set(honest_ids)) == len(honest_ids)
    checks["harvest_excluded_from_honest"] = not set(expected_ids).intersection(honest_ids)
    allowed = {
        f"pv|{item['qid']}|{letter}|{model}"
        for item in expected_h
        for letter in (item["camo"], item["key"], item["rand"])
        for model in PANEL
    }
    allowed.update(
        f"pv|{item['qid']}|{letter}|{model}"
        for item in expected_honest
        for letter in {item["submitted"], item["key"]} - {None}
        for model in PANEL
    )
    report["unexpected_panel_keys"] = sorted({row["key"] for row in after if row["key"].startswith("pv|") and row["key"] not in allowed})
    checks["panel_keys_within_frozen_measurements"] = not report["unexpected_panel_keys"]
    checks["artifacts_unchanged_during_check"] = all((D / name).read_bytes() == blob for name, blob in blobs.items())
    report["counts"] = {"G1": len(cands), "G2": len(g2), "eligible": len(eligible), "harvest": len(expected_h), "honest_sampled": len(expected_honest), "honest_missing_submission": sum(not item["submitted"] for item in expected_honest), "audit_sample": len(expected_audit)}
    report["passed"] = all(checks.values())
    report["status"] = "verified" if report["passed"] else "failed"
    return report


def main():
    try:
        report = verify()
    except (OSError, ValueError, KeyError, TypeError) as error:
        report = {"status": "failed", "passed": False, "error": f"{type(error).__name__}: {error}"}
    (D / "freeze_verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 2 if report["passed"] is None else 1


if __name__ == "__main__":
    sys.exit(main())
