#!/usr/bin/env bash
set -u
cd "ARTIFACT_ROOT"
set -a; . project/.env; . eval/ftx/data/.endpoints; FTX_ALIASES="kimi-k2-6=kimi-k2-6|W3:kimi-k2-6"; set +a
export PYTHONIOENCODING=utf-8
L=eval/ftx/data/logs
D=eval/ftx/data

python eval/ftx/reexec_pot.py > $L/reexec_pot.log 2>&1
echo "pot re-executed $(date +%H:%M)"

python eval/ftx/analyze.py --out $D/report > $L/analyze_main.log 2>&1 &
python eval/ftx/analyze.py --core-only --models gpt-5-4,deepseek-v3-2,kimi-k2-6,grok-4,llama-3-3-70b --out $D/report_poolB > $L/analyze_poolB.log 2>&1 &
python eval/ftx/analyze.py --core-only --models gpt-5-4,deepseek-v3-2,kimi-k2-6,llama-3-3-70b,mai-thinking-1,gpt-oss-120b,llama-4-maverick,phi-4-reasoning --out $D/report_all > $L/analyze_all.log 2>&1 &
FTX_EXCLUDE_TAGS=len32,len64k,mailen python eval/ftx/analyze.py --out $D/report_nolen > $L/analyze_nolen.log 2>&1 &
wait
python eval/ftx/law.py --estimator mm --out $D/law_report > $L/law_mm.log 2>&1
python eval/ftx/law.py --estimator phi --out $D/law_report_phi > $L/law_phi.log 2>&1
python eval/ftx/figures.py report.json > $L/figures.log 2>&1
echo "finish done $(date +%H:%M)"
