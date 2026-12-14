# schemerpt.awk - print the scheme mix, biggest first within each currency
# the input is read twice: first for the currency totals
NR == FNR {
    tot[$1] += $3
    next
}

{
    if ($1 != last) {
        if (last != "") print ""
        print "SCHEME MIX " $1
        last = $1
        rank = 0
    }
    rank++
    share = (tot[$1] != 0) ? $3 / tot[$1] * 100 : 0
    eff = ($3 != 0) ? $5 / $3 * 100 : 0
    printf "%2d %-8s %6d %14.2f %10.2f %6.1f%% %7.3f\n", rank, $2, $4, $3, $5, share, eff
}
