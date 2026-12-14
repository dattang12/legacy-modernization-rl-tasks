# fees.awk - per item fee
# plans file: plan|scheme|type|pct|fixed|min_fee|max_fee     scheme * = any
BEGIN { FS = "|"; OFS = "|" }

ARGIND == 1 {
    if ($0 ~ /^#/ || NF < 5) next
    k = $1 SUBSEP toupper($2) SUBSEP toupper($3)
    pct[k] = $4; fix[k] = $5; minf[k] = $6; maxf[k] = $7
    next
}

ARGIND == 2 {
    if ($0 ~ /^#/ || NF < 8) next
    mplan[$1] = $4
    next
}

function lookup(p, s, t) {
    if ((p, s, t) in pct) return p SUBSEP s SUBSEP t
    if ((p, "*", t) in pct) return p SUBSEP "*" SUBSEP t
    if ((DEFPLAN, s, t) in pct) return DEFPLAN SUBSEP s SUBSEP t
    if ((DEFPLAN, "*", t) in pct) return DEFPLAN SUBSEP "*" SUBSEP t
    return ""
}

{
    k = lookup(mplan[$1], $6, $3)
    fee = 0
    if (k != "") {
        if ($3 == "SALE")
            fee = $11 * pct[k] / 100 + fix[k]
        else if ($3 == "REFUND")
            fee = $11 * pct[k] / 100
        else if ($3 == "CHBK")
            fee = fix[k]
        if (fee < minf[k]) fee = minf[k]
        if (maxf[k] > 0 && fee > maxf[k]) fee = maxf[k]
    }
    print $0, fmt2(fee)
}
