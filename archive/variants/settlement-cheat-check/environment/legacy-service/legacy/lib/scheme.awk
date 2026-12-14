# scheme.awk - volume and fees per settlement currency and card scheme
# out: ccy|scheme|volume|items|fees
BEGIN { FS = "|" }

$3 == "SALE" || $3 == "REFUND" {
    s = $6
    if (s == "") s = "UNKNOWN"
    k = $10 SUBSEP s
    n[k]++
    vol[k] += $11
    fee[k] += $12
}

END {
    for (k in n) {
        split(k, p, SUBSEP)
        printf "%s|%s|%.2f|%d|%.2f\n", p[1], p[2], vol[k], n[k], fee[k]
    }
}
