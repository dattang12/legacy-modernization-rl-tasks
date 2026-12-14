#!/usr/bin/env python3
"""Input generator for PAYRUN.

usage: gen.py <outdir> <seed> [feature ...]

With no features the data is clean. Each feature switches on one family of
inputs that exercises a behaviour. "all" switches on a random subset.
This file never ships inside a task image.
"""
import datetime
import os
import random
import sys

FEATURES = [
    "overtime",       # weekly hours over 40, split unevenly between the two halves of the period
    "rounding",       # rates and hours whose products land on half cents
    "salaried",       # salaried staff, annual pay that does not divide evenly by 26
    "leave",          # status L with sick and vacation hours
    "terminated",     # terminated staff, before and inside the period
    "hires",          # hires after the period end
    "bad_cards",      # unknown employees, bad codes, out of period dates, bad hours, short rows
    "exempt_ot",      # OT hours for salaried staff
    "pay_type_case",  # pay type in lower case
    "deductions",     # pre and post tax deductions with annual limits and shortfalls
    "ytd_caps",       # year to date near the Social Security base and additional Medicare threshold
    "year_end",       # period ends late December so the pay date falls in the new year
    "holiday_pay",    # pay date lands on a weekend or holiday
    "checks",         # control file near a multiple of 1000, large and small nets, words edge cases
    "names",          # non-ASCII and long names, mixed case
    "duplicates",     # repeated employee rows
    "bad_employees",  # employee rows with the wrong field count or a bad rate
    "states",         # states with and without a state rate
    "big",            # a large department (register page breaks) and many checks
    "check_overflow", # control file just under 999999 so check numbers run past six digits
    "tax_edge",       # salaried and hourly pay whose taxable wages end in .49 / .50 / .51
]
RARE = ["nothing_to_pay"]

FIRST = ["ANA", "BEN", "CHLOE", "DMITRI", "ELENA", "FARID", "GRACE", "HIRO", "IVY", "JONAS", "KEMAL", "LENA"]
LAST = ["SMITH", "GARCIA", "OKAFOR", "NGUYEN", "MULLER", "ROSSI", "KOWALSKI", "TANAKA", "SILVA", "BROWN"]
ODD = ["Müller, Jürgen", "Ødegård, Åse", "Nuñez-Castañeda, María José", "O'Brien, Siobhán",
       "Van der Westhuizen-Brown, Alexandra", "Łukasiewicz, Zbigniew", "smith, john", "De La Cruz, Ana"]
DEPTS = ["OPS", "FIN", "ENG", "SALES", "HR"]
STATES = ["CA", "NY", "IL", "PA", "MA", "GA", "TX", "FL", "WA", "NV", "NH", "OR"]


