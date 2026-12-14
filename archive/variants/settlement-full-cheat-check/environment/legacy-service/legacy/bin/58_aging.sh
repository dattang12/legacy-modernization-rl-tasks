#!/bin/bash
# step 58 - age of the balances we are carrying
gawk -f "$BASE/lib/aging.awk" -v RUNDATE="$RUNDATE" "$OUTDIR/carry_forward.dat" > "$OUTDIR/aging.rpt"
