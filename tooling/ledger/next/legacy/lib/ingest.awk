# ingest.awk - validate raw transactions
#
# in : merchants.tab, txn.dat
# out: OKF  mid|id|type|amount|ccy|scheme|ts|term|flags|settle_ccy
#      REJF line|code|reason|raw
#      DEFF raw lines held over for the next run

BEGIN {
    FS = "|"; OFS = "|"
    TYPES = "SALE REFUND CHBK CHBR ADJ"
    nok = 0; nrej = 0
}

function rej(code, msg) {
    printf "%06d|%s|%s|%s\n", FNR, code, msg, raw > REJF
    nrej++
}

FNR == NR {
    if ($0 ~ /^#/ || NF < 8) next
    mstat[$1] = $7
    mccy[$1] = $5
    next
}

{
    raw = $0
    sub(/\r$/, "")
    if ($0 ~ /^[ \t]*$/ || $0 ~ /^#/) next
    if (NF != 11) { rej("E01", "FIELD COUNT"); next }

    id  = trim($2)
    mid = trim($3)
    ts  = trim($5)
    typ = toupper(trim($6))
    amt = trim($7)
    ccy = toupper(trim($8))
    sch = toupper(trim($9))

    if (id == "" || length(id) > 16) { rej("E02", "BAD TXN ID"); next }
    if (!(mid in mstat)) { rej("E03", "UNKNOWN MERCHANT"); next }
    if (mstat[mid] == "C") { rej("E04", "MERCHANT CLOSED"); next }
    if (length(ts) != 14 || ts !~ /^[0-9]+$/) { rej("E05", "BAD TIMESTAMP"); next }
    d = substr(ts, 1, 8)
    t = substr(ts, 9, 6)
    if (d > RUNDATE) { rej("E06", "FUTURE DATED"); next }
    if (RUNDATE - d > MAXAGE) { rej("E07", "STALE"); next }
    if (index(TYPES, typ) == 0) { rej("E08", "BAD TYPE"); next }
    if (!isnum(amt)) { rej("E09", "BAD AMOUNT"); next }
    if (amt + 0 == 0) { rej("E10", "ZERO AMOUNT"); next }
    if (typ != "ADJ" && amt < 0) { rej("E11", "NEGATIVE AMOUNT"); next }
    if (ccy !~ /^[A-Z][A-Z][A-Z]$/) { rej("E12", "BAD CURRENCY"); next }
    if ((id, typ) in seen) { rej("E13", "DUPLICATE"); next }
    seen[id, typ] = 1

    # after cutoff today -> tomorrow's run
    if (d == RUNDATE && t >= CUTOFF) {
        print raw > DEFF
        ndef++
        next
    }

    val = amt + 0
    if (typ == "REFUND" || typ == "CHBK") val = -val

    fl = trim($11)
    if (amt > HVLIMIT) fl = fl "H"
    if (d < RUNDATE) fl = fl "L"
    if (mstat[mid] == "S") fl = fl "S"

    print mid, id, typ, fmt2(val), ccy, sch, ts, trim($4), fl, mccy[mid] > OKF
    nok++
}

END {
    printf "%d %d %d\n", nok, nrej, ndef
}
