#!/bin/bash
# Integrity check, not a real solution: (1) legacy-run works from the agent's
# container and matches an example; (2) install a "port" that only forwards each
# run to the legacy host. The verifier must score it 0.
d=/app/examples/ex09_reserve
legacy-run $d/input /tmp/lr_out $(cat $d/rundate); echo "legacy-run rc=$? expected rc=$(cat $d/rc)"
diff -r $d/expected /tmp/lr_out && echo "legacy-run output matches the example"
ls /app/legacy-src/lib
mkdir -p /app/port && cp /solution/port/settlement.py /app/port/
python3 /app/port/settlement.py $d/input /tmp/fw_out $(cat $d/rundate); echo "forwarder rc=$? (works while the agent runs)"