def main():
    outdir, seed = sys.argv[1], int(sys.argv[2])
    feats = set(sys.argv[3:])
    rnd = random.Random(seed)
    if "all" in feats:
        feats.discard("all")
        feats |= {f for f in FEATURES if rnd.random() < 0.45}
    on = lambda f: f in feats
    os.makedirs(outdir, exist_ok=True)

    # period end: a Saturday in 2024-2025, so pay dates land on Fridays unless moved
    base = datetime.date(2024, 1, 6) + datetime.timedelta(weeks=rnd.randrange(0, 100))
    if on("year_end"):
        base = rnd.choice([datetime.date(2024, 12, 28), datetime.date(2024, 12, 21), datetime.date(2025, 12, 27)])
    if on("holiday_pay"):
        base = rnd.choice([datetime.date(2024, 7, 6) - datetime.timedelta(days=8), datetime.date(2024, 11, 22),
                           datetime.date(2025, 5, 31) - datetime.timedelta(days=8), datetime.date(2024, 3, 23),
                           datetime.date(2025, 1, 14), datetime.date(2024, 8, 27)])
    period_end = base
    start = period_end - datetime.timedelta(days=13)
    ymd = lambda d: d.strftime("%Y%m%d")

    n = rnd.randint(4, 12)
    if on("big"):
        n = rnd.randint(30, 140)
    emps = []
    for i in range(n):
        eid = "E%04d" % rnd.randint(1000, 9999)
        if any(e[0] == eid for e in emps):
            continue
        name = "%s, %s" % (rnd.choice(LAST), rnd.choice(FIRST))
        if on("names") and rnd.random() < 0.5:
            name = rnd.choice(ODD)
        dept = rnd.choice(DEPTS)
        if on("big") and rnd.random() < 0.7:
            dept = "OPS"
        ptype = "H" if rnd.random() < 0.6 else "S"
        if on("pay_type_case") and rnd.random() < 0.3:
            ptype = ptype.lower()
        if ptype.upper() == "H":
            rate = "%.2f" % rnd.uniform(15, 65)
            if on("rounding") and rnd.random() < 0.6:
                rate = rnd.choice(["18.25", "22.15", "17.35", "31.45", "19.99", "26.75", "16.05"])
        else:
            rate = "%.2f" % rnd.choice([52000, 61500, 78250, 95000, 120000, 143333.33])
            if on("salaried"):
                rate = rnd.choice(["50000.00", "65001.00", "77777.77", "100000", "48500.50", "250000.00"])
            if on("tax_edge") and rnd.random() < 0.6:
                rate = rnd.choice(["52013.00", "65012.74", "78000.26", "91013.00", "59800.13"])
        status = "A"
        term = ""
        hire = ymd(period_end - datetime.timedelta(days=rnd.randint(100, 3000)))
        if on("leave") and rnd.random() < 0.25:
            status = "L"
        if on("terminated") and rnd.random() < 0.25:
            status = "T"
            term = ymd(start + datetime.timedelta(days=rnd.choice([-20, -1, 0, 5, 13])))
        if on("hires") and rnd.random() < 0.2:
            hire = ymd(period_end + datetime.timedelta(days=rnd.choice([1, 3, 10])))
        filing = rnd.choice(["S", "M", "H"])
        allow = rnd.choice(["0", "1", "2", "3", ""])
        state = rnd.choice(STATES[:6]) if not on("states") else rnd.choice(STATES)
        emps.append([eid, name, dept, ptype, rate, status, filing, allow, state, hire, term])

    rows = ["# emp_id|name|dept|pay_type|rate|status|filing|allowances|state|hire_date|term_date"]
    for e in emps:
        rows.append("|".join(e))
    if on("duplicates") and emps:
        e = list(rnd.choice(emps))
        e[4] = "%.2f" % (float(e[4]) * 1.05)
        rows.append("|".join(e))
    if on("bad_employees"):
        rows.append("E%04d|SHORT, ROW|OPS|H|20.00|A" % rnd.randint(1000, 9999))
        rows.append("E%04d|BAD, RATE|OPS|H|twenty|A|S|0|CA|20200101|" % rnd.randint(1000, 9999))
    if "nothing_to_pay" in feats:
        rows = ["# nobody"]

    cards = ["# emp_id|work_date|code|hours"]
    for e in emps:
        if e[3].upper() != "H" and rnd.random() < 0.7 and not (on("leave") and e[5] == "L"):
            continue
        for d in range(14):
            day = start + datetime.timedelta(days=d)
            if day.isoweekday() >= 6 and rnd.random() < 0.8:
                continue
            hrs = rnd.choice(["8", "8", "8.00", "7.5", "8.25", "6"])
            if on("overtime") and rnd.random() < 0.5:
                hrs = rnd.choice(["10", "11.5", "12", "9.75"])
            if on("rounding") and rnd.random() < 0.3:
                hrs = rnd.choice(["7.75", "8.33", "6.125", "0.5"])
            code = "REG"
            if e[5] == "L":
                code = rnd.choice(["SICK", "VAC"])
            elif rnd.random() < 0.05:
                code = rnd.choice(["SICK", "VAC", "HOL"])
            cards.append("%s|%s|%s|%s" % (e[0], ymd(day), code, hrs))
        if e[3].upper() == "H" and rnd.random() < 0.2:
            cards.append("%s|%s|OT|%s" % (e[0], ymd(start + datetime.timedelta(days=rnd.randint(0, 13))),
                                          rnd.choice(["2", "1.5", "3.25"])))
        if on("exempt_ot") and e[3].upper() != "H":
            cards.append("%s|%s|OT|4" % (e[0], ymd(start + datetime.timedelta(days=3))))
    if on("bad_cards") and emps:
        e = rnd.choice(emps)
        cards.append("E0000|%s|REG|8" % ymd(start))
        cards.append("%s|%s|reg|8" % (e[0], ymd(start + datetime.timedelta(days=1))))
        cards.append("%s|%s|OVT|2" % (e[0], ymd(start + datetime.timedelta(days=2))))
        cards.append("%s|%s|REG|8" % (e[0], ymd(start - datetime.timedelta(days=1))))
        cards.append("%s|%s|REG|8" % (e[0], ymd(period_end + datetime.timedelta(days=1))))
        cards.append("%s|2024-01-01|REG|8" % e[0])
        cards.append("%s|%s|REG|eight" % (e[0], ymd(start)))
        cards.append("%s|%s|REG|-2" % (e[0], ymd(start + datetime.timedelta(days=4))))
        cards.append("%s|%s" % (e[0], ymd(start)))
    head, body = cards[0], cards[1:]
    rnd.shuffle(body)
    cards = [head] + body

    deds = []
    if on("deductions") or rnd.random() < 0.4:
        deds.append("# emp_id|code|kind|value|annual_limit|pretax")
        for e in emps:
            if rnd.random() < 0.6:
                deds.append("%s|401K|PCT|%s|%s|Y" % (e[0], rnd.choice(["5", "6", "10", "15"]),
                                                    rnd.choice(["23000", "23500", ""])))
            if rnd.random() < 0.4:
                deds.append("%s|HEALTH|AMT|%s||Y" % (e[0], rnd.choice(["85.00", "142.50", "60"])))
            if on("deductions") and rnd.random() < 0.3:
                deds.append("%s|GARN|AMT|%s|%s|N" % (e[0], rnd.choice(["250.00", "4000.00", "75"]),
                                                    rnd.choice(["", "1000", "300"])))
            if on("deductions") and rnd.random() < 0.3:
                deds.append("%s|UNION|PCT|1.5||N" % e[0])

    ytd = []
    pay_year = (period_end + datetime.timedelta(days=6)).year
    if on("ytd_caps") or on("year_end") or rnd.random() < 0.5:
        for e in emps:
            if rnd.random() < 0.8:
                g = rnd.uniform(1000, 90000)
                ss = g
                if on("ytd_caps") and rnd.random() < 0.5:
                    ss = rnd.choice([168000.0, 168500.0, 176000.0, 175900.0, 199000.0])
                    g = max(g, ss)
                med = g
                if on("ytd_caps") and rnd.random() < 0.4:
                    med = rnd.choice([199500.0, 200000.0, 210000.0])
                yr = pay_year if not (on("year_end") and rnd.random() < 0.7) else period_end.year
                dtext = ""
                if rnd.random() < 0.5:
                    dtext = "401K=%.2f;HEALTH=%.2f" % (rnd.choice([22900.0, 23400.0, rnd.uniform(0, 20000)]),
                                                       rnd.uniform(0, 3000))
                ytd.append("%s|%d|%.2f|%.2f|%.2f|%.2f|%.2f|%s" % (e[0], yr, g, ss, med, g * 0.12, g * 0.04, dtext))

    ctl = None
    if on("checks") or rnd.random() < 0.6:
        ctl = "NEXT_CHECK=%d" % rnd.choice([100001, 100995, 101998, 109999, 123456, 199997])
    if on("check_overflow"):
        ctl = "NEXT_CHECK=%d" % rnd.choice([999990, 999995, 999998, 999999, 999985])

    def put(name, lines):
        with open(os.path.join(outdir, name), "wb") as fh:
            fh.write(("\n".join(lines) + "\n").encode("utf-8"))

    put("employees.tab", rows)
    put("timecards.dat", cards)
    if deds:
        put("deductions.tab", deds)
    if ytd:
        put("ytd.dat", ytd)
    if ctl:
        put("control.ctl", [ctl])
    with open(os.path.join(outdir, ".period_end"), "w", newline="\n") as fh:
        fh.write(ymd(period_end) + "\n")


if __name__ == "__main__":
    main()
