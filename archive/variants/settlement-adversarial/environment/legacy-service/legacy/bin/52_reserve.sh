#!/bin/bash
# step 52 - reserve ledger: hold today's reserve, release what has aged out
: > "$OUTDIR/reserve.dat"
: > "$WORK/released.tmp"
now=$(date -d "$RUNDATE" +%s)
if [ -f "$INDIR/reserve.dat" ]; then
    while IFS='|' read mid ccy amt held; do
        case "$mid" in
            "#"*|"") continue ;;
        esac
        since=$(date -d "$held" +%s 2>/dev/null) || continue
        age=$(( (now - since) / 86400 ))
        if [ $age -ge $RESERVE_DAYS ]; then
            echo "$mid|$ccy|$amt|$held|$age" >> "$WORK/released.tmp"
        else
            echo "$mid|$ccy|$amt|$held" >> "$OUTDIR/reserve.dat"
        fi
    done < "$INDIR/reserve.dat"
fi

# today's reserve is held from today
gawk -F'|' -v D="$RUNDATE" '$9 > 0 { printf "%s|%s|%s|%s\n", $1, $2, $9, D }' "$WORK/net.dat" >> "$OUTDIR/reserve.dat"
sort -t'|' -k1,1 -k4,4 -o "$OUTDIR/reserve.dat" "$OUTDIR/reserve.dat"

gawk -f "$BASE/lib/release.awk" "$WORK/released.tmp" > "$OUTDIR/reserve.rpt"
