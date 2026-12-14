# monthend.awk - month to date fees and the monthly minimum
# mtd.dat: mid|fees_to_date
BEGIN { FS = "|"; printf "" > MTD }

NR == FNR {
    if ($0 ~ /^#/ || NF < 2) next
    if (!($1 in mtd)) order[++n] = $1
    mtd[$1] += $2
    next
}

$8 != 0 {
    if (!($1 in mtd)) order[++n] = $1
    mtd[$1] += $8
}

END {
    if (!MONTHEND) {
        for (i = 1; i <= n; i++)
            printf "%s|%.2f\n", order[i], mtd[order[i]] > MTD
        exit
    }
    print "MINIMUM FEE TOP UP " MONTH
    for (i = 1; i <= n; i++) {
        m = order[i]
        if (mtd[m] < MIN) {
            up = MIN - mtd[m]
            printf "%-8s %10.2f %10.2f\n", m, mtd[m], up
            cnt++
            tot += up
        }
    }
    printf "TOP UPS %d %.2f\n", cnt, tot
}
