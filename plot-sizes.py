"""Plot the CSVs produced by summarize-sizes.py."""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


directory = Path(sys.argv[1])
summary = pd.read_csv(directory / "summary.csv")
runs = pd.read_csv(directory / "runs.csv")
sizes = [1, 5, 10]
layouts = ["1×24", "2×12", "4×6"]
plt.rcParams.update({
    "font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
    "axes.spines.left": False, "axes.edgecolor": "#cbd5e1", "axes.axisbelow": True,
    "text.color": "#142b42", "xtick.color": "#334155", "ytick.color": "#334155",
})

# Pair timings by group and repetition to show the spread across runs.
paired = runs.pivot(index=["size_m", "group", "repetition"], columns="parallel", values="batch_s")
fig, ax = plt.subplots(figsize=(9, 5.2))
fig.subplots_adjust(left=.085, bottom=.22, right=.94, top=.79)
fig.text(.08, .91, "Training speedup over four sequential fits", size=18, weight="bold")
fig.text(.08, .85, "Compact CPU placement   /   24 physical cores   /   300 rounds per fit")
for p, label, color in zip([1, 2, 4], layouts, ["#75859a", "#2563aa", "#00806b"]):
    line = summary[summary.parallel == p]
    ax.plot(line.size_m, line.speedup, "o-", color=color, lw=2.5, label=label)
    if p > 1:
        ax.scatter(paired.index.get_level_values("size_m"), paired[1] / paired[p],
                   color=color, alpha=.3, s=22, edgecolors="none")
ax.set_xticks(sizes, [f"{s}M" for s in sizes])
ax.set_xlim(.5, 10.5)
ax.set_ylim(bottom=.8)
ax.yaxis.set_major_formatter("{x:g}×")
ax.grid(axis="y", color="#e2e8f0")
ax.legend(loc="upper right", ncol=3, frameon=False)
fig.text(.08, .094, "Input rows per fit", weight="bold")
fig.text(.08, .035, "Lines use mean batch times. Faint dots show the nine paired comparisons per size.", size=10)
fig.savefig(directory / "speedup.png", dpi=180)

fig, axes = plt.subplots(1, 2, figsize=(12, 5.8))
fig.subplots_adjust(left=.07, right=.98, bottom=.26, top=.74, wspace=.2)
fig.text(.07, .92, "Cache fills by source", size=19, weight="bold")
fig.text(.07, .856, "Millions of fills per million training rows, counting all four fits   /   mean of three runs")
sources = [
    ("lcl_l2", "Local L2", "#98bddb"),
    ("int_cache", "Same CCD", "#00806b"),
    ("ext_cache_local", "Other CCD", "#7758a6"),
    ("mem_io_local", "Memory or I/O", "#dc782e"),
]
x = np.array([4 * i + j for i in range(3) for j in range(3)])
for ax, group, title in zip(axes, ["demand", "prefetch"], ["Demand fills", "Hardware prefetch fills"]):
    base = np.zeros(9)
    for source, label, color in sources:
        heights = summary[f"{group}_{source}_per_million"].to_numpy() / 1e6
        ax.bar(x, heights, bottom=base, label=label, color=color, width=.86)
        base += heights
    ax.set_xticks(x, layouts * 3, size=9)
    for i, size in enumerate(sizes):
        ax.text(4 * i + 1, -.17, f"{size}M rows", ha="center",
                transform=ax.get_xaxis_transform(), weight="bold")
    ax.set_title(title, loc="left", weight="bold")
    ax.grid(axis="y", color="#e2e8f0")
fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center",
           ncol=4, frameon=False, bbox_to_anchor=(.5, .045))
fig.text(.5, .02, "Counters include startup and data preparation. Each panel has its own vertical scale.",
         ha="center", size=10)
fig.savefig(directory / "fills.png", dpi=180)
