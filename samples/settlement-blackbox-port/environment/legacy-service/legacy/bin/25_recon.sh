#!/bin/bash
# step 25 - compare the terminal batch totals with the items we received
if [ ! -f "$INDIR/terminals.tot" ]; then
    : > "$OUTDIR/recon.rpt"
    exit 0
fi
gawk -f "$BASE/lib/common.awk" -f "$BASE/lib/recon.awk" "$INDIR/terminals.tot" "$WORK/txn.par" \
    | sort -t'|' -k1,1 -k2,2 > "$WORK/recon.tmp"
gawk -F'|' '{ printf "%-8s %-6s %-7s %5d %5d %12s %12s\n", $1, $2, $3, $4, $5, $6, $7 }' \
    "$WORK/recon.tmp" > "$OUTDIR/recon.rpt"
echo "$(wc -l < "$WORK/recon.tmp") exceptions" >> "$OUTDIR/recon.rpt"
