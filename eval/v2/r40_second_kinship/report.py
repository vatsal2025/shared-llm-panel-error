import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "latest/source_v3_16_draft/numbers_second_kinship.tex"
WORDS = {"0": "Zero", "1": "One", "2": "Two", "3": "Three"}
TAGS = {"gpt_4o": "Gpt", "non_openai_judges": "NonOai", "gpt_4o_llama_only": "GptLl", "non_openai_judges_llama_only": "NonOaiLl"}


def main():
    blob = (HERE / "result.json").read_bytes()
    result = json.loads(blob)
    macros = {}
    for group, tag in TAGS.items():
        value = result["groups"][group]
        fit = value["slope_non_openai_count"]
        macros[f"SkSlope{tag}"] = f"{fit['slope_points']:.1f}"
        macros[f"SkSlopeCI{tag}"] = f"[{fit['ci95_points'][0]:.1f}, {fit['ci95_points'][1]:.1f}]"
        macros[f"SkPairs{tag}"] = fit["pairs"]
        for level, word in WORDS.items():
            if level not in value["by_non_openai_proxy_count"]:
                continue
            macros[f"Sk{word}{tag}"] = f"{value['by_non_openai_proxy_count'][level]['gap_points']:.1f}"
    assert all(name.isalpha() for name in macros)
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (HERE / "report_receipt.json").write_text(json.dumps({"result_sha256": hashlib.sha256(blob).hexdigest(), "numbers_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "report_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "macros": len(macros)}, indent=1) + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
