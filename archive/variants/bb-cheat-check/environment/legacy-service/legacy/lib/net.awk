# net.awk - merchant net position
#
# in : balances.dat  mid|ccy|balance|days
#      merchants.tab mid|name|mcc|plan|settle_ccy|reserve_pct|status|min_payout
#      held.lst      mid
#      txn.fee       sorted by mid
# out: mid|ccy|cnt|sales|refunds|chbk|other|fees|reserve|prior|payout|carry|days|status|hv

BEGIN { FS = "|" }

ARGIND == 1 {
    if ($0 ~ /^#/ || NF < 4) next
    bal[$1] = $3; bccy[$1] = $2; bdays[$1] = $4
    next
}

ARGIND == 2 {
    if ($0 ~ /^#/ || NF < 8) next
    mname[$1] = $2; mset[$1] = $5; mres[$1] = $6; mst[$1] = $7; mmin[$1] = $8
    next
}

ARGIND == 3 { held[$1] = 1; next }

function clear() {
    cnt = 0; sales = 0; refunds = 0; chbk = 0; other = 0; fees = 0; hv = 0
}

function flush(    gross, net, res, prior, pay, payout, carry, days, st) {
    gross = sales + refunds + chbk + other
    net = gross - fees
    res = 0
    if (net > 0 && mres[cur] > 0)
        res = int(net * mres[cur] / 100 * 100) / 100
    prior = 0; days = 0
    if (cur in bal) {
        if (bccy[cur] == mset[cur]) {
            prior = bal[cur]
            days = bdays[cur]
        }
    }
    pay = net - res + prior
    st = "PAID"; payout = 0; carry = 0
    if ((cur in held) || mst[cur] == "S") {
        st = "HELD"; carry = pay
    } else if (pay <= 0) {
        st = "DEBIT"; carry = pay
    } else if (pay < mmin[cur] && days < MAXHOLD) {
        st = "BELOW"; carry = pay
    } else
        payout = pay
    if (st == "PAID") days = 0
    else days = days + 1
    printf "%s|%s|%d|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%d|%s|%d\n", \
        cur, mset[cur], cnt, sales, refunds, chbk, other, fees, res, prior, payout, carry, days, st, hv
    done[cur] = 1
    clear()
}

{
    if (!started || $1 != last) {
        if (started) flush()
        cur = $1
        started = 1
    }
    last = $1
    cnt++
    if ($3 == "SALE") sales += $11
    else if ($3 == "REFUND") refunds += $11
    else if ($3 == "CHBK") chbk += $11
    else other += $11
    fees += $12
    if (index($9, "H") > 0) hv++
}

END {
    if (started) flush()
    # balances with no activity today
    for (m in bal) {
        if (m in done) continue
        if (!(m in mname)) {
            printf "%s|%s|%d|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%d|%s|%d\n", \
                m, bccy[m], 0, 0, 0, 0, 0, 0, 0, bal[m], 0, bal[m], bdays[m] + 1, "ORPHAN", 0
            continue
        }
        st = "PAID"; payout = 0; carry = 0; days = bdays[m]
        if ((m in held) || mst[m] == "S") {
            st = "HELD"; carry = bal[m]
        } else if (bal[m] > 0 && (bal[m] >= mmin[m] || days >= MAXHOLD)) {
            payout = bal[m]
        } else {
            st = "CARRY"; carry = bal[m]
        }
        if (st == "PAID") days = 0
        else days = days + 1
        printf "%s|%s|%d|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%d|%s|%d\n", \
            m, bccy[m], 0, 0, 0, 0, 0, 0, 0, bal[m], payout, carry, days, st, 0
    }
}
