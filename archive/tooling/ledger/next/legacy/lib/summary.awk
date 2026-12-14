# summary.awk - settlement summary by currency
BEGIN { FS = "|"; page = 0; lines = 0 }

NR == FNR {
    if ($0 ~ /^#/ || NF < 8) next
    name[$1] = $2
    next
}

function header() {
    page++
    if (page > 1) printf "\f"
    printf "NIGHTSETL SETTLEMENT SUMMARY%20sRUN DATE %s   PAGE %3d\n", "", RUNDATE, page
    printf "%-8s %-20s %4s %12s %12s %12s %12s %12s %12s %-6s %3s\n", \
        "MERCHANT", "NAME", "CNT", "GROSS", "FEES", "RESERVE", "PRIOR", "PAYOUT", "CARRY", "STATUS", "HV"
    printf "%-8s %-20s %4s %12s %12s %12s %12s %12s %12s %-6s %3s\n", \
        "--------", "--------------------", "----", "------------", "------------", "------------", \
        "------------", "------------", "------------", "------", "---"
}

function ccytotal() {
    printf "%-8s %-20s %4d %12.2f %12.2f %12.2f %12.2f %12.2f %12.2f\n", \
        "", "TOTAL " lastccy, tcnt, tgross, tfees, tres, tprior, tpay, tcarry
    print "  AVG TICKET " lastccy ": " (tcnt > 0 ? tgross / tcnt : 0)
    print "  PAYOUT RATIO " lastccy ": " (tgross != 0 ? tpay / tgross * 100 : 0) "%"
    print ""
    tcnt = 0; tgross = 0; tfees = 0; tres = 0; tprior = 0; tpay = 0; tcarry = 0
}

{
    if (seen && $2 != lastccy) ccytotal()
    if (lines % PAGELEN == 0) header()
    seen = 1
    lastccy = $2
    gross = $4 + $5 + $6 + $7
    printf "%-8s %-20s %4d %12.2f %12.2f %12.2f %12.2f %12.2f %12.2f %-6s %3d\n", \
        $1, substr(name[$1], 1, 20), $3, gross, $8, $9, $10, $11, $12, $14, $15
    lines++
    tcnt += $3; tgross += gross; tfees += $8; tres += $9; tprior += $10; tpay += $11; tcarry += $12
    if ($14 == "PAID") npaid++
    nmer++
}

END {
    if (seen) ccytotal()
    printf "MERCHANTS %d  PAID %d  PAGES %d\n", nmer, npaid, page
}
