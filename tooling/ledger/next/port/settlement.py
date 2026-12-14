#!/usr/bin/env python3
"""NIGHTSETL nightly merchant settlement - Python port.

usage: settlement.py <indir> <outdir> <rundate YYYYMMDD>

Reproduces the output of legacy/bin/run_settlement.sh byte for byte.
All text is handled as latin-1 so that one character is one byte, which is
how the legacy tools see it under LC_ALL=C.
"""
import datetime
import math
import os
import re
import sys
from decimal import Decimal

ENC = "latin-1"

CUTOFF = "220000"
BASE_CCY = "USD"
MAXAGE = "3"
HV_LIMIT = "5000"
REJECT_LIMIT = 500
DEFAULT_PLAN = "STD"
MAXHOLD = "30"
PAGE_LEN = 40
ZERO_DEC = "JPY KRW CLP"
TYPES = "SALE REFUND CHBK CHBR ADJ"

HOLIDAYS = {
    "20240101", "20240115", "20240219", "20240329", "20240527", "20240619",
    "20240704", "20240902", "20241128", "20241225", "20250101", "20250120",
    "20250217", "20250418", "20250526", "20250619", "20250704", "20250901",
    "20251127", "20251225",
}


# ---------------------------------------------------------------- awk values

class F(str):
    """A value that came from input data. awk treats it as a number in
    comparisons when it looks like one, otherwise as a string."""


