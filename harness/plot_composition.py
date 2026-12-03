"""Regenerate the token-composition figure used in the paper (paper/figs/fig2.png).

    python harness/plot_composition.py
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

EFF = ["off", "low", "medium", "high", "max"]

# Mean output tokens and the thinking share, measured on the two suites
# (see data/results.jsonl and data/codegen_all.json).
st_out = [785, 834, 830, 1142, 2029]
st_reason = [0, 823, 818, 1131, 2018]
cg_out = [183, 993, 826, 1040, 1828]
cg_reason = [0, 833, 654, 872, 1660]
st_cost = [0.253, 0.263, 0.263, 0.325, 0.502]
cg_cost = [0.039, 0.201, 0.168, 0.211, 0.368]

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "paper", "figs", "fig2.png")


def main():
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "axes.edgecolor": "#888888",
        "axes.linewidth": 0.8,
    })
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 3.6), dpi=200)
    x = np.arange(5)
    panels = [
        (st_out, st_reason, st_cost, "A  Single-turn suite"),
        (cg_out, cg_reason, cg_cost, "B  Code-generation suite"),
    ]
    for ax, (out, reason, cost, title) in zip(axes, panels):
        think = np.array(reason, dtype=float)
        answer = np.array(out, dtype=float) - think
        ax.bar(x, think, 0.6, label="thinking tokens", color="#4C72B0")
        ax.bar(x, answer, 0.6, bottom=think, label="visible answer tokens", color="#9ecae1")
        ax.set_xticks(x)
        ax.set_xticklabels(EFF)
        ax.set_ylabel("mean output tokens per call")
        ax.set_title(title, loc="left", fontweight="bold")
        ax.grid(axis="y", color="#e5e5e5", lw=0.6)
        ax.set_axisbelow(True)
        ax2 = ax.twinx()
        ax2.plot(x, cost, "o--", color="#C44E52", lw=1.3, ms=4)
        ax2.set_ylabel("USD per 1000 calls", color="#C44E52")
        ax2.tick_params(axis="y", colors="#C44E52")
        for i, v in enumerate(cost):
            ax2.annotate(f"${v:.3f}", (i, v), textcoords="offset points",
                         xytext=(0, 6), ha="center", fontsize=7, color="#C44E52")
        ax.set_ylim(0, max(out) * 1.18)
    axes[0].legend(loc="upper left", fontsize=7, frameon=False)
    fig.suptitle("Token composition and list price by reasoning-effort level",
                 fontsize=10.5, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    fig.savefig(OUT)
    print("saved", OUT)


if __name__ == "__main__":
    main()
