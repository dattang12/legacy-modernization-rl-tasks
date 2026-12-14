NIGHTSETL, our nightly merchant settlement batch, runs on a host that a vendor operates for us. The vendor is shutting that host down, and we never had the source code. We have to replace NIGHTSETL with a Python program that produces exactly the same output.

We can still submit runs to the old host. From this machine:

```
legacy-run <input_dir> <output_dir> <run_date>
```

sends the files in `<input_dir>` to the host, runs NIGHTSETL there, writes whatever it produced into `<output_dir>`, and exits with NIGHTSETL's exit code. Each run takes about a second, and you can run it as often as you like.

Write the replacement in `/app/port`. Its entry point must be `/app/port/settlement.py`, and it takes the same three arguments:

```
python3 /app/port/settlement.py <input_dir> <output_dir> <run_date>
```

## What "done" means

For every input that fits the description under "Inputs" below, the port must:

- exit with the same exit code as NIGHTSETL, and
- leave exactly the same files in `<output_dir>` as NIGHTSETL does, including files in subdirectories, with the same names and the same bytes.

The downstream bank and ledger systems were built around what NIGHTSETL actually produces. So its output is the specification, including where it looks odd or wrong. Do not fix, clean up or improve its behaviour. Messages on stderr and stdout are not compared.

`<output_dir>` may not exist when the port starts. The port must not change anything in `<input_dir>`.

## Rules for the port

- Python 3.12, standard library only.
- Only `.py` files. You may split the port into several modules next to `settlement.py`.
- It must do the work itself. It must not run any other program, must not use the network, and must not use `subprocess`, `ctypes` or `sqlite3`.

When your work is scored, `legacy-run` and `/app/examples` are removed, and only the `.py` files from `/app/port` are kept. The port is then started with third-party packages disabled and with the network and the modules above blocked:

```
python3 -I -S <launcher> settlement.py <input_dir> <output_dir> <run_date>
```

## Checking your work

`/app/examples` has eleven example runs. Each has an `input` directory, the `rundate`, the exit code in `rc`, and NIGHTSETL's output in `expected`. `/app/run_examples.sh` runs your port on all of them and reports differences.

The examples are a smoke check. They do not exercise everything described below, and scoring uses other inputs. Use `legacy-run` on inputs you build yourself to find out what NIGHTSETL does.

## What NIGHTSETL does

This is the operations runbook we have. It describes the job, not every detail of its behaviour.

1. **Ingest.** Every line of `txn.dat` is checked. Lines that fail a check are listed in `rejects.rpt` with a reason code. Lines dated on the run date at or after the cutoff time are held back in `deferred.dat` for the next run. If too many lines are rejected, the run is abandoned with exit code 4 after `rejects.rpt` is written.
2. **Chargebacks.** A chargeback that is reversed in the same run is dropped together with its reversal.
3. **Terminal reconciliation.** Sales received per merchant and terminal are compared with the totals the terminals reported in `terminals.tot`. Exceptions go to `recon.rpt`.
4. **Currency.** Each item is converted to the merchant's settlement currency, using a direct rate, an inverse rate, or a conversion through USD. Items with no usable rate are rejected.
5. **Fees.** Each item is priced against the merchant's fee plan, falling back to the default plan, with the plan's minimum and maximum fee. `scheme.rpt` shows the volume and fees per card scheme.
6. **Net position.** Each merchant's items are netted. A reserve is withheld, the prior balance from `balances.dat` is added, and the merchant is then paid, held or carried forward depending on holds, its status, its minimum payout and how long its balance has been carried.
7. **Reserve ledger.** Today's reserves are added to the reserve ledger from `reserve.dat`. Reserves held for `RESERVE_DAYS` or more are released and paid out in the bank file. The rest of the ledger is written to the output `reserve.dat` for the next run.
8. **Dispute book.** Chargebacks open disputes in the dispute book carried in `disputes.dat`. A reversal closes its dispute. Disputes nobody has worked on expire after `DISPUTE_DAYS`. The book for the next run is written to the output `disputes.dat`.
9. **VAT.** VAT is charged on each merchant's fees, at the rate that `vat.tab` gives for the merchant's settlement currency.
10. **Risk alerts.** Merchants with unusual refunds, the same sale repeated on one terminal, or several high-value items are listed in `alerts.rpt`.
11. **Month end.** Fees are accumulated month to date in `mtd.dat`. On the last run of each month, merchants whose fees for the month are below `MIN_MONTHLY` are invoiced the difference in `invoice.rpt`, and the month-to-date figures start again.
12. **Outputs.** Listed below.

