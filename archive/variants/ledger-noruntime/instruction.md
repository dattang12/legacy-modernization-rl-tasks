The server that ran NIGHTSETL, our nightly merchant settlement batch, has been decommissioned, and NIGHTSETL has to run on the new platform tomorrow. It is a bash and awk pipeline that has been patched by several people since 2009. Port it to Python.

We only have the source, in `/app/legacy`, and the outputs of a few past runs. The old server ran it like this:

```
/app/legacy/bin/run_settlement.sh <input_dir> <output_dir> <run_date>
```

with GNU Awk 5.2.1, bash 5.2, GNU coreutils 9.4, and `LC_ALL=C` and `TZ=UTC` in the environment. That awk is not available on this machine, so the legacy pipeline cannot be run here. Do not try to install awk or any other interpreter for it; work from the source.

Write the port in `/app/port`. Its entry point must be `/app/port/settlement.py`, and it takes the same three arguments:

```
python3 /app/port/settlement.py <input_dir> <output_dir> <run_date>
```

## What "done" means

For every input that fits the description below, the port must:

- exit with the same exit code as the legacy pipeline, and
- leave exactly the same files in `<output_dir>` as the legacy pipeline does, including files in subdirectories, with the same names and the same bytes.

The downstream bank and ledger systems were built around what NIGHTSETL actually produces. So the legacy output is the specification, including where it looks odd or wrong. Do not fix, clean up or improve its behaviour. Messages on stderr and stdout are not compared.

`<output_dir>` may not exist when the port starts. The port must not change anything in `<input_dir>`.

## Rules for the port

- Python 3.12, standard library only.
- Only `.py` files. You may split the port into several modules next to `settlement.py`.
- It must do the work itself. It must not run any other program and must not use `subprocess`, `ctypes` or `sqlite3`.

When your work is scored, `/app/legacy`, `/app/examples` and awk are removed, and only the `.py` files from `/app/port` are kept. The port is then started with third-party packages disabled and with the modules above blocked:

```
python3 -I -S <launcher> settlement.py <input_dir> <output_dir> <run_date>
```

## Checking your work

`/app/examples` has eight example runs. Each has an `input` directory, the `rundate`, the exit code in `rc`, and the legacy output in `expected`. `/app/run_examples.sh` runs your port on all of them and reports differences.

The examples are a smoke check. They do not exercise everything described below, and scoring uses other inputs.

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
| `control.ctl` | no | `KEY=VALUE` lines |

**`txn.dat`** is a raw log from the terminals and it is not clean. Expect all of the following, and match what the legacy pipeline does with each:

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

**`control.ctl`** may contain a line `LAST_SEQ=<digits>` with one to five digits, which may have leading zeros. The line may be absent or appear more than once.
