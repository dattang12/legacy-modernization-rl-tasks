#!/bin/bash
# step 10 - read the raw transaction log, validate, split ok / reject / deferred
: > "$WORK/txn.ok"
: > "$WORK/rej.tmp"
: > "$WORK/deferred.tmp"
gawk -f "$BASE/lib/common.awk" -f "$BASE/lib/ingest.awk" \
    -v RUNDATE="$RUNDATE" -v CUTOFF="$CUTOFF" -v MAXAGE="$MAXAGE" -v HVLIMIT="$HV_LIMIT" \
    -v OKF="$WORK/txn.ok" -v REJF="$WORK/rej.tmp" -v DEFF="$WORK/deferred.tmp" \
    "$INDIR/merchants.tab" "$INDIR/txn.dat" > "$WORK/ingest.cnt"
