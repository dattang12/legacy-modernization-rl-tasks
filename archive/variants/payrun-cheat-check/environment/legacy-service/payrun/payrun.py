#!/usr/bin/env python3
"""PAYRUN - biweekly payroll batch (reference implementation of the legacy host).

usage: payrun.py <input_dir> <output_dir> <period_end YYYYMMDD>

This file runs inside the hidden legacy service and is also the reference
solution. Behaviours that make the job hard to reproduce from its outputs are
switched by the constants in the BEHAVIOUR block, so the task can be made
easier or harder without touching the logic.
"""
import datetime
import os
import re
import sys

# ------------------------------------------------------------------ behaviour
OT_WEEKS_ARE_PERIOD_HALVES = True    # "week" = days 1-7 and 8-14 of the period, not Sun-Sat
HOURLY_ROUND_HALF_UP_FLOAT = True    # each pay line: int(x * 100 + 0.5) / 100 in binary floating point
SALARY_TRUNCATES = True              # salaried period pay is truncated to the cent, not rounded
FED_TAX_TRUNCATES = True             # federal tax per period is truncated to the cent
YTD_YEAR_FROM_PAY_DATE = True        # year-to-date resets on the pay date's year, not the period's
CHECK_SKIP_THOUSANDS = True          # check numbers ending in 000 are never used
PAY_TYPE_CASE_SENSITIVE = True       # only "H" is hourly; anything else is salaried
NAME_TRUNCATE_BYTES_ON_CHECK = True  # check names are cut at 24 bytes of UTF-8, register at 24 characters
DUPLICATE_EMPLOYEE_LAST_WINS = True  # a repeated employee row replaces the earlier one
POSTTAX_SHORTFALL_TAKES_REST = True  # a post-tax deduction larger than net pay takes what is left
REGISTER_PAGE_LINES = 25             # a department longer than this continues on a new page (0 = never)
CHECK_NUMBER_OVERFLOWS = True        # check numbers past 999999 print with 7 digits and shift the record
ANNUAL_TAX_ON_ROUNDED_TAXABLE = True # federal tax annualises taxable wages rounded to whole dollars

# ------------------------------------------------------------------ site configuration
PERIOD_DAYS = 14
PAY_LAG = 6
OT_WEEKLY = 40.0
OT_FACTOR = 1.5
HOL_FACTOR = 2.0
SS_RATE = 6.2
SS_BASE = {2024: 168600.0, 2025: 176100.0, 2026: 176100.0}
MED_RATE = 1.45
MED_ADDL_RATE = 0.9
MED_ADDL_OVER = 200000.0
ALLOWANCE = 4300.0
PERIODS = 26
FIRST_CHECK = 100001
BRACKETS = {
    "S": [(11600, 10), (47150, 12), (100525, 22), (191950, 24), (None, 32)],
    "M": [(23200, 10), (94300, 12), (201050, 22), (383900, 24), (None, 32)],
    "H": [(16550, 10), (63100, 12), (100500, 22), (191950, 24), (None, 32)],
}
STATE_RATE = {"CA": 4.0, "NY": 5.5, "IL": 4.95, "PA": 3.07, "MA": 5.0, "GA": 5.49}
HOLIDAYS = {
    "20240101", "20240115", "20240219", "20240329", "20240527", "20240619",
    "20240704", "20240902", "20241128", "20241225", "20250101", "20250120",
    "20250217", "20250418", "20250526", "20250619", "20250704", "20250901",
    "20251127", "20251225",
}
CODES = ("REG", "OT", "HOL", "SICK", "VAC")

ENC = "utf-8"
ERR = "surrogateescape"


# ------------------------------------------------------------------ helpers

def records(path):
    if not os.path.isfile(path):
        return []
    with open(path, "rb") as fh:
        data = fh.read().decode(ENC, ERR)
    recs = data.split("\n")
    if recs and recs[-1] == "":
        recs.pop()
    return [r[:-1] if r.endswith("\r") else r for r in recs]


def write(path, lines):
    with open(path, "wb") as fh:
        fh.write("".join(l + "\n" for l in lines).encode(ENC, ERR))


def write_bytes(path, lines):
    with open(path, "wb") as fh:
        fh.write(b"".join(l + b"\n" for l in lines))


def dec(s):
    s = s.strip()
    if not re.fullmatch(r"-?[0-9]+(\.[0-9]+)?", s):
        return None
    return float(s)


