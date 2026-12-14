#!/bin/bash
# Differential fuzz: legacy pipeline vs Python port. Run inside the setl-dev image.
# usage: fuzz.sh <first_seed> <count> [feature ...]
cd /w
L=${LEGACY:-samples/ledger-batch-port/environment/legacy}
P=${PORT:-samples/ledger-batch-port/solution/port/settlement.py}
chmod +x $L/bin/*.sh
first=$1; count=$2; shift 2
feats="$*"
bad=0
for ((s = first; s < first + count; s++)); do
    rm -rf /tmp/f; mkdir -p /tmp/f
    python3 tooling/ledger/gen.py /tmp/f/in $s $feats
    rd=$(cat /tmp/f/in/.rundate); rm /tmp/f/in/.rundate
    bash $L/bin/run_settlement.sh /tmp/f/in /tmp/f/leg $rd 2>/tmp/f/leg.err; lrc=$?
    python3 $P /tmp/f/in /tmp/f/py $rd 2>/tmp/f/py.err; prc=$?
    mkdir -p /tmp/f/leg /tmp/f/py
    if [ $lrc -ne $prc ] || ! diff -r /tmp/f/leg /tmp/f/py >/tmp/f/diff 2>&1; then
        bad=$((bad + 1))
        echo "=== seed $s feats [$feats] rc legacy=$lrc port=$prc"
        if [ $bad -le ${SHOW:-3} ]; then
            head -${LINES_SHOWN:-14} /tmp/f/diff | cut -c1-230
            head -3 /tmp/f/py.err
            if [ -n "$KEEP" ]; then rm -rf /w/scratch/fail_$s; cp -r /tmp/f /w/scratch/fail_$s; fi
        fi
    fi
done
echo "seeds $first..$((first + count - 1)) feats [$feats]: $bad mismatches"
