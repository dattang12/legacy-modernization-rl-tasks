# aging.awk - carried balances by age
BEGIN {
    FS = "|"
    label[1] = "0-7"; label[2] = "8-14"; label[3] = "15-30"; label[4] = "31+"
}

# date the balance started to build up
function since(days,    y, m, d, n) {
    y = substr(RUNDATE, 1, 4)
    m = substr(RUNDATE, 5, 2)
    d = substr(RUNDATE, 7, 2)
    n = y * 360 + (m - 1) * 30 + (d - 1) - days
    y = int(n / 360)
    n = n % 360
    m = int(n / 30) + 1
    d = n % 30 + 1
    return sprintf("%04d%02d%02d", y, m, d)
}

{
    b = ($4 <= 7) ? 1 : ($4 <= 14) ? 2 : ($4 <= 30) ? 3 : 4
    cnt[b]++
    printf "%-8s %s %12.2f %4d %s %s\n", $1, $2, $3, $4, since($4), label[b]
}

END {
    printf "BUCKETS 0-7:%d 8-14:%d 15-30:%d 31+:%d\n", cnt[1], cnt[2], cnt[3], cnt[4]
}
