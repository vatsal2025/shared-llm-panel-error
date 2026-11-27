import ast
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
inputs = {}
settings = []
frozen = json.loads((ROOT / ".tools/review_round9/code_snapshot/manifest.json").read_text(encoding="utf-8"))["copied_code_and_documents"]
for name in ("e13_care.py", "r6a_care.py"):
    path = HERE.parent / name
    blob = path.read_bytes()
    inputs[path.relative_to(ROOT).as_posix()] = hashlib.sha256(blob).hexdigest()
    assert inputs[path.relative_to(ROOT).as_posix()] == frozen[path.relative_to(ROOT).as_posix()]
    tree = ast.parse(blob)
    panel = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "PANEL" for target in node.targets))
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "learn_structure")
    gamma = ast.literal_eval(function.args.defaults[-1])
    penalty = next(node.value for node in function.body if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "lam" for target in node.targets))
    assert isinstance(penalty, ast.BinOp) and isinstance(penalty.op, ast.Div)
    assert ast.unparse(penalty.right) == "np.sqrt(M)"
    scale = ast.literal_eval(penalty.left)
    settings.append({"judges": len(panel), "gamma": gamma, "penalty_scale": scale})
assert settings[0] == settings[1]
value = settings[0]
macros = {"RNineCareGamma": f"{value['gamma']:g}", "RNineCareJudges": str(value["judges"]), "RNineCarePenaltyScale": f"{value['penalty_scale']:g}"}
target = HERE / "numbers_baseline_settings.tex"
target.write_text("".join("\\newcommand{\\" + name + "}{" + body + "}\n" for name, body in macros.items()), encoding="utf-8")
record = {"inputs": inputs, "settings": value, "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "numbers_sha256": hashlib.sha256(target.read_bytes()).hexdigest()}
(HERE / "baseline_settings_provenance.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
print(json.dumps(value))
