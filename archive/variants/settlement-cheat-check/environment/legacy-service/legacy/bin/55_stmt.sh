#!/bin/bash
# step 55 - one statement per merchant with activity
mkdir -p "$OUTDIR/stmt"
gawk -f "$BASE/lib/common.awk" -f "$BASE/lib/stmt.awk" \
    -v DIR="$OUTDIR/stmt" -v RUNDATE="$RUNDATE" \
    "$INDIR/merchants.tab" "$WORK/txn.fee"
