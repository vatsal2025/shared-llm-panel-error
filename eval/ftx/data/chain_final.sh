cd "ARTIFACT_ROOT"
L=eval/ftx/data/logs
alldone() { for f in "$@"; do grep -q "^DONE\|^\[.*retry-length\] 0 calls" $f 2>/dev/null || return 1; done; return 0; }
until [ $(grep -l "^DONE" $L/*_len16.log 2>/dev/null | wc -l) -ge 8 ] && grep -q "^DONE" $L/cot_len32phi.log && grep -q "^DONE" $L/cot_len32.log; do sleep 60; done
echo "16k pass done $(date +%H:%M)"
bash eval/ftx/finish.sh > $L/finish.log 2>&1
echo "FINISHED $(date +%H:%M)"
