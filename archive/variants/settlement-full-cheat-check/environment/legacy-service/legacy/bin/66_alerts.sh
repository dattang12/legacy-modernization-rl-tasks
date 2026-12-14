#!/bin/bash
# step 66 - risk alerts for the fraud desk
{
    # refunds out of line with sales
    gawk -F'|' -v LIMIT="$ALERT_REFUND_PCT" '
        $3 == "SALE" { s[$1]++ }
        $3 == "REFUND" { r[$1]++ }
        END {
            for (m in r) {
                if (s[m] == 0) ratio = r[m] * 100
                else ratio = r[m] / s[m] * 100
                if (ratio > LIMIT) printf "%s|REFUNDS|%d of %d sales|%.1f\n", m, r[m], s[m], ratio
            }
        }' "$WORK/txn.fee"

    # the same amount over and over on one terminal
    gawk -F'|' '$3 == "SALE" { print $1 "|" $8 "|" $4 }' "$WORK/txn.fee" | sort | uniq -c \
        | gawk -v MIN="$ALERT_SPLIT_MIN" '$1 >= MIN { split($2, p, "|"); printf "%s|SPLIT|%s x%d|%s\n", p[1], p[2], $1, p[3] }'

    # several high value items in one day
    gawk -F'|' -v MIN="$ALERT_HV_MIN" '$15 >= MIN { printf "%s|HIGHVAL|%d items|%s\n", $1, $15, $11 }' "$WORK/net.dat"
} | sort -t'|' -k1,1 -k2,2 > "$WORK/alerts.tmp"

gawk -F'|' '{ printf "%-8s %-8s %-24s %s\n", $1, $2, $3, $4 } END { printf "%d ALERTS\n", NR }' \
    "$WORK/alerts.tmp" > "$OUTDIR/alerts.rpt"
