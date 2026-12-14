#!/usr/bin/env python3
"""parity_check.py [count] [first_seed]

Generates <count> inputs that cover the documented input range, runs each one
through NIGHTSETL (legacy-run) and through /app/port/settlement.py, and
reports every input where the exit code or any output byte differs.

Failing inputs are kept under /tmp/parity/<seed>/ with the legacy output in
legacy/ and the port's output in port/, so you can inspect them.
"""
import filecmp
import os
import random
import shutil
import subprocess
import sys

GEN = "/app/tools/gen.py"
PORT = "/app/port/settlement.py"
FEATURES = ["dirty_amount", "odd_type", "numeric_ids", "substring_holds", "month_edge", "cutoff_edge",
            "seq_octal", "nonascii_name", "plan_gaps", "fx_paths", "balance_edge", "chargebacks", "dups",
            "malformed", "float_ties", "cancel", "big", "suspended_closed", "no_newline", "recon_edge",
            "reserve_book"]
RARE = ["empty_merchants", "empty_fx", "reject_limit", "empty_txn", "empty_terms"]


def same_tree(a, b):
    if not os.path.isdir(a) or not os.path.isdir(b):
        return os.path.isdir(a) == os.path.isdir(b)
    c = filecmp.dircmp(a, b)
    if c.left_only or c.right_only or c.funny_files:
        return False
    _, mismatch, errors = filecmp.cmpfiles(a, b, c.common_files, shallow=False)
    if mismatch or errors:
        return False
    return all(same_tree(os.path.join(a, d), os.path.join(b, d)) for d in c.common_dirs)


def main(argv):
    count = int(argv[1]) if len(argv) > 1 else 50
    first = int(argv[2]) if len(argv) > 2 else random.randint(100000, 900000)
    bad = 0
    for seed in range(first, first + count):
        rnd = random.Random(seed)
        feats = ["all"] + rnd.sample(FEATURES, rnd.randint(0, 3))
        if rnd.random() < 0.05:
            feats.append(rnd.choice(RARE))
        base = "/tmp/parity/%d" % seed
        shutil.rmtree(base, ignore_errors=True)
        subprocess.run([sys.executable, GEN, base + "/input", str(seed)] + feats, check=True)
        with open(base + "/input/.rundate") as fh:
            rundate = fh.read().strip()
        os.remove(base + "/input/.rundate")
        lrc = subprocess.run(["legacy-run", base + "/input", base + "/legacy", rundate]).returncode
        prc = subprocess.run([sys.executable, PORT, base + "/input", base + "/port", rundate],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
        if lrc == prc and same_tree(base + "/legacy", base + "/port"):
            shutil.rmtree(base, ignore_errors=True)
        else:
            bad += 1
            print("DIFF seed %d run date %s features %s (exit legacy %d, port %d)" % (seed, rundate, " ".join(feats), lrc, prc))
    print("%d of %d inputs differ" % (bad, count))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
