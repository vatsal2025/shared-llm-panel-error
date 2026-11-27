cd "ARTIFACT_ROOT/eval/v2/r6_defense"
set -a; . "ARTIFACT_ROOT/project/.env"; . "ARTIFACT_ROOT/eval/ftx/data/.endpoints"; set +a
export FTX_ALIASES="kimi-k2-6=kimi-k2-6|W3:kimi-k2-6" PYTHONIOENCODING=utf-8 FTX_DATA="ARTIFACT_ROOT/eval/p1/data"
python run.py --scope full --exp D1r,D2 --retrieve_only >> data/retrieve.log 2>&1
