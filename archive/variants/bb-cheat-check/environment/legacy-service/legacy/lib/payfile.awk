# payfile.awk - fixed width bank file
#   H  NIGHTSETL rundate(8) seq(4) valuedate(8) filler(30)
#   D  mid(8) name(20) ccy(3) amount minor units(12) valuedate(8)
#   R  mid(8) name(20) ccy(3) released reserve minor units(12) valuedate(8)
#   T  count(6) total minor(15) hash(10)
BEGIN {
    FS = "|"
    printf "HNIGHTSETL%s%04d%s%-30s\n", RUNDATE, SEQ, VDATE, ""
}

NR == FNR {
    if ($0 ~ /^#/ || NF < 8) next
    name[$1] = $2
    next
}

FILENAME == REL {
    if ($3 > 0) {
        printf "R%-8s%-20s%s%012d%s\n", $1, substr(name[$1], 1, 20), $2, $3 * 100, VDATE
        n++
        tot += $3 * 100
        hash += $1
    }
    next
}

$11 > 0 {
    printf "D%-8s%-20s%s%012d%s\n", $1, substr(name[$1], 1, 20), $2, $11 * 100, VDATE
    n++
    tot += $11 * 100
    hash += $1
}

END {
    printf "T%06d%015d%010d\n", n, tot, hash
}
