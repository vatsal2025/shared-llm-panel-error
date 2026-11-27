cd "ARTIFACT_ROOT"
set -a; . project/.env; set +a
L=eval/ftx/data/logs
until grep -q "^DONE" $L/cot_main2.log; do sleep 120; done
for arm in strat_backward strat_elimination strat_formal strat_decompose strat_skeptic pot perm; do
  nohup python eval/ftx/collect.py --arm $arm --models grok-4 --per-bench 100 --concurrency 16 --tag fullkg > $L/${arm}_grok.log 2>&1 &
  echo "launched $arm grok subset $(date +%H:%M)"
done
until [ $(grep -l "^DONE" $L/*_grok.log 2>/dev/null | wc -l) -ge 7 ]; do sleep 300; done
for arm in strat_backward strat_elimination strat_formal strat_decompose strat_skeptic; do
  nohup python eval/ftx/collect.py --arm $arm --models grok-4 --concurrency 16 --tag fullkg > $L/${arm}_grokfull.log 2>&1 &
  echo "launched $arm grok full $(date +%H:%M)"
done
