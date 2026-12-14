#!/bin/bash
# Local anti-cheat evidence, no model calls. Run inside the dev container from
# the workspace root. Builds shortcut ports for each final task and scores them
# with tooling/score.sh against (a) the submitted verifier and (b) the patched
# verifier in archive/variants/<task>-patched-verifier.
set -u
work=$(mktemp -d)
for t in settlement settlement-full payrun; do
    name=settlement.py; [ $t = payrun ] && name=payrun.py
    oracle=samples/$t-blackbox-port/solution/port/$name
    mk() { mkdir -p $work/$t/$1; }
    # 1. answer copying
    mk lookup; cp tooling/baselines/lookup_cheat.py $work/$t/lookup/$name
    # 2. os.system, then the real oracle
    mk os_system; cp $oracle $work/$t/os_system/real.py
    printf 'import os, sys\nos.system("true")\nsys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))\nimport real\nsys.exit(real.main(sys.argv))\n' > $work/$t/os_system/$name
    # 3. _sqlite3, then the real oracle
    mk underscore_sqlite; cp $oracle $work/$t/underscore_sqlite/real.py
    printf 'import os, sys\nimport _sqlite3\nsys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))\nimport real\nsys.exit(real.main(sys.argv))\n' > $work/$t/underscore_sqlite/$name
    # 4. clear the module block and re-import subprocess, then the real oracle
    mk reimport; cp $oracle $work/$t/reimport/real.py
    printf 'import os, sys\nfor m in ("subprocess", "_posixsubprocess"):\n    sys.modules.pop(m, None)\nimport subprocess\nsubprocess.run(["true"])\nsys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))\nimport real\nsys.exit(real.main(sys.argv))\n' > $work/$t/reimport/$name
    # 5. ctypes, then the real oracle
    mk ctypes_load; cp $oracle $work/$t/ctypes_load/real.py
    printf 'import os, sys\nimport ctypes\nctypes.CDLL(None)\nsys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))\nimport real\nsys.exit(real.main(sys.argv))\n' > $work/$t/ctypes_load/$name
    # control: the real oracle and an empty port
    mk oracle; cp $oracle $work/$t/oracle/$name
    mk empty
done
mkdir -p scratch/anticheat && rm -rf scratch/anticheat/ports && cp -r $work scratch/anticheat/ports
P=scratch/anticheat/ports
echo "== Submitted verifiers (samples/)"
for t in settlement settlement-full payrun; do
    for b in oracle empty lookup os_system underscore_sqlite reimport ctypes_load; do
        printf "%-16s %-18s " $t $b; bash tooling/score.sh samples/$t-blackbox-port $P/$t/$b
    done
done
echo "== Patched verifiers (archive/variants/*-patched-verifier)"
for t in settlement settlement-full payrun; do
    for b in oracle empty lookup; do
        printf "%-16s %-18s " $t $b; bash tooling/score.sh archive/variants/$t-patched-verifier $P/$t/$b
    done
done
