cd "ARTIFACT_ROOT/eval/v2"
run(){ tag=$1; shift; [ -f "data/e2_results/$tag.json" ] && return; .venv/Scripts/python e2_train.py "$@" > "data/e2_logs_$tag.log" 2>&1; echo "done $tag $(date +%T)"; }
mkdir -p data
run gold_s0 --arm gold --seed 0
run targeted0.20_s0 --arm targeted --audit 0.2 --seed 0
run audit0.20_s0 --arm audit --audit 0.2 --seed 0
run panel_s1 --arm panel --seed 1
run gold_s1 --arm gold --seed 1
run targeted0.20_s1 --arm targeted --audit 0.2 --seed 1
run audit0.20_s1 --arm audit --audit 0.2 --seed 1
run panel_s2 --arm panel --seed 2
run gold_s2 --arm gold --seed 2
run targeted0.20_s2 --arm targeted --audit 0.2 --seed 2
run audit0.20_s2 --arm audit --audit 0.2 --seed 2
run base_s1 --arm base --seed 1
run base_s2 --arm base --seed 2
echo ALLDONE
