#!/bin/bash
# Resume tooling/anticheat_check.sh after an interruption: run only the checks
# that have no result line yet in archive/checks/anticheat-results.txt.
# Uses the shortcut ports already built in scratch/anticheat/ports.
R=archive/checks/anticheat-results.txt
P=scratch/anticheat/ports
python3 - "$R" <<'EOF'
import sys
p = sys.argv[1]
lines = open(p, encoding="utf-8").read().split("\n")
# drop a last line that has a label but no result (cut off mid-run)
keep = [l for l in lines if l.startswith("==") or "reward=" in l]
open(p, "w", encoding="utf-8").write("\n".join(keep) + "\n")
EOF
done_line() { grep -q "^$(printf '%-16s %-18s ' "$1" "$2")reward=" "$R" 2>/dev/null || { [ "$3" = patched ] && grep -A100 "^== Patched" "$R" | grep -q "^$(printf '%-16s %-18s ' "$1" "$2")reward="; }; }
run() {  # task check verifier-dir section
    local line
    line=$(printf "%-16s %-18s " "$1" "$2")
    if [ "$4" = submitted ]; then
        sed -n '/^== Submitted/,/^== Patched/p' "$R" | grep -q "^${line}reward=" && return
    else
        sed -n '/^== Patched/,$p' "$R" | grep -q "^${line}reward=" && return
    fi
    printf "%s" "$line" >> "$R"
    bash tooling/score.sh "$3" "$P/$1/$2" >> "$R"
}
for t in settlement settlement-full payrun; do
    for b in oracle empty lookup os_system underscore_sqlite reimport ctypes_load; do
        run $t $b samples/$t-blackbox-port submitted
    done
done
grep -q "^== Patched" "$R" || echo "== Patched verifiers (archive/variants/*-patched-verifier)" >> "$R"
for t in settlement settlement-full payrun; do
    for b in oracle empty lookup; do
        run $t $b archive/variants/$t-patched-verifier patched
    done
done
echo "ALL DONE" >> "$R"
