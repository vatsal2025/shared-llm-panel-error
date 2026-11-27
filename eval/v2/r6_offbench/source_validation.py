from __future__ import annotations

import hashlib
import json
from collections import Counter

from common import D, jl, norm, source_valid
from source import SKIP_SEC


def validate():
    path = D / "passages.jsonl"
    rows = list(jl(path))
    titles_path = D / "vital4_titles.json"
    titles = set(json.loads(titles_path.read_text(encoding="utf-8")))
    new = [row for row in rows if row["stratum"] == "new"]
    vital = [row for row in rows if row["stratum"] == "vital"]
    dates = sorted(row["created"] for row in new if row.get("created"))
    counts = Counter(row["stratum"] for row in rows)
    unique = {field: len({row[field] for row in rows}) for field in ("pid", "pageid", "text")}
    unique["normalized_title"] = len({norm(row["title"]) for row in rows})
    checks = {
        "unique_source_fields": all(value == len(rows) for value in unique.values()),
        "passage_lengths_400_to_2500": all(400 <= len(row["text"]) <= 2500 for row in rows),
        "dated_new_records_in_window": all(source_valid(row) for row in new if row.get("created")),
        "vital_section_metadata_present": all(row.get("section") for row in vital),
        "vital_excluded_sections_absent": all(not SKIP_SEC.match(row.get("section", "").strip()) for row in vital),
        "vital_titles_in_cached_index_link_pool": all(row["title"] in titles for row in vital),
    }
    return {
        "status": "cached_metadata_checks_pass" if all(checks.values()) else "metadata_check_failure",
        "sources": len(rows), "by_stratum": dict(counts), "source_valid": sum(source_valid(row) for row in rows),
        "excluded_source_qids": [row["pid"] for row in rows if not source_valid(row)],
        "new_dated": len(dates), "new_missing_creation": len(new) - len(dates),
        "new_date_range": [dates[0], dates[-1]] if dates else None,
        "unique_counts": unique, "checks": checks, "vital_index_link_pool_titles": len(titles),
        "passages_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "vital_title_cache_sha256": hashlib.sha256(titles_path.read_bytes()).hexdigest(),
        "limitations": [
            "The vital-labelled pool contains mainspace links scraped from Level-4 index pages; formal vital-list membership is not authenticated.",
            "Tail sources are filtered Wikipedia random-page draws. No page-traffic measurements establish low traffic.",
            "Creation timestamps establish article recency, not fact novelty or exclusion from model training.",
            "Cached passages have no revision IDs or per-item retrieval timestamps; touched timestamps are not substitutes.",
        ],
    }


def main():
    report = validate()
    (D / "source_validation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "excluded_source_qids"}, indent=2))


if __name__ == "__main__":
    main()
