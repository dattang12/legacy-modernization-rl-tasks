#!/bin/bash
# step 60 - pay file, summary report, carry forward, rejects, deferred

# bank pay file
gawk -f "$BASE/lib/payfile.awk" \
    -v RUNDATE="$RUNDATE" -v SEQ="$SEQ" -v VDATE="$VDATE" \
    -v REL="$WORK/released.tmp" \
    "$INDIR/merchants.tab" "$WORK/net.dat" "$WORK/released.tmp" > "$OUTDIR/settlement.out"

# management summary, by currency
sort -t'|' -k2,2 -k1,1 "$WORK/net.dat" > "$WORK/net.ccy"
gawk -f "$BASE/lib/summary.awk" \
    -v RUNDATE="$RUNDATE" -v PAGELEN="$PAGE_LEN" \
    "$INDIR/merchants.tab" "$WORK/net.ccy" > "$OUTDIR/summary.rpt"

# balances carried to the next run
gawk -F'|' '$12 != 0 { printf "%s|%s|%s|%d\n", $1, $2, $12, $13 }' "$WORK/net.dat" > "$OUTDIR/carry_forward.dat"

# rejects, with a count per code at the foot
sort -t'|' -k2,2 -k1,1n "$WORK/rej.tmp" > "$OUTDIR/rejects.rpt"
if [ -s "$WORK/rej.tmp" ]; then
    echo "--" >> "$OUTDIR/rejects.rpt"
    cut -d'|' -f2 "$WORK/rej.tmp" | sort | uniq -c >> "$OUTDIR/rejects.rpt"
fi

cp "$WORK/deferred.tmp" "$OUTDIR/deferred.dat"
