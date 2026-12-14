#!/bin/bash
# step 57 - general ledger journal in minor units, one block per currency
gawk -f "$BASE/lib/gl.awk" -v RUNDATE="$RUNDATE" "$WORK/net.ccy" > "$OUTDIR/gl.dat"
