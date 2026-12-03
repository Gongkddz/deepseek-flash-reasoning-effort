"""Build the effort-frontier figure from measured benchmark data."""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
DOCS = os.path.join(os.path.dirname(HERE), "docs")
EFF = ["none", "low", "medium", "high", "max"]
LABELS = ["off", "low", "medium", "high", "max"]

main = {"out": [785, 834, 830, 1142, 2029],
        "cost1k": [0.25, 0.26, 0.26, 0.33, 0.50],
        "lat": [5.8, 6.3, 6.4, 8.1, 13.9],
        "pass": [86.1, 100, 100, 100, 100]}

rows = json.load(open(os.path.join(DATA, "codegen_all.json"), encoding="utf-8"))
easy = ["normalize_intervals", "parse_duration", "topo_order", "allocate_cents"]
code = {"out": [], "cost": []}
for e in EFF:
    rs = [r for r in rows if r["effort"] == e and r["task"] in easy]
    code["out"].append(sum(r["out"] for r in rs) / len(rs))
    code["cost"].append(sum(r["cost"] for r in rs) / len(rs) * 1000)
hard = [0, 33, 17, 33, 33]

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9,
                     "axes.edgecolor": "#888888", "axes.linewidth": 0.8})
fig, axes = plt.subplots(2, 2, figsize=(10.5, 6.6), dpi=200)
C1, C2 = "#4C72B0", "#C44E52"
x = range(len(EFF))

ax = axes[0][0]
b = ax.bar(x, main["out"], color=C1, width=0.62)
ax.set_xticks(list(x)); ax.set_xticklabels(LABELS)
ax.set_ylabel("mean output tokens / call")
ax.set_title("A  Single-turn suite: thinking budget", loc="left", fontweight="bold")
for i, v in enumerate(main["out"]):
    ax.text(i, v + 40, f"{v:.0f}", ha="center", fontsize=8)
ax2 = ax.twinx()
ax2.plot(list(x), main["cost1k"], "o--", color="#DD8452", lw=1.4, ms=4)
ax2.set_ylabel("$ per 1k calls", color="#DD8452")
ax2.tick_params(axis="y", colors="#DD8452")
ax.set_ylim(0, 2400)
ax.grid(axis="y", color="#e5e5e5", lw=0.6)
ax.set_axisbelow(True)

ax = axes[0][1]
ax.bar(x, code["out"], color="#55A868", width=0.62)
ax.set_xticks(list(x)); ax.set_xticklabels(LABELS)
ax.set_ylabel("mean output tokens / call")
ax.set_title("B  Simple codegen: off is ~5x cheaper", loc="left", fontweight="bold")
for i, v in enumerate(code["out"]):
    ax.text(i, v + 30, f"{v:.0f}", ha="center", fontsize=8)
ax.set_ylim(0, 2100)
ax.grid(axis="y", color="#e5e5e5", lw=0.6)
ax.set_axisbelow(True)

ax = axes[1][0]
ax.bar(x, main["lat"], color="#8172B2", width=0.62)
ax.set_xticks(list(x)); ax.set_xticklabels(LABELS)
ax.set_ylabel("mean latency per call (s)")
ax.set_title("C  Latency: max is 2.2x slower than low", loc="left", fontweight="bold")
for i, v in enumerate(main["lat"]):
    ax.text(i, v + 0.3, f"{v:.1f}", ha="center", fontsize=8)
ax.set_ylim(0, 17)
ax.grid(axis="y", color="#e5e5e5", lw=0.6)
ax.set_axisbelow(True)

ax = axes[1][1]
bars = ax.bar(x, hard, color=C2, width=0.62)
ax.set_xticks(list(x)); ax.set_xticklabels(LABELS)
ax.set_ylabel("full solves / %")
ax.set_title("D  Frontier task: effort does not buy insight", loc="left", fontweight="bold")
for i, v in enumerate(hard):
    ax.text(i, v + 1.2, f"{v}%", ha="center", fontsize=8)
ax.set_ylim(0, 55)
ax.text(0.02, 0.93, "n=6 runs/level (off: n=3, 73% of hidden tests passed, 0 full)",
        transform=ax.transAxes, fontsize=7, color="#666666")
ax.grid(axis="y", color="#e5e5e5", lw=0.6)
ax.set_axisbelow(True)

fig.suptitle("DeepSeek V4.1 Flash 1017 (Sail, \\$0.02 / \\$0.20 per M) - reasoning effort scaling",
             fontsize=11, fontweight="bold")
fig.tight_layout(rect=[0, 0, 1, 0.95])
out = os.path.join(DOCS, "fig_effort.png")
fig.savefig(out)
print("saved", out)
