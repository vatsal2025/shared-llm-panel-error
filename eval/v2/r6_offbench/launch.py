from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path

from dotenv import dotenv_values


def main():
    here = Path(__file__).resolve().parent
    root = here.parents[2]
    for path in (root / "project" / ".env", root / "eval" / "ftx" / "data" / ".endpoints"):
        for key, value in dotenv_values(path).items():
            if value is not None:
                os.environ[key] = value
    os.environ["FTX_ALIASES"] = "kimi-k2-6=kimi-k2-6|W3:kimi-k2-6"
    os.environ["FTX_DATA"] = str(root / "eval" / "p1" / "data")
    os.environ["PYTHONIOENCODING"] = "utf-8"
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["OMP_NUM_THREADS"] = "2"
    os.environ["MKL_NUM_THREADS"] = "2"
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    sys.stderr.reconfigure(encoding="utf-8", line_buffering=True)
    target = (here / sys.argv[1]).resolve()
    if target.parent != here or target.suffix != ".py":
        raise ValueError("Only experiment scripts in this folder may run")
    sys.argv = [str(target), *sys.argv[2:]]
    sys.path.insert(0, str(here))
    runpy.run_path(str(target), run_name="__main__")


if __name__ == "__main__":
    main()
