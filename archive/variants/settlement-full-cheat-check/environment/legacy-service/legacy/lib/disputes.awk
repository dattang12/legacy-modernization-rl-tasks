# disputes.awk - roll the dispute book forward
# in : cb.keep   key|amount|opened     still open from before
#      cb.new    key|amount|opened     opened today
#      cb.closed key|amount|opened     reversed today
# out: report on stdout, new book to BOOK as mid|txn|amount|opened
BEGIN {
    FS = "|"
    now = mktime(substr(RUNDATE, 1, 4) " " substr(RUNDATE, 5, 2) " " substr(RUNDATE, 7, 2) " 0 0 0")
}

function age(d,    t) {
    t = mktime(substr(d, 1, 4) " " substr(d, 5, 2) " " substr(d, 7, 2) " 0 0 0")
    return int((now - t) / 86400)
}

function line(tag, k, amt, d,    p) {
    split(k, p, ":")
    printf "%-7s %-8s %-16s %12.2f %s %4d\n", tag, p[1], p[2], amt, d, age(d)
}

function book(k, amt, d,    p) {
    split(k, p, ":")
    print p[1] "|" p[2] "|" amt "|" d > BOOK
}

ARGIND == 1 {
    if (age($3) > MAXDAYS) {
        line("EXPIRED", $1, $2, $3)
        nexp++; texp += $2
    } else {
        book($1, $2, $3)
        nopen++; topen += $2
    }
    next
}

ARGIND == 2 {
    line("NEW", $1, $2, $3)
    book($1, $2, $3)
    nnew++; tnew += $2
    nopen++; topen += $2
    next
}

ARGIND == 3 {
    line("CLOSED", $1, $2, $3)
    ncl++; tcl += $2
}

END {
    printf "NEW %d %.2f  CLOSED %d %.2f  EXPIRED %d %.2f  OPEN %d %.2f\n", \
        nnew, tnew, ncl, tcl, nexp, texp, nopen, topen
    printf "" > BOOK
}
