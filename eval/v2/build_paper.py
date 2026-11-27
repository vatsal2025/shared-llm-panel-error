import hashlib
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from package_paper import ROOT, SOURCE, inputs, source_manifest


def main():
    files = inputs(SOURCE)
    manifest = source_manifest(files, SOURCE)
    destination = ROOT / ".tools/latex-build"
    destination.mkdir(parents=True, exist_ok=True)
    if not destination.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError("Build directory escapes workspace")
    environment = os.environ.copy()
    environment["TECTONIC_CACHE_DIR"] = str(ROOT / ".tools/tex-cache")
    with tempfile.TemporaryDirectory(prefix="frozen-", dir=destination) as folder:
        staging = Path(folder).resolve()
        if not staging.is_relative_to(destination.resolve()):
            raise ValueError("Temporary build directory escapes destination")
        frozen, output = staging / "source", staging / "output"
        output.mkdir()
        for path, content in files.items():
            target = frozen / path.relative_to(SOURCE.resolve())
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        command = [str(ROOT / ".tools/tectonic/tectonic.exe"), "main.tex", "--outdir", str(output), "--keep-logs", "--only-cached"]
        result = subprocess.run(command, cwd=frozen, env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        log = result.stdout.decode("utf-8", errors="replace")
        (destination / "compile.log").write_text(log, encoding="utf-8")
        for path in output.glob("*.log"):
            (destination / path.name).write_bytes(path.read_bytes())
        overfull = sorted(set(re.findall(r".*Overfull.*", log)))
        print(f"Tectonic exit code: {result.returncode}; overfull warnings: {len(overfull)}")
        for warning in overfull:
            print(warning)
        if result.returncode or overfull:
            raise SystemExit(result.returncode or 1)
        if source_manifest(inputs(SOURCE), SOURCE) != manifest:
            raise ValueError("Paper sources changed during compilation; rerun build_paper.py")
        pdf_content = (output / "main.pdf").read_bytes()
    pdf = destination / "main.pdf"
    pdf.write_bytes(pdf_content)
    record = {"built_at": datetime.now(timezone.utc).isoformat(), "source_sha256": manifest, "pdf_sha256": hashlib.sha256(pdf_content).hexdigest(), "engine": "tectonic 0.17.0", "cached_resources_only": True}
    (destination / "build_manifest.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(f"Built and source-bound: {pdf}")


if __name__ == "__main__":
    main()
