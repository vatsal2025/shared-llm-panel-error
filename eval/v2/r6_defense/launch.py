import os
import runpy
import sys
from pathlib import Path

from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]

for path in (ROOT / "project/.env", ROOT / "eval/ftx/data/.endpoints"):
    for key, value in dotenv_values(path).items():
        if value is not None:
            os.environ[key] = value

os.environ["FTX_ALIASES"] = "kimi-k2-6=kimi-k2-6|W3:kimi-k2-6"
os.environ["FTX_DATA"] = str(ROOT / "eval/p1/data")
os.environ["PYTHONIOENCODING"] = "utf-8"
sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
sys.stderr.reconfigure(encoding="utf-8", line_buffering=True)
sys.argv = [str(HERE / "run.py"), *sys.argv[1:]]
sys.path.insert(0, str(HERE))
runpy.run_path(str(HERE / "run.py"), run_name="__main__")
