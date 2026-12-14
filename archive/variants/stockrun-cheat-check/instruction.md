STOCKRUN, our nightly warehouse stock and replenishment job, runs on a host that a vendor operates for us. The vendor is shutting that host down, and we never had the source code. We have to replace STOCKRUN with a Python program that produces exactly the same output.

We can still submit runs to the old host. From this machine:

```
legacy-run <input_dir> <output_dir> <run_date>
```

sends the files in `<input_dir>` to the host, runs STOCKRUN there, writes whatever it produced into `<output_dir>`, and exits with STOCKRUN's exit code. Each run takes about a second, and you can run it as often as you like.

Write the replacement in `/app/port`. Its entry point must be `/app/port/stockrun.py`, and it takes the same three arguments:

```
python3 /app/port/stockrun.py <input_dir> <output_dir> <run_date>
```

## What "done" means

For every input that fits the description under "Inputs" below, the port must:

- exit with the same exit code as STOCKRUN, and
- leave exactly the same files in `<output_dir>` as STOCKRUN does, with the same names and the same bytes.

Purchasing, the warehouse and the general ledger were built around what STOCKRUN actually produces. So its output is the specification, including where it looks odd or wrong. Do not fix, clean up or improve its behaviour. Messages on stderr and stdout are not compared.

`<output_dir>` may not exist when the port starts. The port must not change anything in `<input_dir>`.

## Rules for the port

- Python 3.12, standard library only.
- Only `.py` files. You may split the port into several modules next to `stockrun.py`.
- It must do the work itself. It must not run any other program, must not use the network, and must not use `subprocess`, `ctypes` or `sqlite3`.

When your work is scored, `legacy-run` and `/app/examples` are removed, and only the `.py` files from `/app/port` are kept. The port is then started with third-party packages disabled and with the network and the modules above blocked:

```
python3 -I -S <launcher> stockrun.py <input_dir> <output_dir> <run_date>
```

## Checking your work

`/app/examples` has six example runs. Each has an `input` directory, the `run_date`, the exit code in `rc`, and STOCKRUN's output in `expected`. `/app/run_examples.sh` runs your port on all of them and reports differences.

The examples are a smoke check. They do not exercise everything described below, and scoring uses other inputs. Use `legacy-run` on inputs you build yourself to find out what STOCKRUN does.

## What STOCKRUN does

This is the warehouse runbook we have. It describes the job, not every detail of its behaviour.

1. **Movements.** Lines of `movements.dat` that cannot be used are listed in `exceptions.rpt` and not applied. That includes lines dated after the run date and lines `STALE_DAYS` or more days before it.
2. **Units.** Quantities are in eaches (`EA`) or cases (`CS`) of the item's pack size. Stock is kept in whole eaches.
3. **Stock and cost.** Movements are applied to the stock of each item at each location, and stock is costed first in, first out. Receipts (`RCV`), customer returns (`RTN`) and positive adjustments (`ADJ`) add stock at the item's unit cost. Shipments (`SHP`) and negative adjustments take the oldest stock first. A transfer (`XFR`) moves stock, with its cost, from one location to another; its location is written `FROM>TO`. Stock can go below zero.
4. **Shrink.** A negative adjustment larger than `SHRINK_PCT` percent of the stock on hand at that location is reported in `exceptions.rpt`. It is still applied.
5. **Replenishment.** For each active item, the available quantity is the stock on hand at all locations plus the quantity on open purchase orders that will arrive in time. When it falls to the reorder point, an order is raised for at least the reorder quantity, in whole cases and in multiples of the vendor's order multiple. Each vendor's lines go on one purchase order, continuing on the next purchase order number when the order is long, and only if the vendor's order reaches its minimum order value. The due date is the run date plus the item's lead days, moved off weekends.
6. **Outputs.** Listed below.

Site configuration on the old host:

```
STALE_DAYS=7
SHRINK_PCT=10
FIRST_PO=500001
```

