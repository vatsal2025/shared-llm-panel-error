cd "ARTIFACT_ROOT/eval/v2"
mkdir data/queue.lock 2>/dev/null || { echo "queue already running"; exit 1; }
trap "rmdir data/queue.lock" EXIT
run(){ tag=$1; shift; [ -f "data/e2v2_results/$tag.json" ] && return; .venv/Scripts/python e2v2_train.py "$@" > "data/e2v2_logs_$tag.log" 2>&1; echo "done $tag $(date +%T)"; }
run randflip_s0 --arm randflip --seed 0
run randflip_s1 --arm randflip --seed 1
run randflip_s2 --arm randflip --seed 2
echo ALLDONE
