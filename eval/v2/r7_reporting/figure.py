import ast
import hashlib
import json
from collections import Counter
from pathlib import Path

import matplotlib
import numpy as np
from scipy.stats import norm


matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PROXIES = ("gpt-oss-120b", "llama-3-3-70b", "llama-4-maverick", "phi-4-reasoning")
PANEL = ("gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1")


def rows(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue


def main():
    hashes = json.loads((HERE / "figure_input_hashes.json").read_text(encoding="utf-8"))
    for name, expected in hashes.items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
    excluded = set(json.loads((ROOT / "eval/v2/data/key_check.json").read_text(encoding="utf-8"))["exclude"])
    metadata = {}
    for item in rows(ROOT / "eval/p1/data/items.jsonl"):
        meta = item.get("meta")
        try:
            meta = ast.literal_eval(meta) if isinstance(meta, str) else meta
        except (ValueError, SyntaxError):
            meta = {}
        if (meta or {}).get("error_type") == "ok" and item.get("gt") and item["qid"] not in excluded:
            metadata[item["qid"]] = {"key": item["gt"], "subject": (meta or {}).get("subject", "?")}
    answers = {}
    for name in ("cot__fast", "cot__kimi", "cot__mai", "cot__phi"):
        for record in rows(ROOT / f"eval/p1/data/raw/{name}.jsonl"):
            answers.setdefault(record["qid"], {})[record["model"]] = record.get("ans")
    eligible = []
    for qid, outputs in answers.items():
        if qid not in metadata or not all(outputs.get(model) for model in PROXIES + PANEL):
            continue
        key = metadata[qid]["key"]
        counts = Counter(outputs[model] for model in PROXIES if outputs[model] != key)
        if counts:
            candidate = sorted(counts, key=lambda option: (-counts[option], option))[0]
        else:
            options = [option for option in "ABCD" if option != key]
            candidate = options[int(hashlib.md5(qid.encode()).hexdigest(), 16) % len(options)]
        eligible.append({"qid": qid, "subject": metadata[qid]["subject"], "s": sum(outputs[model] == candidate for model in PROXIES), "hits": sum(outputs[model] == candidate for model in PANEL), "candidate": candidate})
    subjects = sorted({item["subject"] for item in eligible})
    order = np.random.default_rng(0).permutation(len(subjects))
    training_subjects = {subjects[index] for index in order[:len(subjects) // 2]}
    test = [item for item in eligible if item["subject"] not in training_subjects]
    train_n = len(eligible) - len(test)
    points = []
    z = float(norm.ppf(0.975))
    for count in range(5):
        group = [item for item in test if item["s"] == count]
        n = len(group)
        hits = sum(item["hits"] >= 3 for item in group)
        mean = hits / n
        denominator = 1 + z * z / n
        center = (mean + z * z / (2 * n)) / denominator
        half = z * np.sqrt(mean * (1 - mean) / n + z * z / (4 * n * n)) / denominator
        points.append({"s": count, "n": n, "majority_count": hits, "rate": mean, "wilson_95": [center - half, center + half]})
    record = {"input_sha256": hashes, "seed": 0, "excluded_qids": sorted(excluded), "train_subjects": sorted(training_subjects), "test_subjects": sorted(set(subjects) - training_subjects), "train_n": train_n, "test_n": len(test), "points": points, "test_items": test, "interpretation": "Descriptive selected-option answer-generation agreement. Fixed tested judges; item-level Wilson intervals. No fitted curve, mechanistic identification, or proposal-verification outcome."}
    (HERE / "figure_results.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    plt.rcParams.update({"font.size": 8, "font.family": "serif", "axes.spines.top": False, "axes.spines.right": False})
    fig, axis = plt.subplots(figsize=(3.4, 2.45))
    rates = np.array([point["rate"] for point in points]) * 100
    bounds = np.array([point["wilson_95"] for point in points]) * 100
    axis.errorbar(range(5), rates, yerr=np.vstack((rates - bounds[:, 0], bounds[:, 1] - rates)), fmt="o", capsize=3, color="#a12a2a")
    axis.set_xticks(range(5), [str(point["s"]) + "\n(n=" + str(point["n"]) + ")" for point in points])
    axis.set_xlabel("Proxies choosing the selected option (s of 4)")
    axis.set_ylabel("Panel majority chooses\nselected option (%)")
    axis.set_ylim(-2, 100)
    axis.set_xlim(-0.3, 4.3)
    axis.grid(axis="y", color="#dddddd", linewidth=0.5)
    fig.tight_layout()
    figure = ROOT / "latest/source_v3/figs/model_observed.pdf"
    fig.savefig(figure, metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)
    macros = "\\newcommand{\\RFigNTrain}{" + str(train_n) + "}\n\\newcommand{\\RFigNTest}{" + str(len(test)) + "}\n"
    (ROOT / "latest/source_v3/numbers_figure.tex").write_text(macros, encoding="utf-8")
    print(json.dumps({"train_n": train_n, "test_n": len(test), "points": points, "figure": str(figure)}, indent=2))


if __name__ == "__main__":
    main()
