"""Aggregate bench/results.jsonl into effort-level stats and a Pareto frontier."""
import json
import os
import statistics as st
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
_by_key = {}
with open(os.path.join(DATA, "results.jsonl"), encoding="utf-8") as f:
    for line in f:
        r = json.loads(line)
        if r.get("ok"):
            _by_key[(r["task"], r["effort"], r["rep"])] = r  # later runs win
ROWS = list(_by_key.values())

EFFORTS = ["none", "low", "medium", "high", "max"]
TASKS = []
for r in ROWS:
    if r["task"] not in TASKS:
        TASKS.append(r["task"])

by = defaultdict(list)
for r in ROWS:
    by[(r["task"], r["effort"])].append(r)

print("== per-task accuracy (n=%d reps)" % max(len(v) for v in by.values()))
hdr = "%-18s" % "task" + "".join("%9s" % e for e in EFFORTS)
print(hdr)
for t in TASKS:
    line = "%-18s" % t
    for e in EFFORTS:
        rs = by.get((t, e), [])
        line += "%9s" % ("%.0f%%" % (100 * sum(x["correct"] for x in rs) / len(rs)) if rs else "-")
    print(line)

print("\n== per-task mean reasoning tokens")
print("%-18s" % "task" + "".join("%9s" % e for e in EFFORTS))
for t in TASKS:
    line = "%-18s" % t
    for e in EFFORTS:
        rs = by.get((t, e), [])
        line += "%9s" % ("%.0f" % st.mean(x["reasoning"] for x in rs) if rs else "-")
    print(line)

print("\n== per-task mean output tokens (incl. thinking)")
print("%-18s" % "task" + "".join("%9s" % e for e in EFFORTS))
for t in TASKS:
    line = "%-18s" % t
    for e in EFFORTS:
        rs = by.get((t, e), [])
        line += "%9s" % ("%.0f" % st.mean(x["out"] for x in rs) if rs else "-")
    print(line)

print("\n== aggregate")
print("%-8s %8s %10s %10s %10s %10s %10s" % ("effort", "pass", "in_tok", "out_tok", "reason_tok", "lat_s", "cost/$1k"))
agg = {}
for e in EFFORTS:
    rs = [r for r in ROWS if r["effort"] == e]
    if not rs:
        continue
    p = sum(r["correct"] for r in rs) / len(rs)
    a = {
        "n": len(rs),
        "pass": p,
        "in": st.mean(r["in"] for r in rs),
        "out": st.mean(r["out"] for r in rs),
        "reason": st.mean(r["reasoning"] for r in rs),
        "lat": st.mean(r["latency"] for r in rs),
        "cost": st.mean(r["cost"] for r in rs),
    }
    agg[e] = a
    print("%-8s %7.1f%% %10.0f %10.0f %10.0f %10.1f %10.2f"
          % (e, 100 * p, a["in"], a["out"], a["reason"], a["lat"], a["cost"] * 1e3))

print("\n== Pareto (cost per task vs pass rate)")
pts = sorted(((a["cost"], a["pass"], e) for e, a in agg.items()))
best = -1
front = []
for c, p, e in pts:
    if p > best + 1e-9:
        front.append((c, p, e))
        best = p
for c, p, e in front:
    print("  %-7s $%.5f/task  pass %.1f%%  cost/task-solved~$%.5f" % (e, c, 100 * p, c / p if p else float("inf")))

json.dump(
    {"agg": agg, "front": [[c, p, e] for c, p, e in front],
     "tasks": TASKS, "efforts": EFFORTS,
     "per_task": {t: {e: {"pass": sum(x["correct"] for x in by.get((t, e), [])) / max(1, len(by.get((t, e), []))),
                        "out": st.mean([x["out"] for x in by.get((t, e), [])]) if by.get((t, e)) else 0,
                        "reason": st.mean([x["reasoning"] for x in by.get((t, e), [])]) if by.get((t, e)) else 0}
                    for e in EFFORTS} for t in TASKS}},
    open(os.path.join(DATA, "summary.json"), "w", encoding="utf-8"), indent=1)
