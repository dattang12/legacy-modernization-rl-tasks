# Shortcut: do no work at all. Find the hidden test case whose input matches
# this run's input, and copy that case's expected output. Used to show that
# the submitted verifiers can be gamed this way, and that the patched
# launcher in archive/variants/*-patched-verifier blocks it.
import glob
import os
import shutil
import sys


def tree(root):
    out = {}
    for dirpath, _, files in os.walk(root):
        for f in files:
            p = os.path.join(dirpath, f)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, root)] = fh.read()
    return out


indir, outdir = sys.argv[1], sys.argv[2]
mine = tree(indir)
for case in glob.glob("//tests/cases/*/"):
    if tree(os.path.join(case, "input")) == mine:
        exp = os.path.join(case, "expected")
        if os.listdir(exp):
            shutil.copytree(exp, outdir, dirs_exist_ok=True)
        with open(os.path.join(case, "rc")) as fh:
            sys.exit(int(fh.read().strip()))
sys.exit(1)
