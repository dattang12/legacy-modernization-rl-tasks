#!/usr/bin/env python3
"""Input generator for the NIGHTSETL settlement pipeline.

usage: gen.py <outdir> <seed> [feature ...]

With no features the data is clean and uniform (what a naive random test would
produce). Each feature switches on one family of boundary inputs. The feature
"all" switches on a random subset. This file never ships inside a task image.
"""
import datetime
import os
import random
import sys

FEATURES = [
    "dirty_amount",      # +7.00 .50 1,234.50 12.345 1e2 5. "12.5 " 12.50USD
    "odd_type",          # lower case, padded, truncated codes (REF, CHB, ALE), empty
    "numeric_ids",       # 007731 vs 7731, 1E3 vs 1000
    "substring_holds",   # holds list entry that contains another merchant id; commented ids
    "month_edge",        # run date on day 1-3 with items dated in the previous month
    "cutoff_edge",       # items stamped at and around the cutoff
    "seq_octal",         # control file with leading zeros, 8/9 digits, 9999, missing line
    "nonascii_name",     # accented and long merchant names
    "plan_gaps",         # empty or missing min/max fee, scheme specific rows, unknown plan
    "fx_paths",          # inverse only, via base, missing rate, zero decimal currencies
    "balance_edge",      # orphan, other currency, negative, 29-31 days, below minimum
    "chargebacks",       # chargebacks, same-run reversals, reversal without chargeback
    "dups",              # repeated txn ids, same id with different type
    "malformed",         # wrong field count, blank, comment, CRLF, bad ts, unknown merchant
    "float_ties",        # amounts whose fee or reserve lands on a half cent
    "cancel",            # sales and refunds that net to zero for a merchant
    "big",               # many merchants (page breaks) and large amounts
    "suspended_closed",  # status S and C merchants with activity
    "no_newline",        # last line of some files has no terminator
    "recon_edge",        # terminal totals with odd formatting, gaps, extras, duplicates
    "reserve_book",      # reserve ledger rows around the release age, other currency, future dated
    "dispute_book",      # open disputes around the expiry age, reversals today, ids with ':'
    "vat",               # VAT table with gaps, lower case codes, fractional rates
    "month_end",         # run on or near the last business day of a month; month to date fees
    "alerts",            # repeated amounts on one terminal, refund-only merchants, high value bursts
]
RARE = ["empty_merchants", "empty_fx", "reject_limit", "empty_txn", "empty_terms"]

SCHEMES = ["VISA", "MC", "AMEX", "DISC"]
CCYS = ["USD", "EUR", "GBP", "JPY", "CAD", "KRW"]


