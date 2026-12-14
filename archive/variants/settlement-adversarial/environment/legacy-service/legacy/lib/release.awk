# release.awk - reserves released today, per merchant and currency
# in : mid|ccy|amount|held|age
BEGIN { FS = "|" }

{
    k = $1 "|" $2
    if (!(k in amt)) order[++n] = k
    amt[k] += $3
    cnt[k]++
    if (!(k in oldest) || $4 < oldest[k]) oldest[k] = $4
    if ($5 > maxage[k]) maxage[k] = $5
    total += $3
}

END {
    print "RESERVE RELEASE"
    for (i = 1; i <= n; i++) {
        k = order[i]
        split(k, p, "|")
        printf "%-8s %s %3d %12.2f %s %4d\n", p[1], p[2], cnt[k], amt[k], oldest[k], maxage[k]
    }
    printf "RELEASED %d LINES %.2f\n", NR, total
}
