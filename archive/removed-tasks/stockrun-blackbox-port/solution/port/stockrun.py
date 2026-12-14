#!/usr/bin/env python3
"""STOCKRUN - nightly warehouse stock and replenishment batch (reference
implementation of the legacy host).

usage: stockrun.py <input_dir> <output_dir> <run_date YYYYMMDD>

This file runs inside the hidden legacy service and is also the reference
solution. Behaviours that make the job hard to reproduce from its outputs are
switched by the constants in the BEHAVIOUR block.
"""
import datetime
import math
import os
import re
import sys

# ------------------------------------------------------------------ behaviour
CASE_QTY_TRUNCATES_FLOAT = True    # cases to eaches: int(qty * pack) in binary floating point
EACH_FRACTION_TRUNCATES = True     # a fractional quantity in eaches is cut, not rejected
UOM_CASE_SENSITIVE = True          # only "EA" and "CS" are units; "cs" is rejected
MOVES_SORTED_BY_DATE = True        # movements apply in date order, file order within a date
NEG_STOCK_AT_LAST_COST = True      # stock going negative is costed at the last layer it touched
RECEIPT_FILLS_NEGATIVE_FIRST = True  # a receipt first covers negative stock at the negative layer's cost
REORDER_AT_POINT = True            # reorder when available <= reorder point (not only below it)
DUE_DATE_WEEKEND_ROLLS_FORWARD = True  # a due date on a weekend moves to the next Monday
VALUE_LINE_TRUNCATES = True        # each cost layer is valued and truncated to the cent before summing
VENDOR_MINIMUM_HOLDS_ALL = True    # a vendor below its minimum order value gets no order at all
STOCK_PAGE_LINES = 50              # the stock report starts a new page after this many lines (0 = never)
PO_MAX_LINES = 20                  # a purchase order holds at most this many lines; the rest go on the next number
ONORDER_WITHIN_LEAD = True         # an open order counts only if it is due within the item's lead time
DESC_CUT_BYTES = True              # valuation cuts descriptions at 20 bytes of UTF-8, not 20 characters

# ------------------------------------------------------------------ site configuration
STALE_DAYS = 7
SHRINK_PCT = 10.0
FIRST_PO = 500001
TYPES = ("RCV", "SHP", "ADJ", "RTN", "XFR")

ENC = "utf-8"
ERR = "surrogateescape"


def records(path):
    if not os.path.isfile(path):
        return []
    with open(path, "rb") as fh:
        data = fh.read().decode(ENC, ERR)
    recs = data.split("\n")
    if recs and recs[-1] == "":
        recs.pop()
    return recs


def write(path, lines):
    with open(path, "wb") as fh:
        fh.write("".join(l + "\n" for l in lines).encode(ENC, ERR))


def dec(s):
    s = s.strip()
    if not re.fullmatch(r"-?[0-9]+(\.[0-9]+)?", s):
        return None
    return float(s)


def date(s):
    if not re.fullmatch(r"[0-9]{8}", s or ""):
        return None
    try:
        return datetime.date(int(s[:4]), int(s[4:6]), int(s[6:8]))
    except ValueError:
        return None


def ymd(d):
    return d.strftime("%Y%m%d")


def cents(x):
    return int(round(x * 100))


def layer_value(q, c):
    v = q * c
    if VALUE_LINE_TRUNCATES:
        return (int(v * 100) if v >= 0 else -int(-v * 100)) / 100
    return round(v, 2)


class Stock:
    """FIFO cost layers for one sku at one location. Quantities are whole eaches."""

    def __init__(self, layers=None):
        self.layers = layers or []   # [qty, cost], oldest first; a single negative layer when short
        self.last_cost = None

    def qty(self):
        return sum(q for q, _ in self.layers)

    def add(self, q, cost):
        if q <= 0:
            return
        if self.layers and self.layers[0][0] < 0:
            if RECEIPT_FILLS_NEGATIVE_FIRST:
                neg = self.layers[0]
                fill = min(q, -neg[0])
                neg[0] += fill
                q -= fill
                if neg[0] == 0:
                    self.layers.pop(0)
            else:
                self.layers[0][0] += q
                q = 0
                if self.layers[0][0] >= 0:
                    rest = self.layers.pop(0)[0]
                    if rest > 0:
                        self.layers.append([rest, cost])
                return
        if q > 0:
            self.layers.append([q, cost])
        self.last_cost = cost

    def take(self, q, unit_cost):
        """Consume q eaches FIFO. Returns [(qty, cost), ...] actually taken, including any shortfall."""
        out = []
        while q > 0 and self.layers and self.layers[0][0] > 0:
            lay = self.layers[0]
            n = min(q, lay[0])
            lay[0] -= n
            q -= n
            out.append((n, lay[1]))
            self.last_cost = lay[1]
            if lay[0] == 0:
                self.layers.pop(0)
        if q > 0:
            cost = self.last_cost if (NEG_STOCK_AT_LAST_COST and self.last_cost is not None) else unit_cost
            if self.layers and self.layers[0][0] < 0:
                self.layers[0][0] -= q
            else:
                self.layers.insert(0, [-q, cost])
            out.append((q, self.layers[0][1]))
        return out