_NUM_PREFIX = re.compile(r"[ \t\n\r\f\v]*[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_NUM_FULL = re.compile(r"[ \t\n]*[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?[ \t\n]*")


def num(v):
    """awk string-to-number: longest numeric prefix, else 0."""
    if isinstance(v, (int, float)):
        return float(v)
    m = _NUM_PREFIX.match(v)
    return float(m.group(0)) if m else 0.0


def looks_num(s):
    return _NUM_FULL.fullmatch(s) is not None


def tostr(v):
    """awk number-to-string (CONVFMT %.6g, integers printed whole)."""
    if isinstance(v, str):
        return str(v)
    if v == math.floor(v) and not math.isinf(v):
        return str(int(v))
    return "%.6g" % v


def _numeric(v):
    return isinstance(v, (int, float)) or (isinstance(v, F) and looks_num(v))


def acmp(a, b):
    """awk comparison: numeric when both sides are numeric, else string."""
    if _numeric(a) and _numeric(b):
        x, y = num(a), num(b)
    else:
        x, y = tostr(a), tostr(b)
    return (x > y) - (x < y)


def trim(s):
    return s.strip(" \t")


_UP = {c: c - 32 for c in range(ord("a"), ord("z") + 1)}


def upper(s):
    return s.translate(_UP)


def fmt2(x):
    return "%.2f" % num(x)


def dint(x):
    """printf %d of a float: truncate toward zero."""
    return int(num(x))


# ---------------------------------------------------------------- file helpers

def records(path):
    if not os.path.isfile(path):
        return []
    with open(path, "rb") as fh:
        data = fh.read().decode(ENC)
    recs = data.split("\n")
    if recs and recs[-1] == "":
        recs.pop()
    return recs


def write(path, lines):
    with open(path, "wb") as fh:
        fh.write("".join(l + "\n" for l in lines).encode(ENC))


def nf(rec):
    return 0 if rec == "" else rec.count("|") + 1


def sort_n_key(s):
    """Key used by GNU sort -n: optional blanks, optional minus, digits, fraction."""
    m = re.match(r"[ \t]*(-?)(\d*)(?:\.(\d*))?", s)
    sign, ip, fp = m.group(1), m.group(2), m.group(3) or ""
    if ip == "" and fp == "":
        return Decimal(0)
    d = Decimal((ip or "0") + "." + (fp or "0"))
    return -d if sign else d


def field(line, n):
    parts = line.split("|")
    return parts[n - 1] if n <= len(parts) else ""


# ---------------------------------------------------------------- stages

def merchant_rows(indir):
    return [r.split("|") for r in records(os.path.join(indir, "merchants.tab"))
            if not r.startswith("#") and nf(r) >= 8]


def ingest(indir, rundate):
    mrecs = records(os.path.join(indir, "merchants.tab"))
    trecs = records(os.path.join(indir, "txn.dat"))
    ok, rej, deferred = [], [], []
    if not mrecs:
        # with no merchant records the whole log is read as the merchant table
        return ok, rej, deferred
    mstat, mccy = {}, {}
    for r in mrecs:
        if r.startswith("#") or nf(r) < 8:
            continue
        f = r.split("|")
        mstat[f[0]] = f[6]
        mccy[f[0]] = f[4]

    seen = set()
    for fnr, raw in enumerate(trecs, 1):
        rec = raw[:-1] if raw.endswith("\r") else raw
        if rec.strip(" \t") == "" or rec.startswith("#"):
            continue

        def reject(code, msg):
            rej.append("%06d|%s|%s|%s" % (fnr, code, msg, raw))

        if nf(rec) != 11:
            reject("E01", "FIELD COUNT")
            continue
        f = rec.split("|")
        tid = trim(f[1])
        mid = trim(f[2])
        ts = trim(f[4])
        typ = upper(trim(f[5]))
        amt = trim(f[6])
        # A field that trimming left unchanged still compares as a number when it
        # looks like one. Once whitespace was stripped it is plain text.
        amt_v = F(amt) if amt == f[6] else amt
        ccy = upper(trim(f[7]))
        sch = upper(trim(f[8]))

        if tid == "" or len(tid) > 16:
            reject("E02", "BAD TXN ID")
            continue
        if mid not in mstat:
            reject("E03", "UNKNOWN MERCHANT")
            continue
        if mstat[mid] == "C":
            reject("E04", "MERCHANT CLOSED")
            continue
        if len(ts) != 14 or not re.fullmatch(r"[0-9]+", ts):
            reject("E05", "BAD TIMESTAMP")
            continue
        d, t = ts[:8], ts[8:14]
        if d > rundate:
            reject("E06", "FUTURE DATED")
            continue
        if num(rundate) - num(d) > num(MAXAGE):
            reject("E07", "STALE")
            continue
        if TYPES.find(typ) < 0:
            reject("E08", "BAD TYPE")
            continue
        if not re.match(r"[-+]?[0-9]*\.?[0-9]+", amt):
            reject("E09", "BAD AMOUNT")
            continue
        if num(amt) == 0:
            reject("E10", "ZERO AMOUNT")
            continue
        if typ != "ADJ" and acmp(amt_v, 0.0) < 0:
            reject("E11", "NEGATIVE AMOUNT")
            continue
        if not re.fullmatch(r"[A-Z][A-Z][A-Z]", ccy):
            reject("E12", "BAD CURRENCY")
            continue
        if (tid, typ) in seen:
            reject("E13", "DUPLICATE")
            continue
        seen.add((tid, typ))

        if d == rundate and t >= CUTOFF:
            deferred.append(raw)
            continue

        val = num(amt)
        if typ in ("REFUND", "CHBK"):
            val = -val
        fl = trim(f[10])
        if acmp(amt_v, F(HV_LIMIT)) > 0:
            fl += "H"
        if d < rundate:
            fl += "L"
        if mstat[mid] == "S":
            fl += "S"
        ok.append("|".join([mid, tid, typ, fmt2(val), ccy, sch, ts, trim(f[3]), fl, mccy[mid]]))
    return ok, rej, deferred


def pair(ok):
    srt = sorted(ok, key=lambda l: (field(l, 1), sort_n_key(field(l, 7)), l))
    cb, rv = set(), set()
    for l in srt:
        f = l.split("|")
        if f[2] == "CHBK":
            cb.add((f[0], f[1]))
        if f[2] == "CHBR":
            rv.add((f[0], f[1]))
    out = []
    for l in srt:
        f = l.split("|")
        if f[2] == "CHBK" and (f[0], f[1]) in rv:
            continue
        if f[2] == "CHBR" and (f[0], f[1]) in cb:
            continue
        out.append(l)
    return out


def fx(indir, txns, rej):
    rrecs = records(os.path.join(indir, "fx.tab"))
    if not rrecs:
        # with no rate records the item file is read as the rate table
        return []
    rate = {}
    for r in rrecs:
        if r.startswith("#") or nf(r) < 3:
            continue
        f = r.split("|")
        rate[(upper(f[0]), upper(f[1]))] = f[2]
    out = []
    for l in txns:
        f = l.split("|")
        frm, to = f[4], f[9]
        if frm == to:
            conv = num(f[3])
        elif (frm, to) in rate:
            conv = num(f[3]) * num(rate[(frm, to)])
        elif (to, frm) in rate:
            conv = num(f[3]) / num(rate[(to, frm)])
        elif (frm, BASE_CCY) in rate and (BASE_CCY, to) in rate:
            conv = num(f[3]) * num(rate[(frm, BASE_CCY)]) * num(rate[(BASE_CCY, to)])
        else:
            rej.append("%06d|%s|%s|%s" % (0, "E14", "NO RATE", l))
            continue
        if ZERO_DEC.find(to) >= 0:
            conv = "%.0f" % conv
        else:
            conv = "%.2f" % conv
        out.append(l + "|" + conv)
    return out


def fees(indir, txns, mrows):
    pct, fix, minf, maxf = {}, {}, {}, {}
    for r in records(os.path.join(indir, "plans.tab")):
        if r.startswith("#") or nf(r) < 5:
            continue
        f = r.split("|")
        k = (f[0], upper(f[1]), upper(f[2]))
        pct[k] = f[3]
        fix[k] = f[4]
        minf[k] = F(f[5]) if len(f) > 5 else F("")
        maxf[k] = F(f[6]) if len(f) > 6 else F("")
    mplan = {m[0]: m[3] for m in mrows}

    def lookup(p, s, t):
        for k in ((p, s, t), (p, "*", t), (DEFAULT_PLAN, s, t), (DEFAULT_PLAN, "*", t)):
            if k in pct:
                return k
        return None

    out = []
    for l in txns:
        f = l.split("|")
        k = lookup(mplan.get(f[0], ""), f[5], f[2])
        fee = 0.0
        if k is not None:
            if f[2] == "SALE":
                fee = num(f[10]) * num(pct[k]) / 100 + num(fix[k])
            elif f[2] == "REFUND":
                fee = num(f[10]) * num(pct[k]) / 100
            elif f[2] == "CHBK":
                fee = num(fix[k])
            if acmp(fee, minf[k]) < 0:
                fee = minf[k]
            if acmp(maxf[k], 0.0) > 0 and acmp(fee, maxf[k]) > 0:
                fee = maxf[k]
        out.append(l + "|" + fmt2(fee))
    return out


NETFMT = "%s|%s|%d|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%d|%s|%d"


def net(indir, txns, mrows):
    bal, bccy, bdays = {}, {}, {}
    for r in records(os.path.join(indir, "balances.dat")):
        if r.startswith("#") or nf(r) < 4:
            continue
        f = r.split("|")
        bal[f[0]] = F(f[2])
        bccy[f[0]] = F(f[1])
        bdays[f[0]] = F(f[3])
    mname, mset, mres, mst, mmin = {}, {}, {}, {}, {}
    for m in mrows:
        mname[m[0]] = m[1]
        mset[m[0]] = F(m[4])
        mres[m[0]] = F(m[5])
        mst[m[0]] = m[6]
        mmin[m[0]] = F(m[7])

    # merchants with a hold on file: plain text search of the holds list
    holds = records(os.path.join(indir, "holds.lst"))
    held = set()
    for r in records(os.path.join(indir, "merchants.tab")):
        first = r.split("|")[0]
        if first.startswith("#"):
            continue
        mid = first.strip(" \t")
        if any(mid in h for h in holds):
            held.add(mid)

    maxhold = F(MAXHOLD)
    out = []
    done = set()
    st = {"cur": None, "last": None}
    acc = {}

    def clear():
        acc.update(cnt=0, sales=0.0, refunds=0.0, chbk=0.0, other=0.0, fees=0.0, hv=0)

    def flush():
        cur = st["cur"]
        gross = acc["sales"] + acc["refunds"] + acc["chbk"] + acc["other"]
        netv = gross - acc["fees"]
        res = 0.0
        rp = mres.get(cur, F(""))
        if netv > 0 and acmp(rp, 0.0) > 0:
            res = math.trunc(netv * num(rp) / 100 * 100) / 100
        prior = 0.0
        days = 0.0
        if cur in bal and acmp(bccy[cur], mset.get(cur, F(""))) == 0:
            prior = num(bal[cur])
            days = bdays[cur]
        pay = netv - res + prior
        status, payout, carry = "PAID", 0.0, 0.0
        if cur in held or mst.get(cur) == "S":
            status, carry = "HELD", pay
        elif pay <= 0:
            status, carry = "DEBIT", pay
        elif acmp(pay, mmin.get(cur, F(""))) < 0 and acmp(days, maxhold) < 0:
            status, carry = "BELOW", pay
        else:
            payout = pay
        nd = 0.0 if status == "PAID" else num(days) + 1
        out.append(NETFMT % (cur, mset.get(cur, ""), acc["cnt"], acc["sales"], acc["refunds"],
                             acc["chbk"], acc["other"], acc["fees"], res, prior, payout, carry,
                             dint(nd), status, acc["hv"]))
        done.add(cur)
        clear()

    clear()
    started = False
    for l in txns:
        f = l.split("|")
        key = F(f[0])
        if not started or acmp(key, st["last"]) != 0:
            if started:
                flush()
            st["cur"] = f[0]
            started = True
        st["last"] = key
        acc["cnt"] += 1
        if f[2] == "SALE":
            acc["sales"] += num(f[10])
        elif f[2] == "REFUND":
            acc["refunds"] += num(f[10])
        elif f[2] == "CHBK":
            acc["chbk"] += num(f[10])
        else:
            acc["other"] += num(f[10])
        acc["fees"] += num(f[11])
        if "H" in f[8]:
            acc["hv"] += 1
    if started:
        flush()

    for m in bal:
        if m in done:
            continue
        b = bal[m]
        if m not in mname:
            out.append(NETFMT % (m, bccy[m], 0, 0, 0, 0, 0, 0, 0, num(b), 0, num(b),
                                 dint(num(bdays[m]) + 1), "ORPHAN", 0))
            continue
        status, payout, carry = "PAID", 0.0, 0.0
        days = bdays[m]
        if m in held or mst[m] == "S":
            status, carry = "HELD", num(b)
        elif acmp(b, 0.0) > 0 and (acmp(b, mmin[m]) >= 0 or acmp(days, maxhold) >= 0):
            payout = num(b)
        else:
            status, carry = "CARRY", num(b)
        nd = 0.0 if status == "PAID" else num(days) + 1
        out.append(NETFMT % (m, bccy[m], 0, 0, 0, 0, 0, 0, 0, num(b), payout, carry,
                             dint(nd), status, 0))
    return sorted(out, key=lambda l: (field(l, 1), l))


def payfile(netrows, mrows, mfile_empty, released, rundate, seq, vdate):
    lines = ["HNIGHTSETL%s%04d%s%-30s" % (rundate, seq, vdate, "")]
    n, tot, hsh = 0, 0.0, 0.0
    if mfile_empty:
        # with no merchant records the first data file read is taken as the name table
        name = {}
        if netrows:
            for l in netrows:
                if not l.startswith("#") and nf(l) >= 8:
                    f = l.split("|")
                    name[f[0]] = f[1]
            rel_rows = released
        else:
            rel_rows = []
    else:
        name = {m[0]: m[1] for m in mrows}
        for l in netrows:
            f = l.split("|")
            if num(f[10]) > 0:
                minor = num(f[10]) * 100
                lines.append("D%-8s%-20s%s%012d%s" % (f[0], name.get(f[0], "")[:20], f[1],
                                                      int(minor), vdate))
                n += 1
                tot += minor
                hsh += num(f[0])
        rel_rows = released
    for r in rel_rows:
        f = r.split("|")
        if acmp(F(f[2]), 0.0) > 0:
            minor = num(f[2]) * 100
            lines.append("R%-8s%-20s%s%012d%s" % (f[0], name.get(f[0], "")[:20], f[1], int(minor), vdate))
            n += 1
            tot += minor
            hsh += num(f[0])
    lines.append("T%06d%015d%010d" % (n, int(tot), int(hsh)))
    return lines


# ---------------------------------------------------------------- later stages

def _date(s):
    if not re.fullmatch(r"[0-9]{8}", s):
        return None
    try:
        return datetime.date(int(s[:4]), int(s[4:6]), int(s[6:8]))
    except ValueError:
        return None


RESERVE_DAYS = 90
DISPUTE_DAYS = 45
ALERT_REFUND_PCT = F("20")
ALERT_SPLIT_MIN = F("3")
ALERT_HV_MIN = F("3")
MIN_MONTHLY = F("25.00")


def reserve_stage(indir, netrows, rundate):
    """Reserve ledger. The legacy reads the old ledger with a shell `read` loop,
    which never sees a last line that has no newline."""
    run = _date(rundate)
    kept, released = [], []
    path = os.path.join(indir, "reserve.dat")
    if os.path.isfile(path):
        with open(path, "rb") as fh:
            parts = fh.read().decode(ENC).split("\n")[:-1]
        for line in parts:
            f = line.split("|")
            mid = f[0]
            if mid == "" or mid.startswith("#"):
                continue
            ccy = f[1] if len(f) > 1 else ""
            amt = f[2] if len(f) > 2 else ""
            held = "|".join(f[3:])
            d = _date(held)
            if d is None:
                continue
            age = (run - d).days
            if age >= RESERVE_DAYS:
                released.append("%s|%s|%s|%s|%d" % (mid, ccy, amt, held, age))
            else:
                kept.append("%s|%s|%s|%s" % (mid, ccy, amt, held))
    for l in netrows:
        f = l.split("|")
        if acmp(F(f[8]), 0.0) > 0:
            kept.append("%s|%s|%s|%s" % (f[0], f[1], f[8], rundate))
    book = sorted(kept, key=lambda l: (field(l, 1), field(l, 4), l))

    order, amt, cnt, oldest, maxage = [], {}, {}, {}, {}
    total = 0.0
    for r in released:
        f = r.split("|")
        k = f[0] + "|" + f[1]
        if k not in amt:
            order.append(k)
            amt[k] = 0.0
            cnt[k] = 0
        amt[k] += num(f[2])
        cnt[k] += 1
        if k not in oldest or acmp(F(f[3]), oldest[k]) < 0:
            oldest[k] = F(f[3])
        if k not in maxage or num(f[4]) > num(maxage[k]):
            maxage[k] = F(f[4])
        total += num(f[2])
    rpt = ["RESERVE RELEASE"]
    for k in order:
        p = k.split("|")
        rpt.append("%-8s %s %3d %12.2f %s %4d" % (p[0], p[1], cnt[k], amt[k], oldest[k], dint(maxage[k])))
    rpt.append("RELEASED %d LINES %.2f" % (len(released), total))
    return book, rpt, released


def _epoch_days(d):
    return (d - datetime.date(1970, 1, 1)).days * 86400


def disputes_stage(indir, txns, rundate):
    """Dispute book. The legacy builds today's chargeback key with
    `$1 ":" $2 "|" -$4 "|" ...`, which awk reads as a subtraction, so the
    amount ends up glued to the transaction id and the date takes its place."""
    now = _epoch_days(_date(rundate))

    new = []
    rev = set()
    for l in txns:
        f = l.split("|")
        if f[2] == "CHBK":
            new.append(f[0] + ":" + f[1] + tostr(0.0 - num(f[3])) + "|" + f[6][:8])
        elif f[2] == "CHBR":
            rev.add(f[0] + ":" + f[1])
    new.sort(key=lambda l: (field(l, 1), l))

    old = []
    path = os.path.join(indir, "disputes.dat")
    if os.path.isfile(path):
        for r in records(path):
            if r.startswith("#") or nf(r) < 4:
                continue
            f = r.split("|")
            old.append(f[0] + ":" + f[1] + "|" + f[2] + "|" + f[3])
    old.sort(key=lambda l: (field(l, 1), l))
    keep = [l for l in old if field(l, 1) not in rev]
    closed = [l for l in old if field(l, 1) in rev]

    def age(d):
        dd = _date(d)
        t = _epoch_days(dd) if dd is not None else -1
        return math.trunc((now - t) / 86400)

    rpt, book = [], []
    acc = dict(nnew=0, tnew=0.0, ncl=0, tcl=0.0, nexp=0, texp=0.0, nopen=0, topen=0.0)

    def line(tag, k, a, d):
        p = k.split(":")
        rpt.append("%-7s %-8s %-16s %12.2f %s %4d" % (tag, p[0], p[1] if len(p) > 1 else "", num(a), d, age(d)))

    def put(k, a, d):
        p = k.split(":")
        book.append(p[0] + "|" + (p[1] if len(p) > 1 else "") + "|" + a + "|" + d)

    def flds(l):
        f = l.split("|")
        return f[0], (f[1] if len(f) > 1 else ""), (f[2] if len(f) > 2 else "")

    for l in keep:
        k, a, d = flds(l)
        if age(d) > DISPUTE_DAYS:
            line("EXPIRED", k, a, d)
            acc["nexp"] += 1
            acc["texp"] += num(a)
        else:
            put(k, a, d)
            acc["nopen"] += 1
            acc["topen"] += num(a)
    for l in new:
        k, a, d = flds(l)
        line("NEW", k, a, d)
        put(k, a, d)
        acc["nnew"] += 1
        acc["tnew"] += num(a)
        acc["nopen"] += 1
        acc["topen"] += num(a)
    for l in closed:
        k, a, d = flds(l)
        line("CLOSED", k, a, d)
        acc["ncl"] += 1
        acc["tcl"] += num(a)
    rpt.append("NEW %d %.2f  CLOSED %d %.2f  EXPIRED %d %.2f  OPEN %d %.2f" % (
        acc["nnew"], acc["tnew"], acc["ncl"], acc["tcl"], acc["nexp"], acc["texp"], acc["nopen"], acc["topen"]))
    book.sort(key=lambda l: (field(l, 1), field(l, 2), l))
    return rpt, book


def vat_stage(indir, netrows):
    path = os.path.join(indir, "vat.tab")
    if not os.path.isfile(path):
        return ["NO VAT TABLE"]
    vrecs = records(path)
    if not vrecs:
        # with no VAT records the net file is read as the rate table and nothing prints
        return []
    rate = {}
    for r in vrecs:
        if r.startswith("#") or nf(r) < 2:
            continue
        f = r.split("|")
        rate[f[0]] = F(f[1])
    rows = sorted(netrows, key=lambda l: (field(l, 2), field(l, 1), l))
    out = []
    st = dict(seen=False, last=None, tfee=0.0, tvat=0.0)

    def total():
        calc = "%.2f" % (st["tfee"] * num(rate[st["last"]]) / 100)
        out.append("%-8s %s %12.2f %12.2f %12s %s" % ("TOTAL", st["last"], st["tfee"], st["tvat"], calc,
                                                     "" if ("%.2f" % st["tvat"]) == calc else "DIFF"))
        st["tfee"] = st["tvat"] = 0.0

    for l in rows:
        f = l.split("|")
        if acmp(F(f[7]), 0.0) == 0:
            continue
        if f[1] not in rate:
            continue
        if st["seen"] and acmp(F(f[1]), F(st["last"])) != 0:
            total()
        st["seen"] = True
        st["last"] = f[1]
        v = "%.2f" % (num(f[7]) * num(rate[f[1]]) / 100)
        out.append("%-8s %s %12.2f %12.2f" % (f[0], f[1], num(f[7]), num(v)))
        st["tfee"] += num(f[7])
        st["tvat"] += num(v)
    if st["seen"]:
        total()
    return out


_AWK_BLANKS = re.compile(r"[ \t\n]+")


def alerts_stage(txns, netrows):
    rows = []
    s, r = {}, {}
    for l in txns:
        f = l.split("|")
        if f[2] == "SALE":
            s[f[0]] = s.get(f[0], 0) + 1
        elif f[2] == "REFUND":
            r[f[0]] = r.get(f[0], 0) + 1
    for m in r:
        sm = s.get(m, 0)
        ratio = r[m] * 100.0 if sm == 0 else r[m] / sm * 100
        if acmp(ratio, ALERT_REFUND_PCT) > 0:
            rows.append("%s|REFUNDS|%d of %d sales|%.1f" % (m, r[m], sm, ratio))

    keys = sorted(f[0] + "|" + f[7] + "|" + f[3] for f in (l.split("|") for l in txns) if f[2] == "SALE")
    groups = []
    for k in keys:
        if groups and groups[-1][0] == k:
            groups[-1][1] += 1
        else:
            groups.append([k, 1])
    for k, c in groups:
        if acmp(float(c), ALERT_SPLIT_MIN) < 0:
            continue
        tokens = _AWK_BLANKS.split(("%7d %s" % (c, k)).strip(" \t\n"))
        p = tokens[1].split("|") if len(tokens) > 1 else [""]
        p += [""] * (3 - len(p))
        rows.append("%s|SPLIT|%s x%d|%s" % (p[0], p[1], c, p[2]))

    for l in netrows:
        f = l.split("|")
        if acmp(F(f[14]), ALERT_HV_MIN) >= 0:
            rows.append("%s|HIGHVAL|%d items|%s" % (f[0], dint(f[14]), f[10]))

    rows.sort(key=lambda l: (field(l, 1), field(l, 2), l))
    out = []
    for l in rows:
        f = l.split("|") + ["", "", "", ""]
        out.append("%-8s %-8s %-24s %s" % (f[0], f[1], f[2], f[3]))
    out.append("%d ALERTS" % len(rows))
    return out


def monthend_stage(indir, netrows, rundate, vdate):
    monthend = vdate[:6] != rundate[:6]
    path = os.path.join(indir, "mtd.dat")
    recs = records(path) if os.path.isfile(path) else []
    mtd, order = {}, []

    def addto(k, v):
        if k not in mtd:
            order.append(k)
            mtd[k] = 0.0
        mtd[k] += v

    if recs:
        for r in recs:
            if r.startswith("#") or nf(r) < 2:
                continue
            f = r.split("|")
            addto(f[0], num(f[1]))
        for l in netrows:
            f = l.split("|")
            if acmp(F(f[7]), 0.0) != 0:
                addto(f[0], num(f[7]))
    else:
        # with no month to date records the net file is read as the month to date table
        for l in netrows:
            if l.startswith("#") or nf(l) < 2:
                continue
            f = l.split("|")
            addto(f[0], num(f[1]))

    if not monthend:
        out = ["%s|%.2f" % (m, mtd[m]) for m in order]
        return [], sorted(out, key=lambda l: (field(l, 1), l))
    inv = ["MINIMUM FEE TOP UP " + rundate[:6]]
    cnt, tot = 0, 0.0
    for m in order:
        if acmp(mtd[m], MIN_MONTHLY) < 0:
            up = num(MIN_MONTHLY) - mtd[m]
            inv.append("%-8s %10.2f %10.2f" % (m, mtd[m], up))
            cnt += 1
            tot += up
    inv.append("TOP UPS %d %.2f" % (cnt, tot))
    return inv, []


def summary(netrows, mrows, mfile_empty, rundate):
    out = []
    if mfile_empty:
        return ["MERCHANTS 0  PAID 0  PAGES 0"]
    name = {m[0]: m[1] for m in mrows}
    rows = sorted(netrows, key=lambda l: (field(l, 2), field(l, 1), l))
    page = 0
    lines = 0
    seen = False
    lastccy = None
    tot = dict(cnt=0.0, gross=0.0, fees=0.0, res=0.0, prior=0.0, pay=0.0, carry=0.0)
    nmer = npaid = 0
    hfmt = "%-8s %-20s %4s %12s %12s %12s %12s %12s %12s %-6s %3s"

    def ccytotal():
        out.append("%-8s %-20s %4d %12.2f %12.2f %12.2f %12.2f %12.2f %12.2f" % (
            "", "TOTAL " + lastccy, int(tot["cnt"]), tot["gross"], tot["fees"], tot["res"],
            tot["prior"], tot["pay"], tot["carry"]))
        out.append("  AVG TICKET " + lastccy + ": " +
                   tostr(tot["gross"] / tot["cnt"] if tot["cnt"] > 0 else 0.0))
        out.append("  PAYOUT RATIO " + lastccy + ": " +
                   tostr(tot["pay"] / tot["gross"] * 100 if tot["gross"] != 0 else 0.0) + "%")
        out.append("")
        for k in tot:
            tot[k] = 0.0

    for l in rows:
        f = l.split("|")
        ccy = F(f[1])
        if seen and acmp(ccy, lastccy) != 0:
            ccytotal()
        if lines % PAGE_LEN == 0:
            page += 1
            head = "NIGHTSETL SETTLEMENT SUMMARY%20sRUN DATE %s   PAGE %3d" % ("", rundate, page)
            out.append(("\f" if page > 1 else "") + head)
            out.append(hfmt % ("MERCHANT", "NAME", "CNT", "GROSS", "FEES", "RESERVE", "PRIOR",
                               "PAYOUT", "CARRY", "STATUS", "HV"))
            out.append(hfmt % ("-" * 8, "-" * 20, "-" * 4, "-" * 12, "-" * 12, "-" * 12, "-" * 12,
                               "-" * 12, "-" * 12, "-" * 6, "-" * 3))
        seen = True
        lastccy = ccy
        gross = num(f[3]) + num(f[4]) + num(f[5]) + num(f[6])
        out.append("%-8s %-20s %4d %12.2f %12.2f %12.2f %12.2f %12.2f %12.2f %-6s %3d" % (
            f[0], name.get(f[0], "")[:20], dint(f[2]), gross, num(f[7]), num(f[8]), num(f[9]),
            num(f[10]), num(f[11]), f[13], dint(f[14])))
        lines += 1
        tot["cnt"] += num(f[2])
        tot["gross"] += gross
        tot["fees"] += num(f[7])
        tot["res"] += num(f[8])
        tot["prior"] += num(f[9])
        tot["pay"] += num(f[10])
        tot["carry"] += num(f[11])
        if f[13] == "PAID":
            npaid += 1
        nmer += 1
    if seen:
        ccytotal()
    out.append("MERCHANTS %d  PAID %d  PAGES %d" % (nmer, npaid, page))
    return out


def recon(indir, txns):
    """Terminal batch totals against the sales we received."""
    path = os.path.join(indir, "terminals.tot")
    if not os.path.isfile(path):
        return []
    trecs = records(path)
    tcnt, ttot, cnt, total = {}, {}, {}, {}
    if not trecs:
        # with no totals records the item file is read as the totals table
        trecs, txns = txns, []
    for r in trecs:
        if r.startswith("#") or nf(r) < 4:
            continue
        f = r.split("|")
        tcnt[(f[0], f[1])] = F(f[2])
        ttot[(f[0], f[1])] = F(f[3])
    for l in txns:
        f = l.split("|")
        if f[2] == "SALE":
            k = (f[0], f[7])
            cnt[k] = cnt.get(k, 0) + 1
            total[k] = total.get(k, 0.0) + num(f[3])
    rows = []
    for k in cnt:
        if k not in tcnt:
            rows.append("%s|%s|%s|%d|%d|%s|%s" % (k[0], k[1], "NOTERM", cnt[k], 0, fmt2(total[k]), "-"))
        elif acmp(float(cnt[k]), tcnt[k]) != 0:
            rows.append("%s|%s|%s|%d|%d|%s|%s" % (k[0], k[1], "COUNT", cnt[k], dint(tcnt[k]),
                                                 fmt2(total[k]), ttot[k]))
        elif fmt2(total[k]) != str(ttot[k]):
            rows.append("%s|%s|%s|%d|%d|%s|%s" % (k[0], k[1], "AMOUNT", cnt[k], dint(tcnt[k]),
                                                 fmt2(total[k]), ttot[k]))
    for k in tcnt:
        if k in cnt or acmp(tcnt[k], 0.0) == 0:
            continue
        rows.append("%s|%s|%s|%d|%d|%s|%s" % (k[0], k[1], "NOTXN", 0, dint(tcnt[k]), "-", ttot[k]))
    rows.sort(key=lambda l: (field(l, 1), field(l, 2), l))
    out = []
    for l in rows:
        f = l.split("|")
        f += [""] * (7 - len(f))
        out.append("%-8s %-6s %-7s %5d %5d %12s %12s" % (f[0], f[1], f[2], dint(f[3]), dint(f[4]), f[5], f[6]))
    out.append("%d exceptions" % len(rows))
    return out


def scheme_report(txns):
    """Card scheme mix per settlement currency, largest volume first."""
    n, vol, fee = {}, {}, {}
    for l in txns:
        f = l.split("|")
        if f[2] in ("SALE", "REFUND"):
            k = (f[9], f[5] if f[5] != "" else "UNKNOWN")
            n[k] = n.get(k, 0) + 1
            vol[k] = vol.get(k, 0.0) + num(f[10])
            fee[k] = fee.get(k, 0.0) + num(f[11])
    rows = ["%s|%s|%.2f|%d|%.2f" % (k[0], k[1], vol[k], n[k], fee[k]) for k in n]
    rows.sort(key=lambda l: (field(l, 1), -sort_n_key(field(l, 3)), l))
    tot = {}
    for l in rows:
        f = l.split("|")
        tot[f[0]] = tot.get(f[0], 0.0) + num(f[2])
    out = []
    last = None
    rank = 0
    for l in rows:
        f = l.split("|")
        ccy = F(f[0])
        differs = (ccy != "") if last is None else (acmp(ccy, last) != 0)
        if differs:
            if last is not None and last != "":
                out.append("")
            out.append("SCHEME MIX " + f[0])
            last = ccy
            rank = 0
        rank += 1
        v = num(f[2])
        share = v / tot[f[0]] * 100 if tot[f[0]] != 0 else 0.0
        eff = num(f[4]) / v * 100 if v != 0 else 0.0
        out.append("%2d %-8s %6d %14.2f %10.2f %6.1f%% %7.3f" % (rank, f[1], dint(f[3]), v, num(f[4]), share, eff))
    return out


def statements(outdir, txns, mrows, rundate):
    """One statement file per merchant with activity."""
    sdir = os.path.join(outdir, "stmt")
    os.makedirs(sdir, exist_ok=True)
    name = {m[0]: m[1] for m in mrows}
    groups = []
    last = None
    for l in txns:
        f = l.split("|")
        key = F(f[0])
        if last is None or acmp(key, last) != 0:
            groups.append((f[0], []))
            last = key
        groups[-1][1].append(f)
    for mid, items in groups:
        lines = ["STATEMENT %s %s" % (mid, name.get(mid, "")),
                 "DATE %s/%s/%s" % (rundate[4:6], rundate[6:8], rundate[0:4]), ""]
        bal = tamt = tfee = 0.0
        for f in items:
            bal += num(f[10]) - num(f[11])
            tamt += num(f[10])
            tfee += num(f[11])
            ts = f[6]
            lines.append("%s:%s:%s %-6s %-12s %10s %s %12.2f %10.2f %12.2f" % (
                ts[8:10], ts[10:12], ts[12:14], f[2], f[1][:12], f[3], f[4], num(f[10]), num(f[11]), bal))
        lines.append("%-44s %12.2f %10.2f %12.2f" % ("TOTAL %d ITEMS" % len(items), tamt, tfee, bal))
        write(os.path.join(sdir, mid + ".txt"), lines)


def gl_journal(netrows, rundate):
    """Ledger postings in minor units, one balanced block per currency."""
    rows = sorted(netrows, key=lambda l: (field(l, 2), field(l, 1), l))
    out = []
    state = {"seq": 0, "dr": 0.0, "cr": 0.0}

    def minor(x):
        return float(math.trunc(x * 100 + 0.5))

    def post(ccy, acct, dc, amt):
        if amt == 0:
            return
        if amt < 0:
            amt = -amt
            dc = "C" if dc == "D" else "D"
        state["seq"] += 1
        out.append("%05d|%s|%s|%s|%s|%d" % (state["seq"], rundate, ccy, acct, dc, int(amt)))
        if dc == "D":
            state["dr"] += amt
        else:
            state["cr"] += amt

    def flush(ccy, a):
        state["dr"] = state["cr"] = 0.0
        post(ccy, "1100", "D", minor(a["gross"]))
        post(ccy, "4000", "C", minor(a["fees"]))
        post(ccy, "2150", "C", minor(a["res"]))
        post(ccy, "2100", "C", minor(a["pay"]))
        post(ccy, "2190", "C", minor(a["carry"] - a["prior"]))
        dr, cr = state["dr"], state["cr"]
        if dr != cr:
            post(ccy, "9999", "C" if dr > cr else "D", dr - cr if dr > cr else cr - dr)
        for k in a:
            a[k] = 0.0

    acc = dict(gross=0.0, fees=0.0, res=0.0, pay=0.0, carry=0.0, prior=0.0)
    cur = None
    for l in rows:
        f = l.split("|")
        ccy = F(f[1])
        if cur is not None and acmp(ccy, cur) != 0:
            flush(cur, acc)
        cur = ccy
        acc["gross"] += num(f[3]) + num(f[4]) + num(f[5]) + num(f[6])
        acc["fees"] += num(f[7])
        acc["res"] += num(f[8])
        acc["prior"] += num(f[9])
        acc["pay"] += num(f[10])
        acc["carry"] += num(f[11])
    if cur is not None:
        flush(cur, acc)
    return out


def aging(carry_lines, rundate):
    """Carried balances by age. The start date uses the legacy 30-day-month arithmetic."""
    labels = {1: "0-7", 2: "8-14", 3: "15-30", 4: "31+"}
    cnt = {1: 0, 2: 0, 3: 0, 4: 0}

    def since(days):
        y, m, d = num(rundate[0:4]), num(rundate[4:6]), num(rundate[6:8])
        n = y * 360 + (m - 1) * 30 + (d - 1) - days
        y = math.trunc(n / 360)
        n = math.fmod(n, 360)
        m = math.trunc(n / 30) + 1
        d = math.fmod(n, 30) + 1
        return "%04d%02d%02d" % (int(y), int(m), int(d))

    out = []
    for l in carry_lines:
        f = l.split("|")
        days = num(f[3])
        b = 1 if days <= 7 else 2 if days <= 14 else 3 if days <= 30 else 4
        cnt[b] += 1
        out.append("%-8s %s %12.2f %4d %s %s" % (f[0], f[1], num(f[2]), int(days), since(days), labels[b]))
    out.append("BUCKETS 0-7:%d 8-14:%d 15-30:%d 31+:%d" % (cnt[1], cnt[2], cnt[3], cnt[4]))
    return out


def rejects_report(rej, footer=True):
    lines = sorted(rej, key=lambda l: (field(l, 2), sort_n_key(field(l, 1)), l))
    if footer and rej:
        lines.append("--")
        counts = {}
        for l in rej:
            c = field(l, 2)
            counts[c] = counts.get(c, 0) + 1
        for c in sorted(counts):
            lines.append("%7d %s" % (counts[c], c))
    return lines


# ---------------------------------------------------------------- driver

def next_seq(indir):
    """The legacy shell adds one with $(( )), which reads a leading 0 as octal and
    0x as hex. When the text is not a valid number in its base the shell reports an
    error and carries on with no sequence, which prints as zero."""
    path = os.path.join(indir, "control.ctl")
    last = "0"
    if os.path.isfile(path):
        cands = [r for r in records(path) if r.startswith("LAST_SEQ=")]
        last = cands[-1].split("=")[1] if cands else ""
    s = last.strip(" \t")
    if s == "":
        return 1
    if re.fullmatch(r"0[xX][0-9a-fA-F]+", s):
        return int(s, 16) + 1
    if re.fullmatch(r"0[0-7]*", s):
        return int(s, 8) + 1
    if re.fullmatch(r"[1-9][0-9]*", s):
        return int(s) + 1
    return None


def value_date(rundate):
    d = datetime.date(int(rundate[:4]), int(rundate[4:6]), int(rundate[6:8]))
    d += datetime.timedelta(days=1)
    while d.isoweekday() >= 6 or d.strftime("%Y%m%d") in HOLIDAYS:
        d += datetime.timedelta(days=1)
    return d.strftime("%Y%m%d")


def main(argv):
    if len(argv) < 4 or not argv[1] or not argv[2] or not argv[3]:
        sys.stderr.write("usage: run_settlement.sh <indir> <outdir> <rundate>\n")
        return 2
    indir, outdir, rundate = argv[1], argv[2], argv[3]
    if not os.path.isdir(indir):
        sys.stderr.write("run_settlement: no such input dir %s\n" % indir)
        return 2
    for name in ("txn.dat", "merchants.tab", "plans.tab", "fx.tab"):
        if not os.path.isfile(os.path.join(indir, name)):
            sys.stderr.write("run_settlement: missing %s\n" % name)
            return 3
    os.makedirs(outdir, exist_ok=True)

    seq = next_seq(indir)
    vdate = value_date(rundate)

    ok, rej, deferred = ingest(indir, rundate)
    if len(rej) > REJECT_LIMIT:
        write(os.path.join(outdir, "rejects.rpt"), rejects_report(rej, footer=False))
        sys.stderr.write("run_settlement: reject limit exceeded (%d) - run abandoned\n" % len(rej))
        return 4

    mrows = merchant_rows(indir)
    mfile_empty = not records(os.path.join(indir, "merchants.tab"))
    txns = pair(ok)
    write(os.path.join(outdir, "recon.rpt"), recon(indir, txns))
    txns = fx(indir, txns, rej)
    txns = fees(indir, txns, mrows)
    write(os.path.join(outdir, "scheme.rpt"), scheme_report(txns))
    netrows = net(indir, txns, mrows)
    book, rrpt, released = reserve_stage(indir, netrows, rundate)
    write(os.path.join(outdir, "reserve.dat"), book)
    write(os.path.join(outdir, "reserve.rpt"), rrpt)
    drpt, dbook = disputes_stage(indir, txns, rundate)
    write(os.path.join(outdir, "disputes.rpt"), drpt)
    write(os.path.join(outdir, "disputes.dat"), dbook)
    statements(outdir, txns, mrows, rundate)
    write(os.path.join(outdir, "vat.rpt"), vat_stage(indir, netrows))
    write(os.path.join(outdir, "alerts.rpt"), alerts_stage(txns, netrows))
    inv, mtd = monthend_stage(indir, netrows, rundate, vdate)
    write(os.path.join(outdir, "invoice.rpt"), inv)
    write(os.path.join(outdir, "mtd.dat"), mtd)

    write(os.path.join(outdir, "settlement.out"),
          payfile(netrows, mrows, mfile_empty, released, rundate, seq or 0, vdate))
    write(os.path.join(outdir, "summary.rpt"), summary(netrows, mrows, mfile_empty, rundate))
    carry = ["%s|%s|%s|%d" % (field(l, 1), field(l, 2), field(l, 12), dint(field(l, 13)))
             for l in netrows if num(field(l, 12)) != 0]
    write(os.path.join(outdir, "carry_forward.dat"), carry)
    write(os.path.join(outdir, "gl.dat"), gl_journal(netrows, rundate))
    write(os.path.join(outdir, "aging.rpt"), aging(carry, rundate))
    write(os.path.join(outdir, "rejects.rpt"), rejects_report(rej))
    write(os.path.join(outdir, "deferred.dat"), deferred)
    write(os.path.join(outdir, "control.ctl"), ["LAST_SEQ=%04d" % (seq or 0)])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
