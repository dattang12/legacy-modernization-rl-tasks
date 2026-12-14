#!/bin/bash
# Build PAYRUN cases by running the reference implementation.
# Run inside the payrun-dev image from the workspace root mounted at /w.
# usage: build_cases.sh <spec file> <dest dir>
# spec line: <name> <seed> [feature ...]      (# starts a comment)
cd /w
REF=samples/payrun-blackbox-port/environment/legacy-service/payrun/payrun.py
spec=$1; dest=$2
rm -rf "$dest"; mkdir -p "$dest"
grep -v '^#' "$spec" | grep -v '^ *$' | while read name seed feats; do
    d="$dest/$name"
    mkdir -p "$d"
    python3 tooling/payrun/gen.py "$d/input" $seed $feats
    mv "$d/input/.period_end" "$d/period_end"
    python3 "$REF" "$d/input" "$d/expected" "$(cat "$d/period_end")" 2>/dev/null
    echo $? > "$d/rc"
    mkdir -p "$d/expected"
    echo "$feats" > "$d/tags"
done
echo "built $(ls "$dest" | wc -l) cases in $dest"
