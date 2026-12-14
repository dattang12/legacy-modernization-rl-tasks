# recon.awk - terminal totals against items received
#
# terminals.tot: mid|terminal|count|total     sales only, transaction currency
# out: mid|terminal|reason|our count|their count|our total|their total
BEGIN { FS = "|" }

NR == FNR {
    if ($0 ~ /^#/ || NF < 4) next
    k = $1 SUBSEP $2
    tcnt[k] = $3
    ttot[k] = $4
    next
}

$3 == "SALE" {
    k = $1 SUBSEP $8
    cnt[k]++
    sum[k] += $4
}

END {
    for (k in cnt) {
        split(k, p, SUBSEP)
        if (!(k in tcnt)) {
            printf "%s|%s|%s|%d|%d|%s|%s\n", p[1], p[2], "NOTERM", cnt[k], 0, fmt2(sum[k]), "-"
            continue
        }
        if (cnt[k] != tcnt[k])
            printf "%s|%s|%s|%d|%d|%s|%s\n", p[1], p[2], "COUNT", cnt[k], tcnt[k], fmt2(sum[k]), ttot[k]
        else if (fmt2(sum[k]) != ttot[k])
            printf "%s|%s|%s|%d|%d|%s|%s\n", p[1], p[2], "AMOUNT", cnt[k], tcnt[k], fmt2(sum[k]), ttot[k]
    }
    for (k in tcnt) {
        if (k in cnt) continue
        if (tcnt[k] == 0) continue
        split(k, p, SUBSEP)
        printf "%s|%s|%s|%d|%d|%s|%s\n", p[1], p[2], "NOTXN", 0, tcnt[k], "-", ttot[k]
    }
}
