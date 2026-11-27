cd "ARTIFACT_ROOT"
set -a; . project/.env; set +a
L=eval/ftx/data/logs; AP=gpt-5-4,deepseek-v3-2,kimi-k2-6,mai-thinking-1,llama-3-3-70b
until python - <<'PY'
import sys; sys.path.insert(0,"eval/ftx")
from collect import load_raw, load_items, select, DATA, ARM_POOL
items=load_items(DATA/"items.jsonl"); sub=select(items,None,100); h=load_raw("cot")
miss=sum(1 for it in sub for m in ARM_POOL if (it["qid"],m,0) not in h)
print("missing",miss); sys.exit(0 if miss<=10 else 1)
PY
do sleep 300; done
nohup python eval/ftx/collect.py --arm debate --per-bench 100 --models $AP --concurrency 16 > $L/debate.log 2>&1 &
nohup python eval/ftx/collect.py --arm moa --per-bench 100 --models $AP --concurrency 32 > $L/moa.log 2>&1 &
echo "phase2 launched $(date +%H:%M)"
