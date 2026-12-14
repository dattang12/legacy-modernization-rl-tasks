#!/bin/bash
#
# NIGHTSETL - nightly merchant settlement
#
# usage: run_settlement.sh <indir> <outdir> <rundate YYYYMMDD>
#
# 2009-03-02 jk   initial version
# 2011-08-19 jk   fx split out of the fee step
# 2013-01-07 mro  reserve and carry forward
# 2014-06-30 mro  holds list
# 2016-11-11 dpa  file sequence in pay file header (ops req 4471)
# 2018-02-05 dpa  deferred file for post-cutoff items
# 2019-09-23 lh   terminal reconciliation, scheme mix
# 2021-04-12 lh   statements, GL journal, aging (finance req 118)
# 2022-10-03 sk   reserve ledger and releases, dispute book
# 2023-06-19 sk   VAT on fees, risk alerts, monthly minimum fee
#
BASE=$(cd "$(dirname "$0")/.." && pwd)
export LC_ALL=C
export TZ=UTC

INDIR=$1
OUTDIR=$2
RUNDATE=$3

if [ -z "$INDIR" ] || [ -z "$OUTDIR" ] || [ -z "$RUNDATE" ]; then
    echo "usage: run_settlement.sh <indir> <outdir> <rundate>" >&2
    exit 2
fi
if [ ! -d "$INDIR" ]; then
    echo "run_settlement: no such input dir $INDIR" >&2
    exit 2
fi

for f in txn.dat merchants.tab plans.tab fx.tab; do
    if [ ! -f "$INDIR/$f" ]; then
        echo "run_settlement: missing $f" >&2
        exit 3
    fi
done

mkdir -p "$OUTDIR"
WORK=$(mktemp -d /tmp/setl.XXXXXX)
trap 'rm -rf "$WORK"' EXIT

set -a
. "$BASE/etc/settle.conf"
set +a
export BASE INDIR OUTDIR RUNDATE WORK

# optional inputs
if [ -f "$INDIR/balances.dat" ]; then
    cp "$INDIR/balances.dat" "$WORK/balances.dat"
else
    : > "$WORK/balances.dat"
fi
if [ -f "$INDIR/holds.lst" ]; then
    cp "$INDIR/holds.lst" "$WORK/holds.lst"
else
    : > "$WORK/holds.lst"
fi

# file sequence
LAST_SEQ=0
if [ -f "$INDIR/control.ctl" ]; then
    LAST_SEQ=$(grep '^LAST_SEQ=' "$INDIR/control.ctl" | tail -1 | cut -d= -f2)
fi
SEQ=$(( LAST_SEQ + 1 ))
export SEQ

# value date = next business day
VDATE=$(date -d "$RUNDATE +1 day" +%Y%m%d)
while :; do
    dow=$(date -d "$VDATE" +%u)
    if [ "$dow" -ge 6 ] || grep -q "^$VDATE" "$BASE/etc/holidays.lst"; then
        VDATE=$(date -d "$VDATE +1 day" +%Y%m%d)
    else
        break
    fi
done
export VDATE

"$BASE/bin/10_ingest.sh" || exit 1
read NOK NREJ NDEF < "$WORK/ingest.cnt"
if [ "$NREJ" -gt "$REJECT_LIMIT" ]; then
    sort -t'|' -k2,2 -k1,1n "$WORK/rej.tmp" > "$OUTDIR/rejects.rpt"
    echo "run_settlement: reject limit exceeded ($NREJ) - run abandoned" >&2
    exit 4
fi

"$BASE/bin/20_pair.sh"   || exit 1
"$BASE/bin/25_recon.sh"  || exit 1
"$BASE/bin/30_fx.sh"     || exit 1
"$BASE/bin/40_fees.sh"   || exit 1
"$BASE/bin/45_scheme.sh" || exit 1
"$BASE/bin/50_net.sh"    || exit 1
"$BASE/bin/52_reserve.sh" || exit 1
"$BASE/bin/54_disputes.sh" || exit 1
"$BASE/bin/55_stmt.sh"   || exit 1
"$BASE/bin/60_report.sh" || exit 1
"$BASE/bin/56_vat.sh"    || exit 1
"$BASE/bin/57_gl.sh"     || exit 1
"$BASE/bin/58_aging.sh"  || exit 1
"$BASE/bin/66_alerts.sh" || exit 1
"$BASE/bin/68_monthend.sh" || exit 1

printf "LAST_SEQ=%04d\n" "$SEQ" > "$OUTDIR/control.ctl"
exit 0