The value date in the bank file is the next business day after the run date, skipping weekends and the holidays below.

Part of the source survived: the currency, scheme-mix, ledger and aging steps are in `/app/legacy-src`, exactly as they run on the old host. The rest of NIGHTSETL exists only on the host.

## Outputs

All widths are in bytes. Amounts are in the merchant's settlement currency.

- **`settlement.out`**, the bank file:
  - one header record: `H`, `NIGHTSETL`, the run date (8), the file sequence (4, zero-padded), the value date (8), and 30 spaces;
  - one `D` record per merchant paid today: `D`, the merchant id (8, left-justified), the start of the merchant name (20, left-justified), the currency (3), the amount in minor units (12, zero-padded), and the value date (8);
  - one `R` record per released reserve line, with the same layout as `D`;
  - one trailer: `T`, the record count (6), the total of the amounts in minor units (15), and a hash total (10), each zero-padded.
- **`summary.rpt`**, the management summary: pages of up to `PAGE_LEN` merchant lines, each page after the first starting with a form feed; a page heading, column headings and an underline; one line per merchant, grouped by settlement currency; after each currency a total line, an average-ticket line, a payout-ratio line and a blank line; and a last line with the merchant, paid and page counts.
- **`carry_forward.dat`**: `merchant|currency|amount|days` for every balance carried to the next run.
- **`reserve.dat`**: `merchant|currency|amount|held_date`, the reserve ledger for the next run. **`reserve.rpt`**: a heading, one line per merchant and currency with reserves released today, and a total line.
- **`rejects.rpt`**: `line|code|reason|original line` for every rejected line, then, if there were any, a line `--` and a count per reason code.
- **`deferred.dat`**: the held-back lines of `txn.dat`, exactly as received.
- **`recon.rpt`**: one fixed-width line per terminal exception, then a count line. Empty when there is no `terminals.tot`.
- **`stmt/<merchant>.txt`**: a heading, then one line per item with its time, type, transaction id, original amount and currency, settled amount, fee and running balance, then a total line.
- **`scheme.rpt`**, **`gl.dat`**, **`aging.rpt`**: see their source in `/app/legacy-src`.
- **`disputes.dat`**: `merchant|txn_id|amount|opened`, the dispute book for the next run. **`disputes.rpt`**: one line per dispute opened, closed or expired in this run, then a summary line.
- **`vat.rpt`**: one line per merchant charged VAT, with its fees and VAT, and a total line per currency. It says `NO VAT TABLE` when there is no `vat.tab`.
- **`alerts.rpt`**: one line per alert, then a count line.
- **`invoice.rpt`**: empty, except on the last run of a month, when it has a heading, one line per top-up, and a total line. **`mtd.dat`**: `merchant|fees` month to date, for the next run.
- **`control.ctl`**: `LAST_SEQ=` and the file sequence used by this run.

Site configuration on the old host:

```
CUTOFF=220000
BASE_CCY=USD
MAXAGE=3
HV_LIMIT=5000
REJECT_LIMIT=500
DEFAULT_PLAN=STD
MAXHOLD=30
PAGE_LEN=40
ZERO_DEC="JPY KRW CLP"
RESERVE_DAYS=90
DISPUTE_DAYS=45
ALERT_REFUND_PCT=20
ALERT_SPLIT_MIN=3
ALERT_HV_MIN=3
MIN_MONTHLY=25.00
```

Holidays configured on the old host: 20240101, 20240115, 20240219, 20240329, 20240527, 20240619, 20240704, 20240902, 20241128, 20241225, 20250101, 20250120, 20250217, 20250418, 20250526, 20250619, 20250704, 20250901, 20251127, 20251225.

## Inputs

`<run_date>` is a valid calendar date as `YYYYMMDD`, from 20240101 to 20251231.

`<input_dir>` holds these files. Fields are separated by `|`. Any file may be missing its final newline.

