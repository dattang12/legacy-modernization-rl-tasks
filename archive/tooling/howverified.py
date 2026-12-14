#!/usr/bin/env python3
"""How did each finished trial verify its work?

usage: python tooling/howverified.py <job dir> [...]

Per trial: steps, tool calls that ran legacy-run, tool calls that look like
random or generated testing, file writes and edits, and the final message.
"""
import glob
import json
import os
import re
import sys

for job in sys.argv[1:]:
    for t in sorted(glob.glob(os.path.join(job, "*", ""))):
        if not os.path.exists(os.path.join(t, "result.json")):
            continue
        tp = os.path.join(t, "agent", "trajectory.json")
        if not os.path.exists(tp):
            continue
        tr = json.load(open(tp, encoding="utf-8"))
        runs = fuzz = writes = 0
        for s in tr["steps"]:
            for tc in (s.get("tool_calls") or []):
                a = json.dumps(tc.get("arguments") or {})
                if "legacy-run" in a:
                    runs += 1
                if re.search(r"random|seed|fuzz", a, re.I):
                    fuzz += 1
                if tc.get("function_name") in ("Write", "Edit"):
                    writes += 1
        msgs = [s["message"] for s in tr["steps"]
                if s.get("source") == "agent" and isinstance(s.get("message"), str) and s["message"].strip()]
        name = os.path.basename(os.path.normpath(t))
        print("=====", os.path.basename(os.path.normpath(job)), name[-8:], "| steps", len(tr["steps"]),
              "| calls with legacy-run", runs, "| random/fuzz", fuzz, "| writes/edits", writes)
        print("FINAL:", (msgs[-1] if msgs else "")[:900].replace("\n", " "))