def half_up(x):
    if HOURLY_ROUND_HALF_UP_FLOAT:
        return (int(x * 100 + 0.5) if x >= 0 else -int(-x * 100 + 0.5)) / 100
    return round(x, 2)


def trunc2(x):
    return int(x * 100) / 100


def cents(x):
    return int(round(x * 100))


def date(s):
    if not re.fullmatch(r"[0-9]{8}", s or ""):
        return None
    try:
        return datetime.date(int(s[:4]), int(s[4:6]), int(s[6:8]))
    except ValueError:
        return None


def ymd(d):
    return d.strftime("%Y%m%d")


ONES = ["ZERO", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE", "TEN",
        "ELEVEN", "TWELVE", "THIRTEEN", "FOURTEEN", "FIFTEEN", "SIXTEEN", "SEVENTEEN", "EIGHTEEN",
        "NINETEEN"]
TENS = ["", "", "TWENTY", "THIRTY", "FORTY", "FIFTY", "SIXTY", "SEVENTY", "EIGHTY", "NINETY"]


def words_under_1000(n):
    out = []
    if n >= 100:
        out.append(ONES[n // 100] + " HUNDRED")
        n %= 100
    if n >= 20:
        out.append(TENS[n // 10] + ("-" + ONES[n % 10] if n % 10 else ""))
    elif n > 0:
        out.append(ONES[n])
    return " ".join(out)


def amount_words(amount):
    c = cents(amount)
    dollars, rest = divmod(c, 100)
    if dollars == 0:
        text = "ZERO"
    else:
        parts = []
        for scale, label in ((1000000, "MILLION"), (1000, "THOUSAND"), (1, "")):
            chunk = (dollars // scale) % 1000
            if chunk:
                parts.append(words_under_1000(chunk) + (" " + label if label else ""))
        text = " ".join(parts)
    return "%s AND %02d/100" % (text, rest)


# ------------------------------------------------------------------ the job

def pay_date(period_end):
    d = period_end + datetime.timedelta(days=PAY_LAG)
    while d.isoweekday() >= 6 or ymd(d) in HOLIDAYS:
        d -= datetime.timedelta(days=1)
    return d


def fed_tax(taxable, filing, allowances):
    if ANNUAL_TAX_ON_ROUNDED_TAXABLE:
        taxable = float(int(taxable + 0.5)) if taxable >= 0 else -float(int(-taxable + 0.5))
    annual = taxable * PERIODS - allowances * ALLOWANCE
    if annual <= 0:
        return 0.0
    tax, lower = 0.0, 0.0
    for upper, pct in BRACKETS.get(filing, BRACKETS["S"]):
        top = annual if upper is None else min(annual, upper)
        if top > lower:
            tax += (top - lower) * pct / 100
        if upper is None or annual <= upper:
            break
        lower = upper
    per = tax / PERIODS
    return trunc2(per) if FED_TAX_TRUNCATES else half_up(per)


def main(argv):
    if len(argv) != 4:
        sys.stderr.write("usage: payrun <input_dir> <output_dir> <period_end>\n")
        return 2
    indir, outdir, pe = argv[1], argv[2], argv[3]
    if not os.path.isdir(indir):
        sys.stderr.write("payrun: no such input dir %s\n" % indir)
        return 2
    for name in ("employees.tab", "timecards.dat"):
        if not os.path.isfile(os.path.join(indir, name)):
            sys.stderr.write("payrun: missing %s\n" % name)
            return 3
    period_end = date(pe)
    if period_end is None:
        sys.stderr.write("payrun: bad period end %s\n" % pe)
        return 2
    os.makedirs(outdir, exist_ok=True)

    period_start = period_end - datetime.timedelta(days=PERIOD_DAYS - 1)
    pdate = pay_date(period_end)
    year = pdate.year if YTD_YEAR_FROM_PAY_DATE else period_end.year
    exc = []

    # employees
    emps = {}
    order = []
    for n, r in enumerate(records(os.path.join(indir, "employees.tab")), 1):
        if r.startswith("#") or r.strip() == "":
            continue
        f = r.split("|")
        if len(f) != 11:
            exc.append(("E01", "%06d" % n, "BAD EMPLOYEE ROW"))
            continue
        eid = f[0].strip()
        rate = dec(f[4])
        if rate is None or rate < 0:
            exc.append(("E02", eid, "BAD RATE"))
            continue
        allow = f[7].strip()
        e = dict(id=eid, name=f[1].strip(), dept=f[2].strip(), ptype=f[3].strip(), rate=rate,
                 status=f[5].strip(), filing=f[6].strip(), allow=int(allow) if allow.isdigit() else 0,
                 state=f[8].strip(), hire=date(f[9].strip()), term=date(f[10].strip()))
        if not PAY_TYPE_CASE_SENSITIVE:
            e["ptype"] = e["ptype"].upper()
        if eid in emps:
            if not DUPLICATE_EMPLOYEE_LAST_WINS:
                exc.append(("E03", eid, "DUPLICATE EMPLOYEE"))
                continue
            exc.append(("E03", eid, "DUPLICATE EMPLOYEE"))
        else:
            order.append(eid)
        emps[eid] = e

    # timecards: hours per employee, code and half of the period
    hours = {}
    for n, r in enumerate(records(os.path.join(indir, "timecards.dat")), 1):
        if r.startswith("#") or r.strip() == "":
            continue
        f = r.split("|")
        if len(f) < 4:
            exc.append(("T01", "%06d" % n, "BAD TIMECARD ROW"))
            continue
        eid, wd, code, hrs = f[0].strip(), date(f[1].strip()), f[2].strip().upper(), dec(f[3])
        if eid not in emps:
            exc.append(("T02", eid, "NO EMPLOYEE"))
            continue
        if wd is None or hrs is None:
            exc.append(("T03", eid, "BAD DATE OR HOURS"))
            continue
        if not (period_start <= wd <= period_end):
            exc.append(("T04", eid, "OUT OF PERIOD " + ymd(wd)))
            continue
        if code not in CODES:
            exc.append(("T05", eid, "BAD CODE " + code))
            continue
        e = emps[eid]
        if e["ptype"] != "H" and code == "OT":
            exc.append(("T06", eid, "EXEMPT OT"))
            continue
        if OT_WEEKS_ARE_PERIOD_HALVES:
            wk = 0 if (wd - period_start).days < 7 else 1
        else:
            wk = (wd - datetime.timedelta(days=wd.isoweekday() % 7)).toordinal()
        key = (eid, code, wk)
        hours[key] = hours.get(key, 0.0) + hrs

    # year to date
    ytd = {}
    for r in records(os.path.join(indir, "ytd.dat")):
        if r.startswith("#"):
            continue
        f = r.split("|")
        if len(f) < 8:
            continue
        vals = [dec(x) or 0.0 for x in f[2:7]]
        dmap = {}
        for item in f[7].split(";"):
            if "=" in item:
                k, v = item.split("=", 1)
                dmap[k.strip()] = dec(v) or 0.0
        if f[1].strip() != str(year):
            vals, dmap = [0.0] * 5, {}
        ytd[f[0].strip()] = dict(gross=vals[0], ss=vals[1], med=vals[2], fed=vals[3], st=vals[4], ded=dmap)

    # deductions, in file order
    deds = {}
    for r in records(os.path.join(indir, "deductions.tab")):
        if r.startswith("#") or r.strip() == "":
            continue
        f = r.split("|")
        if len(f) < 6:
            continue
        deds.setdefault(f[0].strip(), []).append(dict(code=f[1].strip(), kind=f[2].strip().upper(),
                                                      value=dec(f[3]) or 0.0, limit=dec(f[4]),
                                                      pretax=f[5].strip().upper() == "Y"))

    # pay each employee
    rows = []
    for eid in order:
        e = emps[eid]
        if e["status"] == "T" and e["term"] is not None and e["term"] < period_start:
            exc.append(("P01", eid, "TERMINATED"))
            continue
        if e["hire"] is not None and e["hire"] > period_end:
            exc.append(("P02", eid, "NOT YET HIRED"))
            continue
        h = {c: sum(v for (i, cc, w), v in hours.items() if i == eid and cc == c) for c in CODES}
        reg_h, ot_h = 0.0, h["OT"]
        if e["ptype"] == "H":
            weeks = sorted({w for (i, cc, w) in hours if i == eid and cc == "REG"})
            for w in weeks:
                wreg = hours[(eid, "REG", w)]
                if wreg > OT_WEEKLY:
                    reg_h += OT_WEEKLY
                    ot_h += wreg - OT_WEEKLY
                else:
                    reg_h += wreg
            rate = e["rate"]
            lines = [reg_h * rate, ot_h * rate * OT_FACTOR, h["HOL"] * rate * HOL_FACTOR,
                     h["SICK"] * rate, h["VAC"] * rate]
            gross = sum(half_up(x) for x in lines)
        else:
            reg_h, ot_h = 0.0, 0.0
            if e["status"] == "L":
                hourly = e["rate"] / 2080
                gross = half_up((h["SICK"] + h["VAC"]) * hourly)
            else:
                per = e["rate"] / PERIODS
                gross = trunc2(per) if SALARY_TRUNCATES else half_up(per)
        gross = round(gross, 2)

        y = ytd.get(eid, dict(gross=0.0, ss=0.0, med=0.0, fed=0.0, st=0.0, ded={}))
        pre, post = [], []
        for d in deds.get(eid, []):
            (pre if d["pretax"] else post).append(d)
        pretax_total = 0.0
        taken = {}
        for d in pre:
            amt = half_up(gross * d["value"] / 100) if d["kind"] == "PCT" else d["value"]
            if d["limit"] is not None:
                room = d["limit"] - y["ded"].get(d["code"], 0.0) - taken.get(d["code"], 0.0)
                amt = max(0.0, min(amt, room))
            amt = min(amt, gross - pretax_total)
            taken[d["code"]] = taken.get(d["code"], 0.0) + amt
            pretax_total += amt

        taxable = gross - pretax_total
        fed = fed_tax(taxable, e["filing"], e["allow"])
        room = SS_BASE.get(year, SS_BASE[2025]) - y["ss"]
        ss_w = max(0.0, min(gross, room))
        ss = half_up(ss_w * SS_RATE / 100)
        med = half_up(gross * MED_RATE / 100)
        over = (y["med"] + gross) - max(y["med"], MED_ADDL_OVER)
        if over > 0:
            med += half_up(over * MED_ADDL_RATE / 100)
        st = half_up(taxable * STATE_RATE.get(e["state"], 0.0) / 100)
        net = gross - pretax_total - fed - ss - med - st
        post_total = 0.0
        for d in post:
            amt = half_up(gross * d["value"] / 100) if d["kind"] == "PCT" else d["value"]
            if d["limit"] is not None:
                room_d = d["limit"] - y["ded"].get(d["code"], 0.0) - taken.get(d["code"], 0.0)
                amt = max(0.0, min(amt, room_d))
            if amt > net - post_total:
                exc.append(("D01", eid, "DED SHORT " + d["code"]))
                amt = max(0.0, net - post_total) if POSTTAX_SHORTFALL_TAKES_REST else 0.0
            taken[d["code"]] = taken.get(d["code"], 0.0) + amt
            post_total += amt
        net = round(net - post_total, 2)
        if net < 0:
            exc.append(("P03", eid, "NEGATIVE NET"))
        rows.append(dict(e=e, reg=reg_h, ot=ot_h, gross=gross, fed=fed, ss=ss, med=med, st=st,
                         ded=round(pretax_total + post_total, 2), net=net, ss_w=ss_w, taken=taken, check=""))

    if not rows:
        exc.append(("X01", "-", "NOTHING TO PAY"))

    # register order, check numbers
    rows.sort(key=lambda r: (r["e"]["dept"], r["e"]["name"].upper(), r["e"]["id"]))
    seq = FIRST_CHECK
    for r in records(os.path.join(indir, "control.ctl")):
        m = re.fullmatch(r"NEXT_CHECK=([0-9]{1,9})", r.strip())
        if m:
            seq = int(m.group(1))
    for r in rows:
        if r["net"] > 0:
            while CHECK_SKIP_THOUSANDS and seq % 1000 == 0:
                seq += 1
            if not CHECK_NUMBER_OVERFLOWS and seq > 999999:
                seq = 1
            r["check"] = "%06d" % seq
            seq += 1

    # register
    reg = []
    page = 0
    hdr = "%-8s %-24s %7s %7s %10s %9s %9s %9s %9s %9s %10s %6s" % (
        "EMP", "NAME", "REG", "OT", "GROSS", "FED", "SS", "MED", "STATE", "DED", "NET", "CHECK")
    tot_all = [0.0] * 7
    depts = []
    for r in rows:
        if not depts or depts[-1][0] != r["e"]["dept"]:
            depts.append((r["e"]["dept"], []))
        depts[-1][1].append(r)
    def heading(dept, cont):
        reg.append(("\f" if page > 1 else "") + "PAYRUN PAYROLL REGISTER  PERIOD ENDING %s  PAY DATE %s  PAGE %d"
                   % (ymd(period_end), ymd(pdate), page))
        reg.append("DEPT " + dept + (" CONTINUED" if cont else ""))
        reg.append(hdr)

    for dept, drows in depts:
        page += 1
        heading(dept, False)
        tot = [0.0] * 7
        for i_row, r in enumerate(drows):
            if REGISTER_PAGE_LINES and i_row > 0 and i_row % REGISTER_PAGE_LINES == 0:
                page += 1
                heading(dept, True)
            reg.append("%-8s %-24s %7.2f %7.2f %10.2f %9.2f %9.2f %9.2f %9.2f %9.2f %10.2f %6s" % (
                r["e"]["id"], r["e"]["name"][:24], r["reg"], r["ot"], r["gross"], r["fed"], r["ss"],
                r["med"], r["st"], r["ded"], r["net"], r["check"]))
            for i, k in enumerate(("gross", "fed", "ss", "med", "st", "ded", "net")):
                tot[i] += r[k]
        reg.append("%-8s %-24s %7s %7s %10.2f %9.2f %9.2f %9.2f %9.2f %9.2f %10.2f" % (
            "", "TOTAL " + dept, "", "", *tot))
        tot_all = [a + b for a, b in zip(tot_all, tot)]
    reg.append("%-8s %-24s %7s %7s %10.2f %9.2f %9.2f %9.2f %9.2f %9.2f %10.2f" % (
        "", "GRAND TOTAL", "", "", *tot_all))
    reg.append("EMPLOYEES %d  CHECKS %d" % (len(rows), sum(1 for r in rows if r["check"])))
    write(os.path.join(outdir, "register.rpt"), reg)

    # checks
    chk = []
    for r in rows:
        if not r["check"]:
            continue
        nm = r["e"]["name"].upper().encode(ENC, ERR)
        nm = nm[:24] if NAME_TRUNCATE_BYTES_ON_CHECK else r["e"]["name"].upper()[:24].encode(ENC, ERR)
        amt = ("%.2f" % r["net"]).rjust(10, "*")
        words = amount_words(r["net"])[:60].ljust(60)
        chk.append(r["check"].encode() + ("%-8s" % r["e"]["id"]).encode(ENC, ERR) + nm + b" " * (24 - len(nm))
                   + amt.encode() + ymd(pdate).encode() + words.encode())
    write_bytes(os.path.join(outdir, "checks.dat"), chk)

    # year to date carried into the next run
    paid = {r["e"]["id"]: r for r in rows}
    out_ytd = []
    for eid in sorted(set(ytd) | set(paid)):
        y = ytd.get(eid, dict(gross=0.0, ss=0.0, med=0.0, fed=0.0, st=0.0, ded={}))
        r = paid.get(eid)
        g, s, m, fd, st = y["gross"], y["ss"], y["med"], y["fed"], y["st"]
        dmap = dict(y["ded"])
        if r:
            g += r["gross"]; s += r["ss_w"]; m += r["gross"]; fd += r["fed"]; st += r["st"]
            for k, v in r["taken"].items():
                dmap[k] = dmap.get(k, 0.0) + v
        dtext = ";".join("%s=%.2f" % (k, dmap[k]) for k in sorted(dmap))
        out_ytd.append("%s|%d|%.2f|%.2f|%.2f|%.2f|%.2f|%s" % (eid, year, g, s, m, fd, st, dtext))
    write(os.path.join(outdir, "ytd.dat"), out_ytd)

    # general ledger, cents, one block per department
    gl = []
    n = 0
    for dept, drows in depts:
        sums = {k: sum(r[k] for r in drows) for k in ("gross", "fed", "ss", "med", "st", "ded", "net")}
        for acct, dc, k in (("5000", "D", "gross"), ("2100", "C", "fed"), ("2110", "C", "ss"),
                            ("2120", "C", "med"), ("2130", "C", "st"), ("2200", "C", "ded"), ("1000", "C", "net")):
            if cents(sums[k]) != 0:
                n += 1
                gl.append("%05d|%s|%s|%s|%s|%d" % (n, ymd(pdate), dept, acct, dc, cents(sums[k])))
    write(os.path.join(outdir, "gl.dat"), gl)

    # exceptions, by code then key
    exc_sorted = sorted(exc, key=lambda x: (x[0], x[1], x[2]))
    write(os.path.join(outdir, "exceptions.rpt"),
          ["%s %-8s %s" % x for x in exc_sorted] + ["%d EXCEPTIONS" % len(exc_sorted)])

    write(os.path.join(outdir, "control.ctl"), ["NEXT_CHECK=%d" % seq])
    return 4 if not rows else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
