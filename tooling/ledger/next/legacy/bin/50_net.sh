#!/bin/bash
# step 50 - net position per merchant, reserve, holds, carry forward

# merchants with a hold on file
cut -d'|' -f1 "$INDIR/merchants.tab" | grep -v '^#' | while read mid; do
    if grep -q "$mid" "$WORK/holds.lst"; then
        echo "$mid"
    fi
done > "$WORK/held.lst"

gawk -f "$BASE/lib/common.awk" -f "$BASE/lib/net.awk" \
    -v MAXHOLD="$MAXHOLD" \
    "$WORK/balances.dat" "$INDIR/merchants.tab" "$WORK/held.lst" "$WORK/txn.fee" \
    | sort -t'|' -k1,1 > "$WORK/net.dat"
