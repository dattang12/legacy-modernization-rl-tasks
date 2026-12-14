#!/usr/bin/env python3
"""Input generator for STOCKRUN.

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
    "cases",          # quantities in cases, including fractional cases that land on float edges
    "fractions",      # fractional quantities in eaches
    "unit_case",      # units in lower case
    "out_of_order",   # movements not in date order in the file
    "negative",       # shipments that take stock below zero, then receipts that refill it
    "transfers",      # transfers between locations, including from empty or negative stock
    "carried",        # opening stock with several cost layers, and negative opening stock
    "reorder_edge",   # available exactly at, just above and just below the reorder point
    "vendor_min",     # vendors whose order lands just under or over the minimum value
    "multiples",      # vendor order multiples and pack sizes that do not divide evenly
    "weekend_due",    # lead times that land on weekends
    "shrink",         # negative adjustments around the shrink threshold
    "bad_moves",      # unknown skus, bad dates, future and stale dates, bad types and quantities
    "statuses",       # discontinued and held items below their reorder point
    "skus",           # sku codes whose text order differs from their numeric order
    "open_pos",       # open purchase orders that change what is available
    "big",            # many items and locations (report pages) and one vendor with many reorders (long orders)
    "names",          # descriptions with non-ASCII text, some longer than 20 bytes
]
VENDORS = ["ACME", "NORDIC", "PACIFIC", "ZENITH", "BOLT"]
LOCS = ["A01", "A02", "B01", "DOCK"]
WORDS = ["BOLT", "NUT", "WASHER", "HINGE", "BRACKET", "CABLE", "GLOVE", "TAPE", "FILTER", "VALVE"]


def main():
    outdir, seed = sys.argv[1], int(sys.argv[2])
    feats = set(sys.argv[3:])
    rnd = random.Random(seed)
    if "all" in feats:
        feats.discard("all")
        feats |= {f for f in FEATURES if rnd.random() < 0.45}
    on = lambda f: f in feats
    os.makedirs(outdir, exist_ok=True)
    ymd = lambda d: d.strftime("%Y%m%d")

    run = datetime.date(2024, 1, 2) + datetime.timedelta(days=rnd.randrange(0, 700))
    if on("weekend_due") and run.isoweekday() < 5:
        run += datetime.timedelta(days=5 - run.isoweekday())

    n = rnd.randint(5, 14)
    if on("big"):
        n = rnd.randint(40, 160)
    skus = []
    while len(skus) < n:
        s = "SKU%d" % rnd.randint(1, 999) if on("skus") else "SKU%04d" % rnd.randint(1, 9999)
        if s not in skus:
            skus.append(s)
    if on("skus"):
        skus += [s for s in ("SKU9", "SKU10", "SKU100", "SKU09") if s not in skus][: rnd.randint(2, 4)]
    items = {}
    for s in skus:
        pack = rnd.choice([1, 6, 10, 12, 24, 3, 100])
        cost = rnd.choice(["%.2f" % rnd.uniform(0.2, 90), "%.4f" % rnd.uniform(0.01, 3), "12.5", "0.3333"])
        rop = rnd.randint(0, 200)
        roq = rnd.randint(1, 300)
        lead = rnd.choice([1, 2, 3, 5, 7, 10, 14])
        status = "A"
        if on("statuses") and rnd.random() < 0.3:
            status = rnd.choice(["D", "H"])
        vendor = rnd.choice(VENDORS)
        if on("big") and rnd.random() < 0.6:
            vendor, rop = "ACME", rnd.randint(150, 400)
        items[s] = dict(pack=pack, cost=cost, rop=rop, roq=roq, lead=lead, vendor=vendor, status=status)

    rows = ["# sku|description|uom|pack|unit_cost|reorder_point|reorder_qty|lead_days|vendor|status"]
    ODD = ["Écrou à oreilles", "Schraube Größe M8", "Ørsted kabel 3 m", "Válvula de presión", "Ñandú cinta azul",
           "Joint torique Ø12 mm"]
    for s, it in items.items():
        word = rnd.choice(WORDS)
        if on("names") and rnd.random() < 0.5:
            word = rnd.choice(ODD)
        rows.append("%s|%s %s|EA|%d|%s|%d|%d|%d|%s|%s" % (s, word, rnd.choice(["M6", "STEEL", "10MM", "XL", "BLUE"]),
                                                      it["pack"], it["cost"], it["rop"], it["roq"], it["lead"],
                                                      it["vendor"], it["status"]))

    onhand = []
    stocked = {}
    for s in skus:
        for loc in rnd.sample(LOCS, rnd.randint(0, 2)):
            layers = []
            for _ in range(rnd.randint(1, 3 if on("carried") else 1)):
                layers.append("%d@%.4f" % (rnd.randint(1, 120), float(items[s]["cost"]) * rnd.uniform(0.9, 1.1)))
            if on("carried") and rnd.random() < 0.15:
                layers = ["-%d@%.4f" % (rnd.randint(1, 20), float(items[s]["cost"]))]
            q = sum(int(x.split("@")[0]) for x in layers)
            stocked[(s, loc)] = q
            onhand.append("%s|%s|%d|%s" % (s, loc, q, ";".join(layers)))

    moves = ["# date|sku|type|qty|uom|ref|location"]
    body = []
    days = [run - datetime.timedelta(days=i) for i in range(0, 6)]
    for _ in range(rnd.randint(15, 60)):
        s = rnd.choice(skus)
        d = rnd.choice(days)
        typ = rnd.choice(["RCV", "SHP", "SHP", "SHP", "ADJ", "RTN"])
        loc = rnd.choice(LOCS)
        qty = "%d" % rnd.randint(1, 60)
        uom = "EA"
        if on("cases") and rnd.random() < 0.4:
            uom = "CS"
            qty = rnd.choice(["1", "2", "0.5", "1.5", "0.3", "0.7", "2.3", "1.1", "0.1"])
        if on("fractions") and uom == "EA" and rnd.random() < 0.2:
            qty = rnd.choice(["2.5", "0.5", "7.9"])
        if on("unit_case") and rnd.random() < 0.15:
            uom = uom.lower()
        if typ == "ADJ":
            qty = rnd.choice(["-", ""]) + qty
            if on("shrink") and rnd.random() < 0.5:
                base = max(1, stocked.get((s, loc), 30))
                qty = "-%d" % max(1, int(base * rnd.choice([0.09, 0.1, 0.11, 0.2])))
        if on("negative") and typ == "SHP" and rnd.random() < 0.4:
            qty, uom = "%d" % rnd.randint(80, 300), "EA"
        body.append([ymd(d), s, typ, qty, uom, "R%05d" % rnd.randint(1, 99999), loc])
    if on("transfers"):
        for _ in range(rnd.randint(2, 6)):
            s = rnd.choice(skus)
            a, b = rnd.sample(LOCS, 2)
            body.append([ymd(rnd.choice(days)), s, "XFR", "%d" % rnd.randint(1, 80), "EA", "X%04d" % rnd.randint(1, 9999),
                         "%s>%s" % (a, b)])
        body.append([ymd(run), skus[0], "XFR", "5", "EA", "X0001", rnd.choice(["A01>", ">A01", "A01-B01", "A01>B01>DOCK"])])
    if on("bad_moves"):
        body.append([ymd(run), "SKU-NONE", "RCV", "5", "EA", "R1", "A01"])
        body.append(["2024-13-01", skus[0], "RCV", "5", "EA", "R2", "A01"])
        body.append([ymd(run + datetime.timedelta(days=1)), skus[0], "RCV", "5", "EA", "R3", "A01"])
        body.append([ymd(run - datetime.timedelta(days=rnd.choice([6, 7, 8]))), skus[0], "SHP", "5", "EA", "R4", "A01"])
        body.append([ymd(run), skus[0], "MOVE", "5", "EA", "R5", "A01"])
        body.append([ymd(run), skus[0], "SHP", "-5", "EA", "R6", "A01"])
        body.append([ymd(run), skus[0], "SHP", "five", "EA", "R7", "A01"])
        body.append([ymd(run), skus[0], "RCV", "5", "BOX", "R8", "A01"])
        body.append([ymd(run), skus[0], "RCV", "5", "EA", "R9", ""])
        body.append([ymd(run), skus[0], "RCV", "5"])
    if not on("out_of_order"):
        body.sort(key=lambda r: r[0] if len(r) > 1 else "")
    else:
        rnd.shuffle(body)
    moves += ["|".join(r) for r in body]

    vendors = ["# vendor|min_order_value|order_multiple"]
    for v in VENDORS:
        if rnd.random() < 0.8:
            minv = rnd.choice(["0", "50", "100", "250.00", "1000"])
            mult = rnd.choice(["1", "1", "2", "5"])
            if on("vendor_min"):
                minv = rnd.choice(["150", "300", "500", "75.50"])
            if on("multiples"):
                mult = rnd.choice(["3", "4", "6", "10"])
            vendors.append("%s|%s|%s" % (v, minv, mult))

    openpo = []
    if on("open_pos") or rnd.random() < 0.3:
        openpo.append("# po|sku|qty|due_date")
        for s in rnd.sample(skus, min(len(skus), rnd.randint(1, 4))):
            lead = items[s]["lead"]
            due = run + datetime.timedelta(days=rnd.choice([-3, 0, lead - 1, lead, lead + 1, lead + 7, 20]))
            openpo.append("P%06d|%s|%d|%s" % (rnd.randint(400000, 499999), s, rnd.randint(5, 200), ymd(due)))

    if on("reorder_edge"):
        # make a few items sit right at their reorder point
        for s in rnd.sample(skus, min(3, len(skus))):
            q = sum(v for (k, _), v in stocked.items() if k == s)
            items[s]["rop"] = max(0, q + rnd.choice([-1, 0, 0, 1]))
        rows = rows[:1] + ["%s|%s %s|EA|%d|%s|%d|%d|%d|%s|%s" % (s, "PART", s[-2:], it["pack"], it["cost"], it["rop"], it["roq"],
                                                                it["lead"], it["vendor"], it["status"])
                           for s, it in items.items()]

    ctl = None
    if rnd.random() < 0.6:
        ctl = "NEXT_PO=%d" % rnd.choice([500001, 512345, 599998, 600000])

    def put(name, lines):
        with open(os.path.join(outdir, name), "wb") as fh:
            fh.write(("\n".join(lines) + "\n").encode("utf-8"))

    put("items.tab", rows)
    put("movements.dat", moves)
    if onhand:
        put("onhand.dat", onhand)
    put("vendors.tab", vendors)
    if openpo:
        put("openpo.dat", openpo)
    if ctl:
        put("control.ctl", [ctl])
    with open(os.path.join(outdir, ".run_date"), "w", newline="\n") as fh:
        fh.write(ymd(run) + "\n")


if __name__ == "__main__":
    main()
