#!/bin/bash
# step 20 - order the day's items and net off reversed chargebacks
sort -t'|' -k1,1 -k7,7n "$WORK/txn.ok" > "$WORK/txn.srt"
gawk -f "$BASE/lib/pair.awk" "$WORK/txn.srt" "$WORK/txn.srt" > "$WORK/txn.par"
