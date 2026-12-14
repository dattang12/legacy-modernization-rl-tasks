#!/bin/bash
# Score a candidate port with a task's real verifier, without Harbor.
# Run inside the dev container from the workspace root.
# usage: tooling/score.sh <task dir> <port dir> [-v]
task=$1; port=$2; verbose=$3
img="score-$(basename "$task")"
docker build -q -t "$img" "$task/environment" >/dev/null || exit 1
out=$(docker run --rm -v "$PWD/$task/tests":/tests:ro -v "$PWD/$port":/candidate:ro "$img" bash -c '
    rm -rf /app/port; mkdir -p /app/port; cp -r /candidate/. /app/port/ 2>/dev/null
    bash /tests/test.sh > /tmp/verifier.log 2>&1
    echo "reward=$(cat /logs/verifier/reward.txt)"
    grep -E "^(PASSED|FAILED|ERROR)" /tmp/verifier.log | cut -c1-110
    tail -1 /tmp/verifier.log')
echo "$out" | grep -E "^reward=|passed|failed|error" | tr '\n' ' '; echo
if [ -n "$verbose" ]; then echo "$out" | grep -E "^(FAILED|ERROR)"; fi
