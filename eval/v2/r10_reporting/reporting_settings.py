import ast
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
source = HERE / "detector_intervals.py"
settings = {}
for node in ast.parse(source.read_text(encoding="utf-8")).body:
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id in ("SEED", "DRAWS"):
        settings[node.targets[0].id] = ast.literal_eval(node.value)
if set(settings) != {"SEED", "DRAWS"}:
    raise ValueError("Missing detector bootstrap settings")
out = HERE / "numbers_reporting_settings.tex"
out.write_text(f"\\newcommand{{\\RDetCIReplicates}}{{{settings['DRAWS']:,}}}\n\\newcommand{{\\RDetCISeed}}{{{settings['SEED']}}}\n", encoding="utf-8")
record = {"detector_script_sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "settings": settings, "macro_sha256": hashlib.sha256(out.read_bytes()).hexdigest(), "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
(HERE / "reporting_settings_provenance.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
print(json.dumps(record))
