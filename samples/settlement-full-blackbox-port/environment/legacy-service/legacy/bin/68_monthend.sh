#!/bin/bash
# step 68 - month to date fees; on the last run of the month, top up
# merchants that paid less than the monthly minimum
MONTHEND=0
if [ "${VDATE:0:6}" != "${RUNDATE:0:6}" ]; then
    MONTHEND=1
fi
[ -f "$INDIR/mtd.dat" ] && cp "$INDIR/mtd.dat" "$WORK/mtd.in" || : > "$WORK/mtd.in"
gawk -f "$BASE/lib/monthend.awk" -v MONTHEND="$MONTHEND" -v MIN="$MIN_MONTHLY" \
    -v MTD="$WORK/mtd.out" -v MONTH="${RUNDATE:0:6}" \
    "$WORK/mtd.in" "$WORK/net.dat" > "$OUTDIR/invoice.rpt"
sort -t'|' -k1,1 "$WORK/mtd.out" > "$OUTDIR/mtd.dat"
