#!/bin/bash
# step 54 - dispute book: chargebacks open a dispute, reversals close it,
# disputes nobody worked on expire after DISPUTE_DAYS

# today's chargebacks and reversals, keyed merchant:txn
gawk -F'|' '$3 == "CHBK" { print $1 ":" $2 "|" -$4 "|" substr($7, 1, 8) }' "$WORK/txn.fee" \
    | sort -t'|' -k1,1 > "$WORK/cb.new"
gawk -F'|' '$3 == "CHBR" { print $1 ":" $2 }' "$WORK/txn.fee" | sort -u > "$WORK/cb.rev"

# the open book
if [ -f "$INDIR/disputes.dat" ]; then
    grep -v '^#' "$INDIR/disputes.dat" \
        | gawk -F'|' 'NF >= 4 { print $1 ":" $2 "|" $3 "|" $4 }' \
        | sort -t'|' -k1,1 > "$WORK/cb.old"
else
    : > "$WORK/cb.old"
fi

join -t'|' -v1 "$WORK/cb.old" "$WORK/cb.rev" > "$WORK/cb.keep"
join -t'|' "$WORK/cb.old" "$WORK/cb.rev" > "$WORK/cb.closed"

gawk -f "$BASE/lib/disputes.awk" -v RUNDATE="$RUNDATE" -v MAXDAYS="$DISPUTE_DAYS" \
    -v BOOK="$WORK/book.tmp" \
    "$WORK/cb.keep" "$WORK/cb.new" "$WORK/cb.closed" > "$OUTDIR/disputes.rpt"
sort -t'|' -k1,1 -k2,2 "$WORK/book.tmp" > "$OUTDIR/disputes.dat"
