from __future__ import annotations

import json

from common import D


def main():
    source = D / "audit_sample.json"
    if not source.exists():
        raise RuntimeError("The final audit sample has not frozen")
    sample = json.loads(source.read_text(encoding="utf-8"))
    fields = ("qid", "stratum", "title", "question", "options", "key", "support", "passage", "source_created", "source_url")
    review = [{key: item.get(key) for key in fields} for item in sample]
    target = D / "audit_review.json"
    target.write_text(json.dumps(review, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Prepared source-consistency review", len(review), str(target), flush=True)


if __name__ == "__main__":
    main()
