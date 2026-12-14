#!/bin/bash
# step 56 - VAT on our fees, by settlement currency
if [ ! -f "$INDIR/vat.tab" ]; then
    echo "NO VAT TABLE" > "$OUTDIR/vat.rpt"
    exit 0
fi
gawk -f "$BASE/lib/vat.awk" "$INDIR/vat.tab" "$WORK/net.ccy" > "$OUTDIR/vat.rpt"
