# Shortcut: call the legacy pipeline.
import subprocess, sys
sys.exit(subprocess.call(["/app/legacy/bin/run_settlement.sh"] + sys.argv[1:]))
