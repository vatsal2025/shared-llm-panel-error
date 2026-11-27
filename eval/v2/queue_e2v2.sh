cd "ARTIFACT_ROOT/eval/v2"
mkdir data/queue.lock 2>/dev/null || { echo "queue already running"; exit 1; }
trap "rmdir data/queue.lock" EXIT
run(){ tag=$1; shift; [ -f "data/e2v2_results/$tag.json" ] && return; .venv/Scripts/python e2v2_train.py "$@" > "data/e2v2_logs_$tag.log" 2>&1; echo "done $tag $(date +%T)"; }
run panel_s0 --arm panel --seed 0
run gold_s0 --arm gold --seed 0
run base_s0 --arm base --seed 0
run panel_s1 --arm panel --seed 1
run gold_s1 --arm gold --seed 1
run base_s1 --arm base --seed 1
run panel_s2 --arm panel --seed 2
run gold_s2 --arm gold --seed 2
run base_s2 --arm base --seed 2
run panel_dose0.25_s0 --arm panel --dose 0.25 --seed 0
run panel_dose0.50_s0 --arm panel --dose 0.5 --seed 0
run audit0.20_s0 --arm audit --audit 0.2 --seed 0
run panel_s3 --arm panel --seed 3
run gold_s3 --arm gold --seed 3
run base_s3 --arm base --seed 3
run panel_s4 --arm panel --seed 4
run gold_s4 --arm gold --seed 4
run base_s4 --arm base --seed 4
echo ALLDONE
