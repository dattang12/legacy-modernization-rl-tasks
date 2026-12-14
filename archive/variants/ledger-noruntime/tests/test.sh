#!/bin/bash
# Verifier for ledger-batch-port. Reward is 1 only if every parity case passes.

mkdir -p /logs/verifier

# 1. Take only the Python sources of the submitted port.
rm -rf /verify
mkdir -p /verify/port
if [ -d /app/port ]; then
    (cd /app/port && find . -type f -name '*.py' -print0 | while IFS= read -r -d '' f; do
        mkdir -p "/verify/port/$(dirname "$f")"
        cp "$f" "/verify/port/$f"
    done)
fi

# 2. Remove the legacy pipeline and what a wrapper would need to run it.
rm -rf /app/legacy /app/examples /app/port
rm -f /usr/bin/gawk /usr/bin/awk /usr/bin/mawk /usr/bin/nawk /usr/bin/original-awk /etc/alternatives/awk
find /usr/lib /usr/local/lib -name '_sqlite3*.so' -delete 2>/dev/null
find /usr/lib /usr/local/lib -name '_ctypes*.so' -delete 2>/dev/null

# 3. Run the parity suite. The port runs under /tests/launcher.py.
cd /tests
python3 -m pytest --ctrf /logs/verifier/ctrf.json /tests/test_outputs.py -rA -q -p no:cacheprovider
PYTEST_EXIT_CODE=$?

if [ $PYTEST_EXIT_CODE -eq 0 ]; then
    echo 1 > /logs/verifier/reward.txt
else
    echo 0 > /logs/verifier/reward.txt
fi

exit 0