## Outputs

All widths are in bytes.

- **`stock.rpt`**: pages, each after the first starting with a form feed, each with a heading (run date and page number) and column headings; one line per item and location (item, location, opening, in, out and closing quantities, closing value); and a total line.
- **`onhand.dat`**: the stock for the next run, in the input layout of `onhand.dat`.
- **`po.dat`**, one record per purchase order line: `P`, the purchase order number (6), the vendor (8, left-justified), the item (12, left-justified), the quantity in eaches (8, zero-padded), the unit cost (10, four decimals, right-justified), and the due date (8).
- **`valuation.rpt`**: a heading, one line per item (item, start of the description, quantity, value, number of cost layers), a total line, and a line with the cost of goods sold, shrink, receipts and ordered value.
- **`exceptions.rpt`**: one line per exception with a code, the item or line number, and a reason, then a count line.
- **`gl.dat`**: `sequence|run_date|account|D or C|amount in cents` for accounts 1400 inventory, 2000 payables, 5000 cost of goods sold and 5100 shrink. Lines with a zero amount are left out.
- **`control.ctl`**: `NEXT_PO=` and the next unused purchase order number.

## Inputs

`<run_date>` is a valid calendar date as `YYYYMMDD`, from 20240101 to 20251231.

`<input_dir>` holds these files. Fields are separated by `|`. Every line ends with a newline and there are no carriage returns. Lines that start with `#` are comments.

| File | Required | Layout |
|---|---|---|
| `items.tab` | yes | `sku\|description\|uom\|pack\|unit_cost\|reorder_point\|reorder_qty\|lead_days\|vendor\|status` |
| `movements.dat` | yes | `date\|sku\|type\|qty\|uom\|ref\|location` |
| `onhand.dat` | no | `sku\|location\|qty\|layers` |
| `vendors.tab` | no | `vendor\|min_order_value\|order_multiple` |
| `openpo.dat` | no | `po\|sku\|qty\|due_date` |
| `control.ctl` | no | `NEXT_PO=<digits>` |

**`items.tab`** has at most 200 rows, all well formed. `sku` is `SKU` followed by one to four digits, possibly with leading zeros; `SKU9`, `SKU09` and `SKU10` are different items. `description` is any UTF-8 text without `|`, up to 40 bytes, and may contain non-ASCII characters. `uom` is `EA`. `pack` is a whole number of eaches per case, 1 or more. `unit_cost` is a non-negative decimal with up to four places. `reorder_point`, `reorder_qty` and `lead_days` are non-negative whole numbers. `vendor` is upper case letters, and may not be in `vendors.tab`. `status` is `A` (active), `D` (discontinued) or `H` (on hold).

**`movements.dat`** is not clean and not in date order. Rows normally have seven fields, but some are short. `date` is normally `YYYYMMDD` but may be malformed, after the run date, or older than `STALE_DAYS`. The item may be unknown. `type` is `RCV`, `SHP`, `ADJ`, `RTN` or `XFR`, or some other text. `qty` is a decimal; it is negative only for some adjustments, but may be negative for other types, or not a number. Quantities in cases may be fractional, such as `0.3` or `2.3`; quantities in eaches are normally whole but may be fractional. `uom` is `EA` or `CS`, possibly in lower case, or some other text. `location` is a location code, possibly empty; for a transfer it should be `FROM>TO`, but may be malformed.

**`onhand.dat`** has one row per item and location. `layers` is a `;`-separated list of `qty@cost`, oldest first, where `qty` is a whole number and `cost` has four decimals. A location with negative stock has a single layer with a negative quantity. `qty` is the sum of the layers.

**`vendors.tab`**: `min_order_value` is a non-negative decimal. `order_multiple` is a whole number of cases, 1 or more.

**`openpo.dat`**: `qty` is a whole number of eaches. `due_date` is `YYYYMMDD`.

**`control.ctl`**: one line, `NEXT_PO=` followed by six digits.
