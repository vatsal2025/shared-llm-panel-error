from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from datasets import Dataset

from common import D


def main():
    cache = Path.home() / ".cache" / "huggingface" / "datasets"
    rows, sources = [], []
    for name in ("edinburgh-dawg___mmlu-redux", "edinburgh-dawg___mmlu-redux-2.0"):
        root = cache / name
        for path in sorted(root.rglob("*.arrow")):
            ds = Dataset.from_file(str(path))
            source = name.split("___")[1]
            for row in ds:
                rows.append({"src": source, "q": row["question"], "o": list(row["choices"])})
            sources.append({"file": str(path.relative_to(cache)), "rows": len(ds), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    out = D / "bench_extra.jsonl"
    with out.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    meta = {"rows": len(rows), "by_source": dict(Counter(row["src"] for row in rows)), "sha256": hashlib.sha256(out.read_bytes()).hexdigest(), "files": sources}
    (D / "bench_extra_log.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    base = D / "bench_corpus.jsonl"
    coverage = json.loads((D / "bench_corpus_log.json").read_text(encoding="utf-8"))
    coverage.update(meta["by_source"])
    manifest = {"coverage": coverage, "total_rows": sum(value for value in coverage.values() if isinstance(value, int)), "base_sha256": hashlib.sha256(base.read_bytes()).hexdigest(), "extra_sha256": meta["sha256"], "ngram_rules": {"13": "candidate question plus options against benchmark question plus options; any common contiguous 13-token span rejects", "8": "maximum over individual benchmark question-plus-options items of matching distinct candidate-question 8-grams divided by all distinct candidate-question 8-grams; fraction at least 0.5 rejects; fraction is zero when the question has fewer than 8 tokens"}, "embedding": {"model": "sentence-transformers/all-MiniLM-L6-v2", "stored_dtype": "float16", "normalized": True, "threshold": 0.8, "benchmark_question_char_limit": 1000}, "limits": ["GPQA main/extended and HLE unavailable (gated)", "GPQA-Diamond contains question text only in the inherited corpus", "MMLU uses test, validation and dev; Redux/Redux 2.0 use locally cached test sets", "Passing this corpus does not demonstrate absence from all benchmarks or training data"]}
    (D / "benchmark_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("Added cached corpus coverage", meta["by_source"], flush=True)


if __name__ == "__main__":
    main()
