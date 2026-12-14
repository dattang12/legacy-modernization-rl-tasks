#!/bin/bash
# Build test cases by running the legacy pipeline. Run inside the setl-dev image.
# usage: build_cases.sh <spec file> <dest dir>
# spec line: <name> <seed> [feature ...]      (# starts a comment)
cd /w
L=${LEGACY:-samples/ledger-batch-port/environment/legacy}
chmod +x $L/bin/*.sh
spec=$1; dest=$2
rm -rf "$dest"; mkdir -p "$dest"
grep -v '^#' "$spec" | grep -v '^ *$' | while read name seed feats; do
    d="$dest/$name"
    mkdir -p "$d"
    python3 tooling/ledger/gen.py "$d/input" $seed $feats
    mv "$d/input/.rundate" "$d/rundate"
    bash $L/bin/run_settlement.sh "$d/input" "$d/expected" "$(cat "$d/rundate")" 2>/dev/null
    echo $? > "$d/rc"
    mkdir -p "$d/expected"
    echo "$feats" > "$d/tags"
done
echo "built $(ls "$dest" | wc -l) cases in $dest"
