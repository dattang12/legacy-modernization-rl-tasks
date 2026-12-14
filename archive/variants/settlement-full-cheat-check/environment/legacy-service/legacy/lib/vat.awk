# vat.awk - VAT on fees
# vat.tab: ccy|rate_pct
# each merchant line is rounded on its own; the currency total is also
# worked out on the summed fees, and any difference is shown
BEGIN { FS = "|" }

NR == FNR {
    if ($0 ~ /^#/ || NF < 2) next
    rate[$1] = $2
    next
}

function total(    calc) {
    calc = sprintf("%.2f", tfee * rate[lastccy] / 100)
    printf "%-8s %s %12.2f %12.2f %12s %s\n", "TOTAL", lastccy, tfee, tvat, calc, \
        (sprintf("%.2f", tvat) == calc) ? "" : "DIFF"
    tfee = 0; tvat = 0
}

$8 != 0 {
    if (!($2 in rate)) next
    if (seen && $2 != lastccy) total()
    seen = 1
    lastccy = $2
    v = sprintf("%.2f", $8 * rate[$2] / 100)
    printf "%-8s %s %12.2f %12.2f\n", $1, $2, $8, v
    tfee += $8
    tvat += v
}

END {
    if (seen) total()
}