def main():
    outdir, seed = sys.argv[1], int(sys.argv[2])
    feats = set(sys.argv[3:])
    rnd = random.Random(seed)
    if "all" in feats:
        feats.discard("all")
        feats |= {f for f in FEATURES if rnd.random() < 0.45}
    on = lambda f: f in feats
    os.makedirs(outdir, exist_ok=True)

    # ---- run date
    base = datetime.date(2024, 1, 2) + datetime.timedelta(days=rnd.randrange(0, 700))
    if on("month_edge"):
        y, m = rnd.choice([(2024, 3), (2024, 5), (2024, 12), (2025, 1), (2025, 3), (2025, 7)])
        base = datetime.date(y, m, rnd.choice([1, 1, 2, 3]))
    if on("month_end"):
        y, m = rnd.choice([(2024, 2), (2024, 3), (2024, 5), (2024, 8), (2024, 11), (2025, 1),
                           (2025, 4), (2025, 5), (2025, 8), (2025, 10), (2024, 12), (2025, 6)])
        nxt = datetime.date(y + (m == 12), m % 12 + 1, 1)
        base = nxt - datetime.timedelta(days=rnd.choice([1, 1, 2, 3, 4]))
    rundate = base.strftime("%Y%m%d")
    prev = [(base - datetime.timedelta(days=i)).strftime("%Y%m%d") for i in range(1, 6)]

    # ---- merchants
    nmer = rnd.randint(3, 9)
    if on("big"):
        nmer = rnd.randint(42, 95)
    ids = []
    while len(ids) < nmer:
        c = "M%d" % rnd.randint(1000, 9999)
        if c not in ids:
            ids.append(c)
    if on("numeric_ids"):
        n = rnd.randint(1000, 99999)
        extra = ["00%d" % n, "%d" % n, "1E3", "1000", "%d" % rnd.randint(10, 99999), "0%d" % rnd.randint(100, 999)]
        ids = extra[: rnd.randint(2, 6)] + ids
    if on("substring_holds"):
        b = "M%d" % rnd.randint(100, 999)
        ids = [b, b + "%d" % rnd.randint(0, 9), b + "%d" % rnd.randint(10, 99)] + ids
    ids = list(dict.fromkeys(ids))
    rnd.shuffle(ids)

    names = ["Blue Harbor Coffee", "Northside Hardware", "Lakeview Books", "Orbit Games", "Sakura Imports",
             "Pine Street Deli", "Atlas Cycles", "Harbor Lights Marina", "Quill Stationers", "Red Oak Tavern"]
    odd_names = ["Café Zürich Gastronomie GmbH", "Søren & Døtre Bageri ApS Kbh", "Crème Brûlée Patisserie",
                 "Northside Hardware Supply Company Ltd", "Ångström Optik", "Exactly Twenty Chars!",
                 "Mañana Tortillería y Antojitos"]
    plans_avail = ["STD", "GOLD"]
    merch = []
    for mid in ids:
        name = rnd.choice(names) + " %d" % rnd.randint(1, 99)
        if on("nonascii_name") and rnd.random() < 0.5:
            name = rnd.choice(odd_names)
        plan = rnd.choice(plans_avail)
        if on("plan_gaps") and rnd.random() < 0.25:
            plan = rnd.choice(["PLAT", "", "GOLD"])
        ccy = rnd.choice(["USD", "USD", "USD", "EUR"])
        if on("fx_paths"):
            ccy = rnd.choice(["USD", "EUR", "GBP", "JPY", "KRW", "CAD"])
        res = rnd.choice(["0", "0", "5", "10"])
        if on("float_ties") or on("balance_edge"):
            res = rnd.choice(["0", "2.5", "7.5", "10", "12.5", "", "3"])
        status = "A"
        if on("suspended_closed"):
            status = rnd.choice(["A", "A", "A", "S", "C"])
        minp = rnd.choice(["0", "10", "25.00"])
        if on("balance_edge"):
            minp = rnd.choice(["0", "", "25.00", "50", "100", "9", "1000"])
        merch.append([mid, name, "%d" % rnd.randint(5000, 5999), plan, ccy, res, status, minp])

    # ---- plans
    plans = [
        "STD|*|SALE|2.5|0.10|0.25|",
        "STD|*|REFUND|2.5|0|0|",
        "STD|*|CHBK|0|15.00|0|",
        "GOLD|*|SALE|1.75|0.05|0.10|50",
        "GOLD|*|REFUND|1.75|0|0|",
        "GOLD|*|CHBK|0|12.50|0|",
    ]
    if on("plan_gaps"):
        plans = [
            "# plan|scheme|type|pct|fixed|min_fee|max_fee",
            "STD|*|SALE|%s|0.10|0.25|" % rnd.choice(["2.5", "2.9", "2.75"]),
            "STD|AMEX|SALE|3.5|0.10|0.25|%s" % rnd.choice(["", "40", "5"]),
            "STD|*|REFUND|2.5|0|%s|" % rnd.choice(["", "0", "0.10"]),
            "STD|*|CHBK|0|15.00",
            "GOLD|*|SALE|1.75|0.05|%s|%s" % (rnd.choice(["", "0.10"]), rnd.choice(["50", "", "2.00"])),
            "GOLD|mc|sale|1.5|0.05|0.10",
            "GOLD|*|REFUND|1.75|0||",
            "GOLD|*|CHBK|0|12.50|0|",
            "STD|*|ADJ|0|0|%s|" % rnd.choice(["0.05", "", "0"]),
        ]
        if rnd.random() < 0.5:
            plans.append("STD|*|SALE|2.6|0.10|0.25|")

    # ---- fx
    fx = ["EUR|USD|1.0850", "USD|EUR|0.9217", "GBP|USD|1.2710", "USD|GBP|0.7868",
          "USD|JPY|149.35", "JPY|USD|0.006696", "CAD|USD|0.7412", "USD|CAD|1.3492",
          "USD|KRW|1331.5", "KRW|USD|0.000751"]
    if on("fx_paths"):
        fx = ["# from|to|rate"]
        for a in ["EUR", "GBP", "JPY", "CAD", "KRW"]:
            r = {"EUR": 1.085, "GBP": 1.271, "JPY": 0.006696, "CAD": 0.7412, "KRW": 0.000751}[a]
            mode = rnd.choice(["both", "to_usd", "from_usd", "none", "to_usd"])
            if mode in ("both", "to_usd"):
                fx.append("%s|USD|%s" % (a, repr(round(r * rnd.uniform(0.97, 1.03), 6))))
            if mode in ("both", "from_usd"):
                fx.append("USD|%s|%s" % (a, repr(round(1 / r * rnd.uniform(0.97, 1.03), 4))))
        if rnd.random() < 0.4:
            fx.append("eur|gbp|0.8533")
        if rnd.random() < 0.3:
            fx.append("EUR|USD|1.0900")

    # ---- balances
    bal = []
    for m in merch:
        if rnd.random() < 0.3:
            bal.append("%s|%s|%.2f|%d" % (m[0], m[4], rnd.uniform(1, 80), rnd.randint(1, 5)))
    if on("balance_edge"):
        bal = []
        for m in merch:
            if rnd.random() < 0.6:
                ccy = m[4] if rnd.random() < 0.8 else rnd.choice(CCYS)
                amt = rnd.choice([rnd.uniform(-60, 120), rnd.uniform(0.01, 12), 25.0, 50.0, 0.0, 9.0])
                bal.append("%s|%s|%.2f|%d" % (m[0], ccy, amt, rnd.choice([1, 2, 5, 28, 29, 30, 31, 45])))
        for _ in range(rnd.randint(1, 3)):
            bal.append("X%d|USD|%.2f|%d" % (rnd.randint(100, 999), rnd.uniform(-5, 30), rnd.randint(1, 40)))
        if rnd.random() < 0.3 and bal:
            bal.append(bal[0].rsplit("|", 2)[0] + "|%.2f|3" % rnd.uniform(1, 99))
        rnd.shuffle(bal)

    # ---- holds
    holds = []
    if rnd.random() < 0.4:
        holds.append(rnd.choice(merch)[0])
    if on("substring_holds"):
        holds = ["# holds - one merchant per line"]
        longest = sorted(ids, key=len)[-1]
        holds.append(longest)
        holds.append("# %s released" % rnd.choice(ids))
        if rnd.random() < 0.5:
            holds.append(rnd.choice(ids) + "  ")

    # ---- control file
    ctl = "LAST_SEQ=%d\n" % rnd.randint(1, 800)
    if on("seq_octal"):
        ctl = rnd.choice(["LAST_SEQ=%04d\n" % rnd.randint(0, 7), "LAST_SEQ=%04d\n" % rnd.randint(8, 9),
                          "LAST_SEQ=%04d\n" % rnd.randint(10, 999), "LAST_SEQ=%04d\n" % rnd.randint(1000, 9998),
                          "LAST_SEQ=9999\n", "RUN=1\n", None, "LAST_SEQ=0012\nLAST_SEQ=0044\n",
                          "LAST_SEQ=%04d\n" % rnd.choice([17, 77, 100, 777, 18, 89])])

    # ---- transactions
    active = [m for m in merch]
    ntx = rnd.randint(15, 60)
    if on("big"):
        ntx = rnd.randint(150, 400)
    lines = []
    seq = 0
    used = []
    terms = {}

    def ts(day=None, hh=None):
        day = day or rundate
        h = rnd.randint(6, 21) if hh is None else hh
        return "%s%02d%02d%02d" % (day, h, rnd.randint(0, 59), rnd.randint(0, 59))

    def amount():
        a = rnd.choice([rnd.uniform(1, 80), rnd.uniform(1, 80), rnd.uniform(80, 900), rnd.uniform(0.01, 3)])
        if on("big") and rnd.random() < 0.2:
            a = rnd.uniform(4000, 250000)
        s = "%.2f" % a
        if on("float_ties") and rnd.random() < 0.5:
            s = rnd.choice(["10.20", "0.20", "1.00", "19.99", "4.20", "8.60", "33.33", "0.60", "2.20", "100.20",
                            "1.15", "2.675", "1.005", "0.125", "7.80", "9.40", "5000", "5000.00", "4999.99"])
        if on("dirty_amount") and rnd.random() < 0.3:
            s = rnd.choice(["+7.00", ".50", "1,234.50", "12.345", "1e2", "5.", "12.5 ", " 3.10", "12.50USD",
                            "9", "0.00", "0", "-4.00", "007.50", "1.5e1", "abc", "", "$5.00", "9,000.00",
                            "50000", "6000.00", "499.999", "--5", "+0.5"])
        return s

    def add(mid, typ, amt, when=None, ccy=None, tid=None, sch=None, flags="", term=None):
        nonlocal seq
        seq += 1
        tid = tid or "T%05d" % rnd.randint(1, 99999)
        used.append((tid, mid, typ, amt))
        m = next((x for x in merch if x[0] == mid), None)
        c = ccy or (m[4] if m and not on("fx_paths") else rnd.choice(CCYS if on("fx_paths") else ["USD", "EUR"]))
        if not on("fx_paths") and m:
            c = m[4] if rnd.random() < 0.85 else rnd.choice(["USD", "EUR", "GBP"])
        term = term or "T%02d" % rnd.randint(1, 9)
        terms.setdefault((mid, term), []).append((typ, amt))
        lines.append("%06d|%s|%s|%s|%s|%s|%s|%s|%s|A%04d|%s" % (
            seq, tid, mid, term, when or ts(), typ, amt, c, sch or rnd.choice(SCHEMES),
            rnd.randint(0, 9999), flags))

    for _ in range(ntx):
        m = rnd.choice(active)
        r = rnd.random()
        typ = "SALE" if r < 0.8 else ("REFUND" if r < 0.93 else "ADJ")
        amt = amount()
        if typ == "ADJ":
            amt = rnd.choice(["-", ""]) + "%.2f" % rnd.uniform(0.5, 40)
        when = None
        if rnd.random() < 0.1:
            when = ts(prev[0])
        if on("month_edge") and rnd.random() < 0.35:
            when = ts(rnd.choice(prev[:4]))
        if on("cutoff_edge") and rnd.random() < 0.35:
            hh, mm, ss = rnd.choice([(21, 59, 59), (22, 0, 0), (22, 0, 1), (23, 59, 59), (21, 59, 58), (22, 30, 0)])
            when = "%s%02d%02d%02d" % (rnd.choice([rundate, rundate, prev[0]]), hh, mm, ss)
        if on("odd_type") and rnd.random() < 0.25:
            typ = rnd.choice(["sale", "Sale", " SALE ", "REF", "CHB", "ALE", "", "REFUNDS", "refund", "SAL", "E R",
                              "ADJ ", "VOID", "S", "CHBR"])
        flags = rnd.choice(["", "", "", "R", "H", "X"]) if rnd.random() < 0.2 else ""
        add(m[0], typ, amt, when=when, flags=flags)

    if on("chargebacks"):
        for _ in range(rnd.randint(2, 6)):
            m = rnd.choice(active)
            tid = "C%05d" % rnd.randint(1, 99999)
            if rnd.random() < 0.25:
                tid = "C%d:%d" % (rnd.randint(1, 999), rnd.randint(1, 99))
            a = "%.2f" % rnd.uniform(5, 200)
            mode = rnd.choice(["cb", "cb", "both", "rv", "both_other"])
            if mode in ("cb", "both", "both_other"):
                add(m[0], "CHBK", a, tid=tid)
            if mode in ("rv", "both"):
                add(m[0], "CHBR", a, tid=tid)
            if mode == "both_other":
                add(rnd.choice(active)[0], "CHBR", a, tid=tid)

    if on("dups") and used:
        for _ in range(rnd.randint(2, 6)):
            tid, mid, typ, amt = rnd.choice(used)
            mode = rnd.choice(["same", "othertype", "othermerchant"])
            if mode == "same":
                add(mid, typ, amt, tid=tid)
            elif mode == "othertype":
                add(mid, "REFUND" if typ == "SALE" else "SALE", amt, tid=tid)
            else:
                add(rnd.choice(active)[0], typ, amt, tid=tid)

    if on("cancel"):
        for _ in range(rnd.randint(1, 3)):
            m = rnd.choice(active)
            parts = rnd.choice([["0.10", "0.20"], ["0.70", "0.10"], ["1.10", "2.20"], ["33.33", "33.33", "33.34"],
                                ["0.30", "0.60"], ["19.99", "5.01"]])
            total = "%.2f" % sum(float(p) for p in parts)
            order = rnd.random() < 0.5
            day_ts = ts(hh=rnd.randint(6, 9))
            if order:
                add(m[0], "REFUND", total, when=day_ts, sch="VISA")
            for p in parts:
                add(m[0], "SALE", p, sch="VISA")
            if not order:
                add(m[0], "REFUND", total, when=ts(hh=21), sch="VISA")

    if on("malformed"):
        extra = []
        for _ in range(rnd.randint(3, 9)):
            kind = rnd.choice(["short", "long", "blank", "comment", "crlf", "badts", "unknown", "future", "longid",
                               "emptyid", "badccy", "spaces", "lowermid", "stale"])
            m = rnd.choice(active)[0]
            good = "%06d|T%05d|%s|T01|%s|SALE|%.2f|USD|VISA|A1|" % (900000 + len(extra), rnd.randint(1, 99999), m, ts(),
                                                                 rnd.uniform(1, 50))
            f = good.split("|")
            if kind == "short":
                extra.append("|".join(f[:rnd.randint(1, 10)]))
            elif kind == "long":
                extra.append(good + "|extra")
            elif kind == "blank":
                extra.append(rnd.choice(["", "   ", "\t"]))
            elif kind == "comment":
                extra.append("# " + good)
            elif kind == "crlf":
                extra.append(good + "\r")
            elif kind == "badts":
                f[4] = rnd.choice(["2024031510", rundate + "12a000", rundate + "1200001", "", rundate + " 120000"])
                extra.append("|".join(f))
            elif kind == "unknown":
                f[2] = "M0000"
                extra.append("|".join(f))
            elif kind == "future":
                f[4] = (base + datetime.timedelta(days=rnd.randint(1, 3))).strftime("%Y%m%d") + "101010"
                extra.append("|".join(f))
            elif kind == "longid":
                f[1] = "T" * rnd.choice([16, 17, 20])
                extra.append("|".join(f))
            elif kind == "emptyid":
                f[1] = rnd.choice(["", "  "])
                extra.append("|".join(f))
            elif kind == "badccy":
                f[7] = rnd.choice(["US", "USDX", "usd", "U$D", "", "eur", " USD"])
                extra.append("|".join(f))
            elif kind == "spaces":
                extra.append("|".join(" " + x + " " for x in f))
            elif kind == "lowermid":
                f[2] = m.lower()
                extra.append("|".join(f))
            elif kind == "stale":
                f[4] = (base - datetime.timedelta(days=rnd.randint(3, 6))).strftime("%Y%m%d") + "101010"
                extra.append("|".join(f))
        for e in extra:
            lines.insert(rnd.randint(0, len(lines)), e)

    # ---- risk alert patterns
    if on("alerts"):
        for _ in range(rnd.randint(1, 3)):
            m = rnd.choice(active)[0]
            a = rnd.choice(["10.00", "25.00", "99.99", "4.20", "1.00"])
            term = rnd.choice(["T%02d" % rnd.randint(1, 9), "T 1", "POS 7"])
            for _ in range(rnd.choice([2, 3, 3, 4, 5])):
                add(m, "SALE", a, term=term)
        busy = {l.split("|")[2] for l in lines if l.count("|") >= 2}
        quiet = [x for x in active if x[0] not in busy]
        for x in quiet[: rnd.randint(0, 2)]:
            for _ in range(rnd.randint(1, 2)):
                add(x[0], "REFUND", "%.2f" % rnd.uniform(1, 40))
        if rnd.random() < 0.6:
            m = rnd.choice(active)[0]
            for _ in range(rnd.choice([2, 3, 4])):
                add(m, "SALE", "%.2f" % rnd.uniform(5000.01, 20000))

    # ---- reserve ledger
    res_rows = []
    if on("reserve_book") or rnd.random() < 0.4:
        for m in merch:
            if rnd.random() < 0.5:
                for _ in range(rnd.randint(1, 3)):
                    if on("reserve_book"):
                        age = rnd.choice([1, 30, 60, 89, 90, 90, 91, 120, 400])
                    else:
                        age = rnd.randint(1, 150)
                    held = (base - datetime.timedelta(days=age)).strftime("%Y%m%d")
                    ccy = m[4] if rnd.random() < 0.9 else rnd.choice(CCYS)
                    amt = "%.2f" % rnd.uniform(0.5, 300)
                    if on("reserve_book") and rnd.random() < 0.2:
                        amt = rnd.choice(["12.5", "7", "0.00", "-3.10", "1234567.89"])
                    res_rows.append("%s|%s|%s|%s" % (m[0], ccy, amt, held))
        if on("reserve_book"):
            res_rows.append("# released by ops 2023-11-02")
            res_rows.append("X%d|USD|%.2f|%s" % (rnd.randint(100, 999), rnd.uniform(1, 50),
                                                  (base - datetime.timedelta(days=rnd.choice([10, 95]))).strftime("%Y%m%d")))
            if rnd.random() < 0.4:
                res_rows.append("%s|USD|5.00|%s" % (rnd.choice(merch)[0],
                                                    (base + datetime.timedelta(days=rnd.choice([1, 2, 40]))).strftime("%Y%m%d")))
            if rnd.random() < 0.3:
                res_rows.append("%s|USD|8.00|%s|extra" % (rnd.choice(merch)[0],
                                                          (base - datetime.timedelta(days=100)).strftime("%Y%m%d")))
        rnd.shuffle(res_rows)

    # ---- dispute book
    disp_rows = []
    if on("dispute_book") or rnd.random() < 0.3:
        for _ in range(rnd.randint(1, 6)):
            m = rnd.choice(merch)[0]
            age = rnd.choice([0, 5, 44, 45, 46, 60]) if on("dispute_book") else rnd.randint(0, 60)
            opened = (base - datetime.timedelta(days=age)).strftime("%Y%m%d")
            tid = "D%05d" % rnd.randint(1, 99999)
            if on("dispute_book") and rnd.random() < 0.3:
                tid = "D%d:%d" % (rnd.randint(1, 99), rnd.randint(1, 99))
            amt = rnd.choice(["%.2f" % rnd.uniform(5, 300), "%d" % rnd.randint(5, 300), "%.1f" % rnd.uniform(5, 300)])
            disp_rows.append("%s|%s|%s|%s|%s" % (m, tid, amt, opened, rnd.choice(["FRAUD", "NOTRECV", "DUP"])))
        if on("dispute_book"):
            disp_rows.insert(0, "# mid|txn|amount|opened|reason")
            for _ in range(rnd.randint(1, 3)):
                f = rnd.choice(disp_rows[1:]).split("|")
                add(f[0], "CHBR", f[2], tid=f[1])
            if rnd.random() < 0.3:
                disp_rows.append(disp_rows[1])

    # ---- VAT table
    vat_rows = None
    if on("vat") or rnd.random() < 0.7:
        vat_rows = ["# ccy|rate"] if on("vat") else []
        for c, r in [("USD", rnd.choice(["0", "8.25", "5"])), ("EUR", rnd.choice(["20", "19", "21"])),
                     ("GBP", "20"), ("CAD", "13"), ("JPY", "10"), ("KRW", "10")]:
            if on("vat"):
                if rnd.random() < 0.2:
                    continue
                if rnd.random() < 0.15:
                    c = c.lower()
                if rnd.random() < 0.2:
                    r = rnd.choice(["7.5", "8.25", "17.5", "5", "0"])
            vat_rows.append("%s|%s" % (c, r))

    # ---- month to date fees
    mtd_rows = None
    if on("month_end") or rnd.random() < 0.5:
        mtd_rows = []
        for m in merch:
            if rnd.random() < 0.6:
                if on("month_end"):
                    v = rnd.choice([rnd.uniform(0, 60), 24.99, 25.0, 0.0, rnd.uniform(20, 26)])
                else:
                    v = rnd.uniform(0, 80)
                mtd_rows.append("%s|%.2f" % (m[0], v))
        if on("month_end") and mtd_rows and rnd.random() < 0.5:
            mtd_rows.append(mtd_rows[0].split("|")[0] + "|%.2f" % rnd.uniform(1, 10))
        if on("month_end"):
            mtd_rows.append("Z%d|%.2f" % (rnd.randint(100, 999), rnd.uniform(1, 30)))

    # ---- terminal batch totals
    tot_rows = []
    for (mid, term), items in terms.items():
        vals = []
        for t, a in items:
            if t != "SALE":
                continue
            try:
                vals.append(float(a))
            except ValueError:
                pass
        if not vals:
            continue
        row_c = "%d" % len(vals)
        row_s = "%.2f" % sum(vals)
        if on("recon_edge"):
            r = rnd.random()
            if r < 0.15:
                row_c = "%02d" % len(vals)
            elif r < 0.30:
                row_s = row_s.rstrip("0").rstrip(".")
            elif r < 0.40:
                row_c = "%d" % (len(vals) + rnd.choice([-1, 1]))
            elif r < 0.50:
                row_s = "%.2f" % (sum(vals) + rnd.choice([0.01, -0.01, 1]))
            elif r < 0.60:
                continue
            elif r < 0.65:
                row_c += " "
        tot_rows.append("%s|%s|%s|%s" % (mid, term, row_c, row_s))
    if on("recon_edge"):
        tot_rows.insert(0, "# mid|terminal|count|total")
        tot_rows.append("%s|T77|0|0.00" % rnd.choice(active)[0])
        tot_rows.append("%s|T78|3|10.00" % rnd.choice(active)[0])
        tot_rows.append("%s|T7|%s|4.00" % (rnd.choice(active)[0], rnd.choice(["", "1", "00"])))
        if len(tot_rows) > 4 and rnd.random() < 0.5:
            tot_rows.append(tot_rows[1].rsplit("|", 1)[0] + "|1.00")
        if rnd.random() < 0.3:
            tot_rows.append("short|row")

    if "reject_limit" in feats:
        for i in range(rnd.choice([499, 500, 501, 520])):
            lines.append("junk line %d" % i)
    if "empty_txn" in feats:
        lines = []

    def put(name, rows, nl=True):
        data = "\n".join(rows)
        if rows and nl:
            data += "\n"
        with open(os.path.join(outdir, name), "wb") as fh:
            fh.write(data.encode("utf-8"))

    nonl = on("no_newline")
    mlines = ["# mid|name|mcc|plan|settle_ccy|reserve_pct|status|min_payout"] + ["|".join(m) for m in merch]
    put("merchants.tab", [] if "empty_merchants" in feats else mlines, nl=not (nonl and rnd.random() < 0.5))
    put("txn.dat", lines, nl=not (nonl and rnd.random() < 0.5))
    put("plans.tab", plans, nl=not (nonl and rnd.random() < 0.5))
    put("fx.tab", [] if "empty_fx" in feats else fx, nl=not (nonl and rnd.random() < 0.5))
    if bal or rnd.random() < 0.7:
        put("balances.dat", bal, nl=not (nonl and rnd.random() < 0.5))
    if holds or rnd.random() < 0.5:
        put("holds.lst", holds, nl=not (nonl and rnd.random() < 0.5))
    if "empty_terms" in feats:
        put("terminals.tot", [])
    elif on("recon_edge") or rnd.random() < 0.8:
        put("terminals.tot", tot_rows, nl=not (nonl and rnd.random() < 0.5))
    if res_rows:
        put("reserve.dat", res_rows, nl=not (nonl and rnd.random() < 0.5))
    # inputs of the staged stages that the task's job does not read are only
    # written when LEDGER_FULL is set (the 16-stage staging build)
    full = bool(os.environ.get("LEDGER_FULL"))
    if disp_rows and full:
        put("disputes.dat", disp_rows, nl=not (nonl and rnd.random() < 0.5))
    if vat_rows is not None and full:
        put("vat.tab", vat_rows, nl=not (nonl and rnd.random() < 0.5))
    if mtd_rows is not None and full:
        put("mtd.dat", mtd_rows, nl=not (nonl and rnd.random() < 0.5))
    if ctl is not None:
        with open(os.path.join(outdir, "control.ctl"), "w", newline="\n") as fh:
            fh.write(ctl)
    with open(os.path.join(outdir, ".rundate"), "w", newline="\n") as fh:
        fh.write(rundate + "\n")


if __name__ == "__main__":
    main()
