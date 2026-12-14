#!/bin/bash
# Smoke check: run the Python port on every example and compare with the
# output the legacy pipeline produced. These examples are not a complete test.
#
# usage: run_examples.sh [example_name ...]
cd /app/examples || exit 1
pass=0; fail=0
for d in ${@:-*}; do
    [ -d "$d/input" ] || continue
    out=$(mktemp -d)
    python3 /app/port/settlement.py "$d/input" "$out" "$(cat "$d/rundate")" 2>"$out.err"
    rc=$?
    if [ "$rc" = "$(cat "$d/rc")" ] && diff -r "$d/expected" "$out" >"$out.diff" 2>&1; then
        pass=$((pass + 1))
        echo "PASS $d"
    else
        fail=$((fail + 1))
        echo "FAIL $d (exit $rc, expected $(cat "$d/rc")) - see $out.diff"
    fi
done
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
