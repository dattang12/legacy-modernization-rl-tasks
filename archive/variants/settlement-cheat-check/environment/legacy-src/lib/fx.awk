# fx.awk - currency conversion
# rates file: from|to|rate   (1 from = rate to)
BEGIN { FS = "|"; OFS = "|" }

NR == FNR {
    if ($0 ~ /^#/ || NF < 3) next
    rate[toupper($1), toupper($2)] = $3
    next
}

{
    from = $5; to = $10
    if (from == to)
        conv = $4
    else if ((from, to) in rate)
        conv = $4 * rate[from, to]
    else if ((to, from) in rate)
        conv = $4 / rate[to, from]
    else if (((from, BASECCY) in rate) && ((BASECCY, to) in rate))
        conv = $4 * rate[from, BASECCY] * rate[BASECCY, to]
    else {
        printf "%06d|%s|%s|%s\n", 0, "E14", "NO RATE", $0 >> REJF
        next
    }
    if (index(ZERODEC, to) > 0)
        conv = sprintf("%.0f", conv)
    else
        conv = fmt2(conv)
    print $0, conv
}
