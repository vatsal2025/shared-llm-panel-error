cd "ARTIFACT_ROOT/eval/v2"
set -a; . "ARTIFACT_ROOT/project/.env"; . "ARTIFACT_ROOT/eval/ftx/data/.endpoints"; set +a
export FTX_ALIASES="kimi-k2-6=kimi-k2-6|W3:kimi-k2-6" PYTHONIOENCODING=utf-8 FTX_DATA="ARTIFACT_ROOT/eval/p1/data"
mkdir -p data
python e2v2_paraphrase.py > data/e2v2_para.log 2>&1
