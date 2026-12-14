# gl.awk - journal postings
#   1100 scheme receivable   4000 fee income      2100 merchant payable
#   2150 reserve held        2190 carried forward 9999 rounding
# out: seq|date|ccy|account|D or C|amount in minor units
BEGIN { FS = "|" }

function minor(x) {
    return int(x * 100 + 0.5)
}

function post(acct, dc, amt) {
    if (amt == 0) return
    if (amt < 0) {
        amt = -amt
        dc = (dc == "D") ? "C" : "D"
    }
    seq++
    printf "%05d|%s|%s|%s|%s|%d\n", seq, RUNDATE, ccy, acct, dc, amt
    if (dc == "D") dr += amt
    else cr += amt
}

function flush() {
    dr = 0; cr = 0
    post("1100", "D", minor(gross))
    post("4000", "C", minor(fees))
    post("2150", "C", minor(res))
    post("2100", "C", minor(pay))
    post("2190", "C", minor(carry - prior))
    if (dr != cr)
        post("9999", (dr > cr) ? "C" : "D", (dr > cr) ? dr - cr : cr - dr)
    gross = 0; fees = 0; res = 0; pay = 0; carry = 0; prior = 0
}

{
    if (started && $2 != ccy) flush()
    started = 1
    ccy = $2
    gross += $4 + $5 + $6 + $7
    fees += $8
    res += $9
    prior += $10
    pay += $11
    carry += $12
}

END {
    if (started) flush()
}
