#!/bin/bash
# Build STOCKRUN cases by running the reference implementation.
# Run inside the setl-dev image from the workspace root mounted at /w.
# usage: build_cases.sh <spec file> <dest dir>
# spec line: <name> <seed> [feature ...]      (# starts a comment)
cd /w
REF=samples/stockrun-blackbox-port/environment/legacy-service/stockrun/stockrun.py
spec=$1; dest=$2
rm -rf "$dest"; mkdir -p "$dest"
grep -v '^#' "$spec" | grep -v '^ *$' | while read name seed feats; do
    d="$dest/$name"
    mkdir -p "$d"
    python3 tooling/stockrun/gen.py "$d/input" $seed $feats
    mv "$d/input/.run_date" "$d/run_date"
    python3 "$REF" "$d/input" "$d/expected" "$(cat "$d/run_date")" 2>/dev/null
    echo $? > "$d/rc"
    mkdir -p "$d/expected"
    echo "$feats" > "$d/tags"
done
echo "built $(ls "$dest" | wc -l) cases in $dest"
