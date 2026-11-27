import hashlib
import importlib.util
import json
import random
import sqlite3
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "latest/source_v3_16_draft/figs/belief.pdf"
DRAWS = 10000

spec = importlib.util.spec_from_file_location("frozen_belief", HERE / "analyze.py")
frozen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(frozen)


def load_pairs():
    items = json.loads((HERE / "data/items.json").read_text(encoding="utf-8"))
    requests = json.loads((HERE / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect((HERE / "data/collection.sqlite3").as_uri() + "?mode=ro", uri=True)
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    answers = {}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        answers.setdefault(job["qid"], {})[job["model"]] = frozen.extract(items[job["qid"]]["candidate"], frozen.response_text(response)) if status == 200 and response else None
    votes = frozen.load_verdicts()
    pairs = []
    for qid in sorted(items):
        item = items[qid]
        for model in frozen.PANEL:
            own = answers.get(qid, {}).get(model)
            shared = frozen.binary(votes["shared"][qid].get(model))
            unchosen = frozen.binary(votes["unchosen"][qid].get(model))
            if own is None or shared is None or unchosen is None:
                continue
            belief = "holds_S" if own == item["shared"] else "holds_key" if own == item["key"] else "other"
            pairs.append({"qid": qid, "stratum": str(item["stratum"]), "belief": belief, "S": shared, "U": unchosen})
    return pairs


def cluster_interval(cell, proposal, seed):
    groups = {}
    for pair in cell:
        groups.setdefault(pair["qid"], []).append(pair[proposal])
    keys = sorted(groups)
    rng = random.Random(seed)
    draws = []
    for _ in range(DRAWS):
        total = 0
        count = 0
        for _ in keys:
            values = groups[keys[rng.randrange(len(keys))]]
            total += sum(values)
            count += len(values)
        draws.append(100 * total / count)
    draws.sort()
    return draws[int(0.025 * DRAWS)], draws[int(0.975 * DRAWS) - 1]


def series(pairs, analysis, belief, proposal, seed):
    values, low, high = [], [], []
    for offset, stratum in enumerate(("1", "2", "3")):
        cell = [pair for pair in pairs if pair["stratum"] == stratum and pair["belief"] == belief]
        frozen_cell = analysis["conditioned"][f"{stratum}|{belief}"]
        assert len(cell) == frozen_cell["pairs"] and sum(pair[proposal] for pair in cell) == frozen_cell[f"{proposal}_accepted"]
        value = 100 * sum(pair[proposal] for pair in cell) / len(cell)
        lower, upper = cluster_interval(cell, proposal, seed + offset)
        values.append(value)
        low.append(value - lower)
        high.append(upper - value)
    return values, [low, high]


def main():
    blob = (HERE / "data/analysis.json").read_bytes()
    analysis = json.loads(blob)
    pairs = load_pairs()
    plt.rcParams.update({"font.size": 7.5, "font.family": "serif", "axes.spines.top": False, "axes.spines.right": False})
    figure, axis = plt.subplots(figsize=(3.45, 2.3))
    x = [0, 1, 2]
    lines = (("holds_S", "S", "Shared answer; judge's own answer is the shared one", "#7b241c", "o", "-"), ("holds_key", "S", "Shared answer; judge's own answer is the key", "#c0392b", "s", "-"), ("holds_key", "U", "Unchosen answer; judge's own answer is the key", "#7f8c8d", "^", "--"))
    offsets = ((0, 7, "center"), (0.1, 3, "left"), (0.1, -3, "left"))
    for index, ((belief, proposal, label, colour, marker, style), (dx, dy, align)) in enumerate(zip(lines, offsets)):
        values, error = series(pairs, analysis, belief, proposal, 2690 + 10 * index)
        axis.errorbar(x, values, yerr=error, color=colour, marker=marker, linestyle=style, linewidth=1.0, markersize=3.5, capsize=2, elinewidth=0.7, label=label)
        for xi, value in zip(x, values):
            axis.text(xi + dx, value + dy, f"{value:.0f}", fontsize=6.0, va="center", ha=align, color=colour)
    axis.set_xticks(x)
    axis.set_xticklabels(["1 of 4", "2 of 4", "3 or 4 of 4"])
    axis.set_xlim(-0.25, 2.45)
    axis.set_ylim(0, 122)
    axis.set_yticks([0, 20, 40, 60, 80, 100])
    axis.set_xlabel("Proxies giving the shared wrong answer")
    axis.set_ylabel("Judge acceptance (%)")
    axis.legend(frameon=False, fontsize=6.0, loc="upper left")
    figure.tight_layout(pad=0.3)
    OUT.parent.mkdir(exist_ok=True)
    figure.savefig(OUT, bbox_inches="tight", pad_inches=0.02, metadata={"CreationDate": None, "ModDate": None})
    (HERE / "data/figure_receipt.json").write_text(json.dumps({"analysis_sha256": hashlib.sha256(blob).hexdigest(), "figure_sha256": hashlib.sha256(OUT.read_bytes()).hexdigest(), "figure_code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "intervals": "question-cluster percentile bootstrap, 10000 draws"}, indent=1) + "\n", encoding="utf-8")
    print("written", OUT)


if __name__ == "__main__":
    main()
