#!/bin/bash
# Verifier for settlement-blackbox-port. Reward is 1 only if every parity case passes.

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

# 2. Remove the client for the legacy host, the examples, and what a wrapper
#    could use to reach another implementation. The port itself runs with the
#    network, subprocesses, native libraries and SQLite blocked.
rm -rf /app/examples /app/port /app/tools
rm -f /usr/local/bin/legacy-run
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