def due_date(run, lead):
    d = run + datetime.timedelta(days=lead)
    if DUE_DATE_WEEKEND_ROLLS_FORWARD:
        while d.isoweekday() >= 6:
            d += datetime.timedelta(days=1)
    return d


def main(argv):
    if len(argv) != 4:
        sys.stderr.write("usage: stockrun <input_dir> <output_dir> <run_date>\n")
        return 2
    indir, outdir, rd = argv[1:]
    if not os.path.isdir(indir):
        sys.stderr.write("stockrun: no such input dir %s\n" % indir)
        return 2
    for name in ("items.tab", "movements.dat"):
        if not os.path.isfile(os.path.join(indir, name)):
            sys.stderr.write("stockrun: missing %s\n" % name)
            return 3
    run = date(rd)
    if run is None:
        sys.stderr.write("stockrun: bad run date %s\n" % rd)
        return 2
    os.makedirs(outdir, exist_ok=True)
    exc = []

    # items
    items = {}
    for n, r in enumerate(records(os.path.join(indir, "items.tab")), 1):
        if r.startswith("#") or r.strip() == "":
            continue
        f = r.split("|")
        if len(f) != 10:
            exc.append(("I01", "%06d" % n, "BAD ITEM ROW"))
            continue
        pack, cost = dec(f[3]), dec(f[4])
        if pack is None or pack < 1 or pack != int(pack) or cost is None or cost < 0:
            exc.append(("I02", f[0].strip(), "BAD PACK OR COST"))
            continue
        nums = [dec(x) for x in f[5:8]]
        items[f[0].strip()] = dict(sku=f[0].strip(), desc=f[1].strip(), uom=f[2].strip(), pack=int(pack),
                                   cost=cost, rop=nums[0] or 0.0, roq=nums[1] or 0.0, lead=int(nums[2] or 0),
                                   vendor=f[8].strip(), status=f[9].strip())

    # opening stock
    stock = {}
    opening = {}
    for r in records(os.path.join(indir, "onhand.dat")):
        if r.startswith("#") or r.strip() == "":
            continue
        f = r.split("|")
        if len(f) < 4 or f[0].strip() not in items:
            continue
        layers = []
        for part in f[3].split(";"):
            m = re.fullmatch(r"(-?[0-9]+)@([0-9]+(?:\.[0-9]+)?)", part.strip())
            if m:
                layers.append([int(m.group(1)), float(m.group(2))])
        key = (f[0].strip(), f[1].strip())
        stock[key] = Stock(layers)
        opening[key] = stock[key].qty()

    def st(sku, loc):
        if (sku, loc) not in stock:
            stock[(sku, loc)] = Stock()
            opening.setdefault((sku, loc), 0)
        return stock[(sku, loc)]

    # movements
    moves = []
    for n, r in enumerate(records(os.path.join(indir, "movements.dat")), 1):
        if r.startswith("#") or r.strip() == "":
            continue
        f = r.split("|")
        if len(f) != 7:
            exc.append(("M01", "%06d" % n, "BAD MOVEMENT ROW"))
            continue
        d, sku, typ, qty, uom, ref, loc = (f[0].strip(), f[1].strip(), f[2].strip().upper(), dec(f[3]),
                                          f[4].strip(), f[5].strip(), f[6].strip())
        dd = date(d)
        if sku not in items:
            exc.append(("M02", sku or "%06d" % n, "UNKNOWN SKU"))
            continue
        if dd is None:
            exc.append(("M03", sku, "BAD DATE"))
            continue
        if dd > run:
            exc.append(("M04", sku, "FUTURE " + d))
            continue
        if (run - dd).days >= STALE_DAYS:
            exc.append(("M05", sku, "STALE " + d))
            continue
        if typ not in TYPES:
            exc.append(("M06", sku, "BAD TYPE " + typ))
            continue
        u = uom if UOM_CASE_SENSITIVE else uom.upper()
        if u not in ("EA", "CS"):
            exc.append(("M07", sku, "BAD UNIT " + uom))
            continue
        if qty is None or qty == 0 or (qty < 0 and typ != "ADJ"):
            exc.append(("M08", sku, "BAD QTY"))
            continue
        if u == "CS":
            q = int(qty * items[sku]["pack"]) if CASE_QTY_TRUNCATES_FLOAT else round(qty * items[sku]["pack"])
        else:
            if qty != int(qty) and not EACH_FRACTION_TRUNCATES:
                exc.append(("M08", sku, "BAD QTY"))
                continue
            q = int(qty)
        if q == 0:
            exc.append(("M09", sku, "ZERO AFTER CONVERSION"))
            continue
        if typ == "XFR":
            if loc.count(">") != 1 or "" in loc.split(">"):
                exc.append(("M10", sku, "BAD TRANSFER " + loc))
                continue
        elif loc == "":
            exc.append(("M11", sku, "NO LOCATION"))
            continue
        moves.append((dd, n, sku, typ, q, ref, loc))
    if MOVES_SORTED_BY_DATE:
        moves.sort(key=lambda m: (m[0], m[1]))

    recv = {}
    issued = {}
    cogs = shrink = receipts = 0.0
    for dd, n, sku, typ, q, ref, loc in moves:
        it = items[sku]
        if typ in ("RCV", "RTN") or (typ == "ADJ" and q > 0):
            st(sku, loc).add(q, it["cost"])
            recv[(sku, loc)] = recv.get((sku, loc), 0) + q
            receipts += layer_value(q, it["cost"])
        elif typ in ("SHP", "ADJ"):
            q = abs(q)
            before = st(sku, loc).qty()
            taken = st(sku, loc).take(q, it["cost"])
            val = sum(layer_value(a, c) for a, c in taken)
            issued[(sku, loc)] = issued.get((sku, loc), 0) + q
            if typ == "SHP":
                cogs += val
            else:
                shrink += val
                if before > 0 and q * 100.0 / before > SHRINK_PCT:
                    exc.append(("S01", sku, "SHRINK %s %d OF %d" % (loc, q, before)))
        else:
            src, dst = loc.split(">")
            taken = st(sku, src).take(q, it["cost"])
            issued[(sku, src)] = issued.get((sku, src), 0) + q
            for a, c in taken:
                st(sku, dst).add(a, c)
            recv[(sku, dst)] = recv.get((sku, dst), 0) + q

    # stock report
    rpt = []
    page = [0]

    def stock_heading():
        page[0] += 1
        rpt.append(("\f" if page[0] > 1 else "") + "STOCKRUN STOCK REPORT  RUN DATE %s  PAGE %d" % (ymd(run), page[0]))
        rpt.append("%-12s %-6s %8s %8s %8s %8s %12s" % ("SKU", "LOC", "OPEN", "IN", "OUT", "CLOSE", "VALUE"))

    stock_heading()
    totv = 0.0
    for i_row, key in enumerate(sorted(stock)):
        if STOCK_PAGE_LINES and i_row > 0 and i_row % STOCK_PAGE_LINES == 0:
            stock_heading()
        s = stock[key]
        v = sum(layer_value(q, c) for q, c in s.layers)
        totv += v
        rpt.append("%-12s %-6s %8d %8d %8d %8d %12.2f" % (key[0], key[1], opening.get(key, 0), recv.get(key, 0),
                                                          issued.get(key, 0), s.qty(), v))
    rpt.append("%-12s %-6s %8s %8s %8s %8s %12.2f" % ("TOTAL", "", "", "", "", "", totv))
    write(os.path.join(outdir, "stock.rpt"), rpt)

    # onhand for the next run
    write(os.path.join(outdir, "onhand.dat"),
          ["%s|%s|%d|%s" % (k[0], k[1], stock[k].qty(), ";".join("%d@%.4f" % (q, c) for q, c in stock[k].layers))
           for k in sorted(stock) if stock[k].layers])

    # replenishment
    vendors = {}
    for r in records(os.path.join(indir, "vendors.tab")):
        if r.startswith("#") or r.strip() == "":
            continue
        f = r.split("|")
        if len(f) < 3:
            continue
        vendors[f[0].strip()] = dict(minv=dec(f[1]) or 0.0, mult=int(dec(f[2]) or 1) or 1)
    onorder = {}
    for r in records(os.path.join(indir, "openpo.dat")):
        if r.startswith("#") or r.strip() == "":
            continue
        f = r.split("|")
        if len(f) < 4:
            continue
        q = dec(f[2])
        sku = f[1].strip()
        if q is None:
            continue
        if ONORDER_WITHIN_LEAD:
            due = date(f[3].strip())
            if due is None or sku not in items or due > run + datetime.timedelta(days=items[sku]["lead"]):
                continue
        onorder[sku] = onorder.get(sku, 0) + int(q)
    lines = {}
    for sku in sorted(items):
        it = items[sku]
        if it["status"] != "A":
            continue
        have = sum(s.qty() for (k, _), s in stock.items() if k == sku) + onorder.get(sku, 0)
        low = have <= it["rop"] if REORDER_AT_POINT else have < it["rop"]
        if not low:
            continue
        need = max(it["roq"], it["rop"] + 1 - have)
        packs = math.ceil(need / it["pack"])
        mult = vendors.get(it["vendor"], dict(mult=1))["mult"]
        packs = math.ceil(packs / mult) * mult
        qty = packs * it["pack"]
        lines.setdefault(it["vendor"], []).append((sku, qty, it["cost"], due_date(run, it["lead"])))
    po = []
    seq = FIRST_PO
    for r in records(os.path.join(indir, "control.ctl")):
        m = re.fullmatch(r"NEXT_PO=([0-9]{1,9})", r.strip())
        if m:
            seq = int(m.group(1))
    ordered = 0.0
    for vendor in sorted(lines):
        ls = lines[vendor]
        value = sum(q * c for _, q, c, _ in ls)
        minv = vendors.get(vendor, dict(minv=0.0))["minv"]
        if value < minv:
            if VENDOR_MINIMUM_HOLDS_ALL:
                exc.append(("V01", vendor, "BELOW MINIMUM %.2f OF %.2f" % (value, minv)))
                continue
        for i_line, (sku, q, c, due) in enumerate(ls):
            if PO_MAX_LINES and i_line > 0 and i_line % PO_MAX_LINES == 0:
                seq += 1
            po.append("P%06d%-8s%-12s%08d%10.4f%s" % (seq, vendor, sku, q, c, ymd(due)))
            ordered += q * c
        seq += 1
    write(os.path.join(outdir, "po.dat"), po)

    # valuation
    val = ["STOCKRUN VALUATION  RUN DATE %s" % ymd(run)]
    grand = 0.0
    for sku in sorted(items):
        keys = [k for k in stock if k[0] == sku]
        if not keys:
            continue
        q = sum(stock[k].qty() for k in keys)
        v = sum(layer_value(a, c) for k in keys for a, c in stock[k].layers)
        nl = sum(len(stock[k].layers) for k in keys)
        grand += v
        desc = items[sku]["desc"]
        if DESC_CUT_BYTES:
            desc = desc.encode(ENC, ERR)[:20].decode(ENC, ERR)
        else:
            desc = desc[:20]
        val.append("%-12s %-20s %8d %12.2f %3d" % (sku, desc, q, v, nl))
    val.append("%-12s %-20s %8s %12.2f" % ("TOTAL", "", "", grand))
    val.append("COGS %.2f  SHRINK %.2f  RECEIPTS %.2f  ORDERED %.2f" % (cogs, shrink, receipts, ordered))
    write(os.path.join(outdir, "valuation.rpt"), val)

    # ledger
    gl = []
    n = 0
    for acct, dc, amt in (("1400", "D", receipts), ("2000", "C", receipts), ("5000", "D", cogs),
                          ("1400", "C", cogs), ("5100", "D", shrink), ("1400", "C", shrink)):
        if cents(amt) != 0:
            n += 1
            gl.append("%05d|%s|%s|%s|%d" % (n, ymd(run), acct, dc, cents(amt)))
    write(os.path.join(outdir, "gl.dat"), gl)

    exc_sorted = sorted(exc)
    write(os.path.join(outdir, "exceptions.rpt"), ["%s %-12s %s" % x for x in exc_sorted] +
          ["%d EXCEPTIONS" % len(exc_sorted)])
    write(os.path.join(outdir, "control.ctl"), ["NEXT_PO=%d" % seq])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
