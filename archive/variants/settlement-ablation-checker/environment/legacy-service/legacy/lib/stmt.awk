# stmt.awk - merchant statements, one file each
BEGIN { FS = "|" }

NR == FNR {
    if ($0 ~ /^#/ || NF < 8) next
    name[$1] = $2
    next
}

function foot() {
    printf "%-44s %12.2f %10.2f %12.2f\n", "TOTAL " n " ITEMS", tamt, tfee, bal > f
    close(f)
}

{
    if ($1 != last) {
        if (f != "") foot()
        f = DIR "/" $1 ".txt"
        printf "STATEMENT %s %s\n", $1, name[$1] > f
        printf "DATE %s/%s/%s\n\n", substr(RUNDATE, 5, 2), substr(RUNDATE, 7, 2), substr(RUNDATE, 1, 4) > f
        bal = 0; n = 0; tamt = 0; tfee = 0
        last = $1
    }
    bal += $11 - $12
    n++
    tamt += $11
    tfee += $12
    printf "%s:%s:%s %-6s %-12s %10s %s %12.2f %10.2f %12.2f\n", \
        substr($7, 9, 2), substr($7, 11, 2), substr($7, 13, 2), \
        $3, substr($2, 1, 12), $4, $5, $11, $12, bal > f
}

END {
    if (f != "") foot()
}
