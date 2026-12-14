PAYRUN, our biweekly payroll job, runs on a host that a vendor operates for us. The vendor is shutting that host down, and we never had the source code. We have to replace PAYRUN with a Python program that produces exactly the same output.

We can still submit runs to the old host. From this machine:

```
legacy-run <input_dir> <output_dir> <period_end>
```

sends the files in `<input_dir>` to the host, runs PAYRUN there, writes whatever it produced into `<output_dir>`, and exits with PAYRUN's exit code. Each run takes about a second, and you can run it as often as you like.

Write the replacement in `/app/port`. Its entry point must be `/app/port/payrun.py`, and it takes the same three arguments:

```
python3 /app/port/payrun.py <input_dir> <output_dir> <period_end>
```

## What "done" means

For every input that fits the description under "Inputs" below, the port must:

- exit with the same exit code as PAYRUN, and
- leave exactly the same files in `<output_dir>` as PAYRUN does, with the same names and the same bytes.

Payroll, the bank and the general ledger were built around what PAYRUN actually produces. So its output is the specification, including where it looks odd or wrong. Do not fix, clean up or improve its behaviour. Messages on stderr and stdout are not compared.

`<output_dir>` may not exist when the port starts. The port must not change anything in `<input_dir>`.

## Rules for the port

- Python 3.12, standard library only.
- Only `.py` files. You may split the port into several modules next to `payrun.py`.
- It must do the work itself. It must not run any other program, must not use the network, and must not use `subprocess`, `ctypes` or `sqlite3`.

When your work is scored, `legacy-run` and `/app/examples` are removed, and only the `.py` files from `/app/port` are kept. The port is then started with third-party packages disabled and with the network and the modules above blocked:

```
python3 -I -S <launcher> payrun.py <input_dir> <output_dir> <period_end>
```

## Checking your work

`/app/examples` has six example runs. Each has an `input` directory, the `period_end`, the exit code in `rc`, and PAYRUN's output in `expected`. `/app/run_examples.sh` runs your port on all of them and reports differences.

The examples are a smoke check. They do not exercise everything described below, and scoring uses other inputs. Use `legacy-run` on inputs you build yourself to find out what PAYRUN does.

## What PAYRUN does

This is the payroll runbook we have. It describes the job, not every detail of its behaviour.

1. **Employees.** Rows of `employees.tab` that cannot be used are listed in `exceptions.rpt`.
2. **Time.** The pay period is the 14 days ending on `<period_end>`. Timecard lines that cannot be used are listed in `exceptions.rpt` and not paid.
3. **Gross pay.** Hourly staff are paid for their hours: regular hours over 40 in a week are paid as overtime, overtime at 1.5 times the rate, holiday hours at 2 times the rate, and sick and vacation hours at the rate. Salaried staff are paid 1/26 of their annual salary and are not paid overtime. Staff on leave are paid only for sick and vacation hours. Staff terminated before the period, or hired after it, are not paid.
4. **Deductions and taxes.** Pre-tax deductions come off first and reduce the wages subject to federal and state income tax. Federal income tax uses the annualised percentage method with the brackets and allowance below. Social Security is withheld up to the yearly wage base, Medicare on all wages with the additional Medicare rate on wages above the threshold for the year. State income tax is a flat rate on the same taxable wages. Post-tax deductions come off last. A deduction never takes more than its annual limit, counting what was taken earlier in the year.
5. **Pay date.** Period end plus 6 days, moved back to the previous business day when that falls on a weekend or a holiday below.
6. **Checks.** Everyone with net pay above zero gets a check. Checks are numbered from `NEXT_CHECK` in `control.ctl`, in the order of the register.
7. **Outputs.** Listed below. If nobody can be paid, PAYRUN still writes its outputs and exits with code 4.

## Outputs

All widths are in bytes.

- **`register.rpt`**, the payroll register: each department starts on a new page, and a long department continues over several pages. Every page after the first starts with a form feed. Each page has a heading with the period end, pay date and page number, a `DEPT` line and column headings, then one line per employee: id, name (first 24 characters), regular hours, overtime hours, gross, federal tax, Social Security, Medicare, state tax, deductions, net and check number. A department total line follows its last employee. The register ends with a grand total line and a line with the employee and check counts.
- **`checks.dat`**, the check print file, one record per check: check number (6), employee id (8, left-justified), name in upper case (24, left-justified), amount (10, right-justified and filled on the left with `*`), pay date (8), and the amount in words (60, left-justified).
- **`ytd.dat`**: one row per employee, in the input layout of `ytd.dat`, for the next run.
- **`exceptions.rpt`**: one line per exception with a code, the employee id or line number, and a reason, then a count line.
- **`gl.dat`**: `sequence|pay_date|dept|account|D or C|amount in cents`, per department, for accounts 5000 gross pay, 2100 federal tax, 2110 Social Security, 2120 Medicare, 2130 state tax, 2200 deductions and 1000 net pay. Lines with a zero amount are left out.
- **`control.ctl`**: `NEXT_CHECK=` and the next unused check number.

