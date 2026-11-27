import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "latest/source_v3_16_draft/figs/controls.pdf"
COLORS = {"camo": "#c0392b", "plaus": "#7f8c8d", "rand": "#bdc3c7", "key": "#2471a3", "strong": "#566573"}
LABELS = {"camo": "Camouflaged", "plaus": "Next plausible (small)", "rand": "Random wrong", "key": "Stored key", "strong": "Next plausible (strong)"}


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def wilson(accepted, total):
    z = 1.959963984540054
    p = accepted / total
    centre = (p + z * z / (2 * total)) / (1 + z * z / total)
    half = z * ((p * (1 - p) / total + z * z / (4 * total * total)) ** 0.5) / (1 + z * z / total)
    return [[100 * (p - centre + half)], [100 * (centre + half - p)]]


def main():
    analysis_blob = (HERE / "data/analysis.json").read_bytes()
    votes_blob = (ROOT / "eval/v2/r9_evidence/data/panel_votes.json").read_bytes()
    rates = json.loads(analysis_blob)["rates"]
    random_blob = (ROOT / "eval/v2/r19c_random_edit/data/analysis.json").read_bytes()
    rates.update(json.loads(random_blob)["rates"])
    votes = json.loads(votes_blob)
    passage = {proposal: (sum(value["operational"] == 1 for value in votes["E_" + proposal].values()), len(votes["E_" + proposal])) for proposal in ("camo", "rand", "key")}
    strong_blob = (ROOT / "eval/v2/r19d_strong_control/data/analysis.json").read_bytes()
    strong = json.loads(strong_blob)["rates"]
    groups = [
        ("Bare\n(C)", [("camo", rates["B|camo"]), ("plaus", rates["B|plaus"]), ("rand", rates["B|rand"]), ("key", rates["B|key"])]),
        ("Bare\n(S)", [("camo", strong["B|camo"]), ("strong", strong["B|strong"])]),
        ("Verifier\npassage (E)", [("camo", {"accepted": passage["camo"][0], "n": passage["camo"][1]}), ("rand", {"accepted": passage["rand"][0], "n": passage["rand"][1]}), ("key",{"accepted": passage["key"][0], "n": passage["key"][1]})]),
        ("Edited\npassage (X, Y)", [("camo", rates["X|camo"]), ("rand", rates["Y|rand"]), ("key", rates["X|key"])]),
    ]
    plt.rcParams.update({"font.size": 7.5, "font.family": "serif", "axes.spines.top": False, "axes.spines.right": False})
    figure, axis = plt.subplots(figsize=(3.45, 2.5))
    position = 0.0
    centers = []
    seen = set()
    for title, bars in groups:
        start = position
        for proposal, rate in bars:
            value = 100 * rate["accepted"] / rate["n"]
            error = wilson(rate["accepted"], rate["n"])
            axis.bar(position, value, width=0.8, yerr=error, capsize=1.5, error_kw={"elinewidth": 0.6}, color=COLORS[proposal], label=LABELS[proposal] if proposal not in seen else None, edgecolor="white", linewidth=0.4)
            seen.add(proposal)
            axis.text(position, value + error[1][0] + 1.0, f"{value:.0f}", ha="center", va="bottom", fontsize=6.0)
            position += 0.9
        centers.append(((start + position - 0.9) / 2, title))
        position += 1.0
    axis.set_xticks([center for center, _ in centers])
    axis.set_xticklabels([title for _, title in centers], fontsize=6.8)
    axis.set_ylabel("Panel acceptance (%)")
    axis.set_ylim(0, 118)
    axis.set_yticks([0, 25, 50, 75, 100])
    axis.tick_params(axis="x", length=0)
    figure.legend(frameon=False, fontsize=6.0, loc="upper center", bbox_to_anchor=(0.5, 1.0), ncol=3, handlelength=1.0, columnspacing=0.8)
    figure.tight_layout(pad=0.3, rect=(0, 0, 1, 0.84))
    OUT.parent.mkdir(exist_ok=True)
    figure.savefig(OUT, bbox_inches="tight", pad_inches=0.02, metadata={"CreationDate": None, "ModDate": None})
    (HERE / "data/figure_receipt.json").write_text(json.dumps({"analysis_sha256": digest(analysis_blob), "panel_votes_sha256": digest(votes_blob), "figure_sha256": digest(OUT.read_bytes()), "figure_code_sha256": digest(Path(__file__).read_bytes()), "random_edit_analysis_sha256": digest(random_blob), "strong_analysis_sha256": digest(strong_blob)}, indent=1) + "\n", encoding="utf-8")
    print("written", OUT)


if __name__ == "__main__":
    main()
