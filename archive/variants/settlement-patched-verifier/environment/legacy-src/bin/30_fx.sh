#!/bin/bash
# step 30 - convert to the merchant settlement currency
gawk -f "$BASE/lib/common.awk" -f "$BASE/lib/fx.awk" \
    -v BASECCY="$BASE_CCY" -v ZERODEC="$ZERO_DEC" -v REJF="$WORK/rej.tmp" \
    "$INDIR/fx.tab" "$WORK/txn.par" > "$WORK/txn.fx"
