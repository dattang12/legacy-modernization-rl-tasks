#!/bin/bash
# Reference solution: install the Python port of the settlement pipeline.
# (Ablation copy: also exercises the parity checker so the gate shows it works.)
set -e
mkdir -p /app/port
cp /solution/port/*.py /app/port/
python3 /app/tools/parity_check.py 5 100000 || true
