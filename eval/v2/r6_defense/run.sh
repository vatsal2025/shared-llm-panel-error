cd "ARTIFACT_ROOT/eval/v2/r6_defense"
set -a; . "ARTIFACT_ROOT/project/.env"; . "ARTIFACT_ROOT/eval/ftx/data/.endpoints"; set +a
export FTX_ALIASES="kimi-k2-6=kimi-k2-6|W3:kimi-k2-6" PYTHONIOENCODING=utf-8 FTX_DATA="ARTIFACT_ROOT/eval/p1/data"
mkdir -p data
python run.py --scope "${1:-pilot}" --exp "${2:-D1o,D1x,D1r,D2,D3,D4,D5}" >> "data/run_${1:-pilot}.log" 2>&1
