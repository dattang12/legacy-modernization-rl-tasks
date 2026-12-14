#!/bin/bash
# step 45 - card scheme mix by settlement currency
gawk -f "$BASE/lib/scheme.awk" "$WORK/txn.fee" | sort -t'|' -k1,1 -k3,3nr > "$WORK/scheme.tmp"
gawk -F'|' -f "$BASE/lib/schemerpt.awk" "$WORK/scheme.tmp" "$WORK/scheme.tmp" > "$OUTDIR/scheme.rpt"