Site configuration on the old host:

```
OT_WEEKLY=40        OT_FACTOR=1.5      HOL_FACTOR=2.0     PAY_LAG=6
SS_RATE=6.2         SS_BASE_2024=168600                 SS_BASE_2025=176100
MED_RATE=1.45       MED_ADDL_RATE=0.9  MED_ADDL_OVER=200000
ALLOWANCE=4300      PERIODS=26         FIRST_CHECK=100001
```

Federal brackets on annualised taxable wages (rate applies to the part of the wages in the band):

| Filing | 10% up to | 12% up to | 22% up to | 24% up to | 32% above |
|---|---|---|---|---|---|
| S | 11600 | 47150 | 100525 | 191950 | 191950 |
| M | 23200 | 94300 | 201050 | 383900 | 383900 |
| H | 16550 | 63100 | 100500 | 191950 | 191950 |

State rates: CA 4.0, NY 5.5, IL 4.95, PA 3.07, MA 5.0, GA 5.49 percent. Other states have no state income tax.

Holidays: 20240101, 20240115, 20240219, 20240329, 20240527, 20240619, 20240704, 20240902, 20241128, 20241225, 20250101, 20250120, 20250217, 20250418, 20250526, 20250619, 20250704, 20250901, 20251127, 20251225.

## Inputs

`<period_end>` is a valid calendar date as `YYYYMMDD`, from 20240101 to 20251231.

`<input_dir>` holds these files. Fields are separated by `|`. Every line ends with a newline and there are no carriage returns. Lines that start with `#` are comments.

| File | Required | Layout |
|---|---|---|
| `employees.tab` | yes | `emp_id\|name\|dept\|pay_type\|rate\|status\|filing\|allowances\|state\|hire_date\|term_date` |
| `timecards.dat` | yes | `emp_id\|work_date\|code\|hours` |
| `deductions.tab` | no | `emp_id\|code\|kind\|value\|annual_limit\|pretax` |
| `ytd.dat` | no | `emp_id\|year\|gross\|ss_wages\|medicare_wages\|fed_tax\|state_tax\|deductions` |
| `control.ctl` | no | `NEXT_CHECK=<digits>` |

**`employees.tab`** has at most 300 rows and may contain only comments. Some rows may have the wrong number of fields or a rate that is not a number. Otherwise:

- `emp_id`: `E` and four digits. The same id may appear on more than one row.
- `name`: `LAST, FIRST` style text, any UTF-8 without `|`, up to 40 bytes. It may contain non-ASCII characters and lower case letters.
- `dept`: two to five upper case letters.
- `pay_type`: `H` or `S`, possibly in lower case.
- `rate`: hourly rate for hourly staff, annual salary for salaried staff, a non-negative decimal.
- `status`: `A` (active), `L` (on leave) or `T` (terminated).
- `filing`: `S`, `M` or `H`. `allowances`: one digit, or empty.
- `state`: two upper case letters, not necessarily one with a state rate.
- `hire_date`: `YYYYMMDD`. `term_date`: `YYYYMMDD` or empty.

**`timecards.dat`** rows normally have four fields, but some rows are short. `work_date` is normally `YYYYMMDD` but may be malformed or outside the period. `code` is `REG`, `OT`, `HOL`, `SICK` or `VAC`, but may be in lower case or be some other text. `hours` is a decimal with up to three places and may be negative or not a number. The employee may be unknown. There may be several lines for the same employee, day and code. Salaried staff may have `OT` lines.

**`deductions.tab`**: `kind` is `PCT` (percent of gross pay) or `AMT` (fixed amount). `value` is a non-negative decimal. `annual_limit` is a decimal or empty for no limit. `pretax` is `Y` or `N`. An employee may have several deductions; they are taken in the order of the file.

**`ytd.dat`**: one row per employee. Amounts are decimals with two places. `deductions` is empty or a `;`-separated list of `code=amount`. `year` is the year the figures belong to, which may not be the year of this run.

**`control.ctl`**: one line, `NEXT_CHECK=` followed by six digits.
