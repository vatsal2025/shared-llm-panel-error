import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "latest/source_v3_16_draft/numbers_filter.tex"
WORDS = {"1": "One", "2": "Two", "3": "Three"}


def main():
    result = json.loads((HERE / "result.json").read_text(encoding="utf-8"))
    macros = {"FiN": result["all"]["n"], "FiKey": result["all"]["key"], "FiShared": result["all"]["shared"], "FiUnchosen": result["all"]["unchosen"]}
    for s, word in WORDS.items():
        cell = result["by_stratum"][s]
        macros[f"Fi{word}N"] = cell["n"]
        for label, tag in (("key", "Key"), ("shared", "Shared"), ("unchosen", "Unchosen")):
            macros[f"Fi{word}{tag}"] = cell[label]
    assert all(name.isalpha() for name in macros)
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (HERE / "report_receipt.json").write_text(json.dumps({"numbers_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "report_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}, indent=1) + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
