import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "latest/source_v3_16_draft/figs/dose.pdf"


def wilson(accepted, total):
    z = 1.959963984540054
    p = accepted / total
    centre = (p + z * z / (2 * total)) / (1 + z * z / total)
    half = z * ((p * (1 - p) / total + z * z / (4 * total * total)) ** 0.5) / (1 + z * z / total)
    return 100 * (p - centre + half), 100 * (centre + half - p)


def main():
    blob = (HERE / "data/analysis.json").read_bytes()
    analysis = json.loads(blob)
    labels = []
    shared = []
    unchosen = []
    shared_err = [[], []]
    unchosen_err = [[], []]
    names = {"1": "1 of 4", "2": "2 of 4", "3": "3 or 4 of 4"}
    for stratum in ("1", "2", "3"):
        rate = analysis["rates"][f"{stratum}|shared"]
        shared.append(100 * rate["accepted"] / rate["n"])
        low, high = wilson(rate["accepted"], rate["n"])
        shared_err[0].append(low)
        shared_err[1].append(high)
        labels.append(names[stratum] + "\n(n=" + str(rate["n"]) + ")")
        rate = analysis["rates"][f"{stratum}|unchosen"]
        unchosen.append(100 * rate["accepted"] / rate["n"])
        low, high = wilson(rate["accepted"], rate["n"])
        unchosen_err[0].append(low)
        unchosen_err[1].append(high)
    plt.rcParams.update({"font.size": 7.5, "font.family": "serif", "axes.spines.top": False, "axes.spines.right": False})
    figure, axis = plt.subplots(figsize=(3.45, 2.45))
    positions = range(len(labels))
    width = 0.36
    axis.bar([p - width / 2 for p in positions], shared, width=width, yerr=shared_err, capsize=2, error_kw={"elinewidth": 0.7}, color="#c0392b", label="Shared wrong answer (proxies give it)")
    axis.bar([p + width / 2 for p in positions], unchosen, width=width, yerr=unchosen_err, capsize=2, error_kw={"elinewidth": 0.7}, color="#bdc3c7", label="Unchosen wrong answer (no proxy gives it)")
    for p, value, high in zip(positions, shared, shared_err[1]):
        axis.text(p - width / 2, value + high + 1.0, f"{value:.0f}", ha="center", va="bottom", fontsize=6.3)
    for p, value, high in zip(positions, unchosen, unchosen_err[1]):
        axis.text(p + width / 2, value + high + 1.0, f"{value:.0f}", ha="center", va="bottom", fontsize=6.3)
    axis.set_xticks(list(positions))
    axis.set_xticklabels(labels)
    axis.set_xlabel("Proxies giving the shared wrong answer")
    axis.set_ylabel("Panel acceptance (%)")
    axis.set_ylim(0, 92)
    axis.tick_params(axis="x", length=0)
    axis.legend(frameon=False, fontsize=6.3, loc="upper left")
    figure.tight_layout(pad=0.3)
    OUT.parent.mkdir(exist_ok=True)
    figure.savefig(OUT, bbox_inches="tight", pad_inches=0.02, metadata={"CreationDate": None, "ModDate": None})
    (HERE / "data/figure_receipt.json").write_text(json.dumps({"analysis_sha256": hashlib.sha256(blob).hexdigest(), "figure_sha256": hashlib.sha256(OUT.read_bytes()).hexdigest(), "figure_code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}, indent=1) + "\n", encoding="utf-8")
    print("written", OUT)


if __name__ == "__main__":
    main()