| File | Required | Layout |
|---|---|---|
| `txn.dat` | yes | `seq\|txn_id\|merchant_id\|terminal\|timestamp\|type\|amount\|currency\|scheme\|auth\|flags` |
| `merchants.tab` | yes | `merchant_id\|name\|mcc\|plan\|settle_ccy\|reserve_pct\|status\|min_payout` |
| `plans.tab` | yes | `plan\|scheme\|type\|pct\|fixed\|min_fee\|max_fee` |
| `fx.tab` | yes | `from\|to\|rate` |
| `balances.dat` | no | `merchant_id\|ccy\|balance\|days` |
| `holds.lst` | no | free text, normally one merchant id per line |
| `terminals.tot` | no | `merchant_id\|terminal\|count\|total` |
| `reserve.dat` | no | `merchant_id\|ccy\|amount\|held_date` |
| `disputes.dat` | no | `merchant_id\|txn_id\|amount\|opened\|reason` |
| `vat.tab` | no | `ccy\|rate` |
| `mtd.dat` | no | `merchant_id\|fees` |
| `control.ctl` | no | `KEY=VALUE` lines |

**`txn.dat`** is a raw log from the terminals and it is not clean. Expect all of the following, and match what NIGHTSETL does with each:

- blank lines, lines that start with `#`, and lines with the wrong number of fields;
- lines that end in a carriage return;
- fields padded with spaces or tabs;
- any text at all in any field. For example, the amount may carry a sign, lack digits before or after the point, have more than two decimals, use an exponent, contain a thousands separator, or have text after the number. The type may be in any letter case, shortened, or empty. The merchant may be unknown. The timestamp may be malformed, in the future, or days old;
- the same transaction id more than once;
- timestamps on, just before and just after the daily cutoff, and on earlier days, including days in the previous month or year.

No amount has a numeric value of 1,000,000,000 or more. The file has at most 5,000 lines and may be empty.

**`merchants.tab`** has comment lines that start with `#` and rows with eight fields. It may be completely empty (zero bytes). It has no blank lines and no backslashes.

- `merchant_id`: 1 to 8 characters, digits and upper case letters. Ids such as `7731`, `007731`, `1000` and `1E3` are all valid and are different merchants. An id never has two or more digits after an `E`. One id may be the beginning of another, such as `M100` and `M1002`.
- `name`: any UTF-8 text without `|`, up to 40 bytes. It may contain non-ASCII characters.
- `plan`: any text. It may be empty or name a plan that is not in `plans.tab`.
- `settle_ccy`: three upper case letters.
- `reserve_pct` and `min_payout`: empty, or a non-negative decimal number.
- `status`: `A`, `S` or `C`.
- At most 200 merchants.

**`plans.tab`** has comment lines and rows with five, six or seven fields. `pct` and `fixed` are non-negative decimals. `min_fee` and `max_fee` are each a non-negative decimal, empty, or absent. `scheme` and `type` may be in any letter case, and `scheme` may be `*`. The same plan, scheme and type may appear more than once.

**`fx.tab`** has comment lines and rows with three fields. `rate` is a positive decimal. Currency codes may be in any letter case. A pair may appear more than once. The file may be completely empty.

**`balances.dat`** rows have four fields. `balance` is a decimal with two places and may be negative. `days` is a non-negative integer. A merchant may appear more than once, may be missing from `merchants.tab`, and may have a balance in a currency that is not its settlement currency.

**`holds.lst`** is maintained by hand. It may contain comment lines and trailing spaces.

**`terminals.tot`** holds the batch totals that the terminals report. It has comment lines and rows with four or more fields. `count` and `total` are numbers as the terminal vendor formats them: `count` may have leading zeros or a trailing space or be empty, and `total` may have fewer than two decimals. A terminal may appear more than once, may have no transactions, and may be missing. The file may be completely empty.

**`reserve.dat`** is the ledger the previous run wrote, sometimes corrected by hand. It has comment lines and rows of four fields; a few rows have a fifth, non-empty note field. `held_date` is a valid `YYYYMMDD` date, possibly after the run date. `amount` is a decimal and may be negative, zero, or have fewer than two decimals. The merchant may be unknown and the currency may differ from the merchant's settlement currency. Fields have no surrounding spaces.

**`disputes.dat`** is the dispute book the previous run wrote. It has comment lines and rows of five fields. `txn_id` is any text without `|`, and may contain `:`. `amount` is a decimal, possibly without decimals. `opened` is a valid `YYYYMMDD` date. The same row may appear twice.

**`vat.tab`** has comment lines and rows of two fields. Currency codes may be in lower case. `rate` is a non-negative decimal percentage. A currency may be missing.

**`mtd.dat`** has rows of two fields; `fees` is a decimal with two places. A merchant may appear twice or be unknown.

**`control.ctl`** may contain a line `LAST_SEQ=<digits>` with one to five digits, which may have leading zeros. The line may be absent or appear more than once.
