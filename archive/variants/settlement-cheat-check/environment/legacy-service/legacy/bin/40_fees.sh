#!/bin/bash
# step 40 - price each item against the merchant's fee plan
gawk -f "$BASE/lib/common.awk" -f "$BASE/lib/fees.awk" \
    -v DEFPLAN="$DEFAULT_PLAN" \
    "$INDIR/plans.tab" "$INDIR/merchants.tab" "$WORK/txn.fx" > "$WORK/txn.fee"
