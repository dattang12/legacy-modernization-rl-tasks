#!/usr/bin/env python3
"""Summarise Harbor trials for the audit and the write-up.

usage: python tooling/audit.py <jobs dir or job dir> [...] [--csv out.csv]

For every trial: task, agent, reward, exception, steps, tool calls, agent
minutes, cost, tokens, hidden cases passed and failed, and the behaviour tags
of the failed cases (the tags come from each case's `tags` file, read from the
task's tests/cases directory when it can be found).
"""
import csv
import glob
import json
import os
import re
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def parse_ts(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def case_tags(task_path, case):
    for base in (os.path.join(ROOT, task_path), os.path.join(ROOT, "samples", os.path.basename(task_path)),
                 os.path.join(ROOT, "archive", "variants", os.path.basename(task_path))):
        p = os.path.join(base, "tests", "cases", case, "tags")
        if os.path.isfile(p):
            return open(p, encoding="utf-8").read().split()
    return []


def trial_rows(paths):
    for p in paths:
        for res in sorted(glob.glob(os.path.join(p, "**", "result.json"), recursive=True)):
            tdir = os.path.dirname(res)
            r = json.load(open(res, encoding="utf-8"))
            if "trial_name" not in r:
                continue
            ar = r.get("agent_result") or {}
            ex = r.get("exception_info") or {}
            agent = (r.get("agent_info") or {}).get("name")
            task = (r.get("task_id") or {}).get("path") or r.get("task_name")
            steps = tools = None
            tp = os.path.join(tdir, "agent", "trajectory.json")
            if os.path.isfile(tp):
                tr = json.load(open(tp, encoding="utf-8"))
                st = tr.get("steps", [])
                steps = len(st)
                tools = sum(len(s.get("tool_calls") or []) for s in st)
            ae = r.get("agent_execution") or {}
            a0, a1 = parse_ts(ae.get("started_at")), parse_ts(ae.get("finished_at"))
            minutes = round((a1 - a0).total_seconds() / 60, 1) if a0 and a1 else None
            passed = failed = None
            fcases, ftags = [], {}
            so = os.path.join(tdir, "verifier", "test-stdout.txt")
            if os.path.isfile(so):
                out = open(so, encoding="utf-8", errors="ignore").read()
                m = re.search(r"(\d+) passed", out)
                passed = int(m.group(1)) if m else 0
                m = re.search(r"(\d+) failed", out)
                failed = int(m.group(1)) if m else 0
                fcases = re.findall(r"^FAILED \S*test_parity\[(\w+)\[", out, re.M)
                for c in fcases:
                    for t in case_tags(task, c):
                        ftags[t] = ftags.get(t, 0) + 1
            reward = ((r.get("verifier_result") or {}).get("rewards") or {}).get("reward")
            yield dict(job=os.path.basename(os.path.dirname(tdir)), trial=os.path.basename(tdir), task=task,
                       agent=agent, reward=reward, exception=ex.get("exception_type"), steps=steps, tool_calls=tools,
                       agent_min=minutes, cost_usd=round(ar.get("cost_usd") or 0, 2) if ar.get("cost_usd") else None,
                       in_tok=ar.get("n_input_tokens"), out_tok=ar.get("n_output_tokens"), passed=passed,
                       failed=failed, failed_cases=" ".join(fcases),
                       failed_tags=" ".join("%s:%d" % kv for kv in sorted(ftags.items(), key=lambda kv: -kv[1])))


def main(argv):
    out_csv = None
    if "--csv" in argv:
        i = argv.index("--csv")
        out_csv = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    rows = list(trial_rows(argv[1:] or [os.path.join(ROOT, "jobs")]))
    cols = ["job", "trial", "agent", "reward", "exception", "steps", "tool_calls", "agent_min", "cost_usd",
            "passed", "failed", "failed_cases", "failed_tags"]
    for r in rows:
        print(" | ".join("%s" % ("" if r[c] is None else r[c]) for c in cols))
    model = [r for r in rows if r["agent"] not in ("oracle", "nop")]
    if model:
        by_task = {}
        for r in model:
            by_task.setdefault(r["task"], []).append(r)
        print()
        for t, rs in sorted(by_task.items()):
            scored = [r for r in rs if r["reward"] is not None]
            p = sum(1 for r in scored if r["reward"] == 1.0)
            steps = sorted(r["steps"] for r in rs if r["steps"] is not None)
            med = steps[len(steps) // 2] if steps else None
            print("%s: %d trials, pass@1 %s, median steps %s, cost $%.2f" % (
                t, len(rs), "%d/%d" % (p, len(scored)) if scored else "-", med,
                sum(r["cost_usd"] or 0 for r in rs)))
    if out_csv:
        with open(out_csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) if rows else cols)
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    main(sys.argv)
