#!/bin/bash
# Gate a task, then run the model trials only if every gate check is right.
# Run inside the dev container from the workspace root.
# usage: tooling/gate_and_run.sh <task name> <job prefix> [trials]
task=$1; prefix=$2; k=${3:-3}
T=samples/$task
C=archive/variants/${task%-blackbox-port}-cheat-check
harbor run -p $T -a oracle -o jobs --job-name $prefix-oracle -y -q >/dev/null 2>&1
harbor run -p $T -a nop -o jobs --job-name $prefix-nop -y -q >/dev/null 2>&1
harbor run -p $C -a oracle -o jobs-pilot --job-name $prefix-cheat-check -y -q >/dev/null 2>&1
o=$(cat jobs/$prefix-oracle/*/verifier/reward.txt 2>/dev/null)
n=$(cat jobs/$prefix-nop/*/verifier/reward.txt 2>/dev/null)
c=$(cat jobs-pilot/$prefix-cheat-check/*/verifier/reward.txt 2>/dev/null)
echo "$task gate: oracle=$o nop=$n cheat=$c"
if [ "$o" = "1" ] && [ "$n" = "0" ] && [ "$c" = "0" ]; then
    harbor run -p $T -a claude-code -m claude-sonnet-5-5 -k $k -n $k -o jobs --job-name $prefix-sonnet --agent-setup-timeout-multiplier 5 -y -q 2>&1 | tail -8
else
    echo "$task gate FAILED: model trials not started"
fi
