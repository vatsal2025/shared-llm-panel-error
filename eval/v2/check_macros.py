import argparse
import re
from collections import Counter
from pathlib import Path

from package_paper import BIBLIOGRAPHY, COMMAND, DEFINITION, GRAPHICS, INPUT, NUMERIC, active_tex, graphic_path, numeric_macros, paper_path, resolve_numeric


def check(source):
    source = source.resolve()
    texts = {}
    errors = []
    visiting = []

    def read(name):
        try:
            path = paper_path(source, name, ".tex")
        except ValueError as error:
            errors.append(str(error))
            return
        if path in visiting:
            errors.append("CYCLIC INPUT " + " -> ".join(p.name for p in [*visiting, path]))
            return
        if path in texts:
            return
        if not path.is_file():
            errors.append(f"MISSING INPUT {path.relative_to(source)}")
            return
        visiting.append(path)
        text = active_tex(path.read_text(encoding="utf-8"))
        texts[path] = text
        for child in INPUT.findall(text):
            read(child)
        visiting.pop()

    read("main.tex")
    definitions = Counter(
        macro
        for text in texts.values()
        for macro in DEFINITION.findall(text)
    )
    used = {}
    for path, text in texts.items():
        for macro in COMMAND.findall(DEFINITION.sub("", text)):
            if NUMERIC.fullmatch(macro):
                used.setdefault(macro, set()).add(path.name)
        for figure in GRAPHICS.findall(text):
            try:
                graphic_path(source, figure)
            except (ValueError, FileNotFoundError) as error:
                errors.append(str(error))
    missing = sorted(set(used) - definitions.keys())
    errors.extend(f"MISSING {macro} {sorted(used[macro])}" for macro in missing)
    errors.extend(f"DUPLICATE MACRO {macro}" for macro, count in definitions.items() if count > 1)
    try:
        resolve_numeric(numeric_macros(texts))
    except ValueError as error:
        errors.append(str(error))
    citations = set(
        key.strip()
        for text in texts.values()
        for group in re.findall(r"\\cite\w*\*?(?:\[[^\]]*\])*\{([^}]+)\}", text)
        for key in group.split(",")
    )
    bibfiles = set(name.strip() for text in texts.values() for group in BIBLIOGRAPHY.findall(text) for name in group.split(","))
    keys = set()
    for name in sorted(bibfiles):
        try:
            path = paper_path(source, name, ".bib")
        except ValueError as error:
            errors.append(str(error))
            continue
        if not path.is_file():
            errors.append(f"MISSING BIB {name}")
        else:
            keys.update(re.findall(r"@\w+\{([^,\s]+),", path.read_text(encoding="utf-8")))
    errors.extend(f"MISSING CITE {key}" for key in sorted(citations - keys))
    print(f"defined {len(definitions)}, used {len(used)}, missing {len(missing)}")
    print(f"cites {len(citations)}, bib {len(keys)}, missing cites {sorted(citations - keys)}, uncited bib {sorted(keys - citations)}")
    for error in errors:
        print("  " + error)
    return bool(errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", nargs="?", type=Path, default=Path(__file__).resolve().parents[2] / "latest" / "source_v3")
    raise SystemExit(check(parser.parse_args().source))
