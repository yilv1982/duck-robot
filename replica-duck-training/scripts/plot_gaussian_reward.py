"""Plot the Gaussian reward kernel r=exp(-eps^2/sigma^2) and its slope.

Input : none (analytic curves).
Output: docs/figures/gaussian-reward-slope.png
Run   : python scripts/plot_gaussian_reward.py

The figure is referenced by docs/forward-training.md, section "高斯奖励形式".
x axis is normalized error x = eps/sigma; a secondary axis shows eps in m/s for
the forward task (sigma = 0.30 m/s).
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import MultipleLocator

SIGMA = 0.30  # m/s, forward task (FORWARD_TRACK_STD)
OUT = Path(__file__).resolve().parents[1] / "docs" / "figures" / "gaussian-reward-slope.png"

plt.rcParams.update(
    {
        "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
        "axes.unicode_minus": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "font.size": 10.5,
    }
)

x = np.linspace(-3.0, 3.0, 2001)
r = np.exp(-(x**2))
dr = -2.0 * x * np.exp(-(x**2))
peak_x = 1.0 / np.sqrt(2.0)
peak_dr = np.sqrt(2.0 / np.e)  # 0.8578
r_at_peak = np.exp(-0.5)  # 0.6065

fig, (ax, ax2) = plt.subplots(
    1, 2, figsize=(11.6, 4.7), gridspec_kw={"width_ratios": [1.18, 1.0]}
)

# ---------------- (a) kernel and slope ----------------
ax.axhline(0.0, color="0.55", lw=0.8, zorder=1)
ax.plot(x, r, color="#1f77b4", lw=2.4, zorder=3)
ax.plot(x, dr, color="#d62728", lw=2.4, zorder=3)

ax.plot([peak_x, peak_x], [-peak_dr, r_at_peak], ls=(0, (2, 2)), color="0.35", lw=1.0, zorder=2)
ax.plot([peak_x], [r_at_peak], "o", ms=6, color="#1f77b4", zorder=4)
ax.plot([peak_x], [-peak_dr], "o", ms=6, color="#d62728", zorder=4)

ax.annotate(
    "峰值 $|dr/dx|=0.858$  @ $x=0.707$",
    xy=(peak_x, -peak_dr),
    xytext=(1.52, -0.88),
    fontsize=9.5,
    color="#d62728",
    va="center",
    arrowprops=dict(arrowstyle="-", color="#d62728", lw=0.9),
)
ax.annotate(
    "$r=0.607$（该点也是拐点）",
    xy=(peak_x, r_at_peak),
    xytext=(1.35, 0.78),
    fontsize=9.5,
    color="#1f77b4",
    arrowprops=dict(arrowstyle="-", color="#1f77b4", lw=0.9),
)
ax.annotate(
    "$r(1)=1/e=0.368$",
    xy=(1.0, np.exp(-1.0)),
    xytext=(1.55, 0.42),
    fontsize=9,
    color="0.35",
    arrowprops=dict(arrowstyle="-", color="0.55", lw=0.8),
)

ax.text(-2.92, 0.90, "$r(x)=e^{-x^{2}}$", color="#1f77b4", fontsize=12)
ax.text(-2.92, -0.36, "$dr/dx=-2x\\,e^{-x^{2}}$", color="#d62728", fontsize=12)

ax.set_xlim(-3.0, 3.0)
ax.set_ylim(-1.05, 1.08)
ax.set_xlabel("归一化误差 $x=\\varepsilon/\\sigma$")
ax.set_ylabel("$r$   与   $dr/dx$")
ax.xaxis.set_major_locator(MultipleLocator(1))
ax.grid(axis="x", color="0.92", lw=0.8)
ax.set_title("(a) 高斯核与它的斜率", loc="left", fontsize=11.5)

secax = ax.secondary_xaxis(
    "top", functions=(lambda t: t * SIGMA, lambda eps: eps / SIGMA)
)
secax.set_xlabel(f"误差 $\\varepsilon$ (m/s)，$\\sigma$={SIGMA:.2f}", fontsize=9.5)
secax.tick_params(labelsize=9)

# ---------------- (b) |slope|, bimodal ----------------
ax2.fill_between(x, 0, np.abs(dr), color="#d62728", alpha=0.18, zorder=2)
ax2.plot(x, np.abs(dr), color="#d62728", lw=2.2, zorder=3)
for s in (-1, 1):
    ax2.axvline(s * peak_x, ls=(0, (2, 2)), color="0.4", lw=1.0, zorder=1)
    ax2.plot([s * peak_x], [peak_dr], "o", ms=5, color="#d62728", zorder=4)
    ax2.annotate(
        "0.858",
        xy=(s * peak_x, peak_dr),
        xytext=(s * peak_x + (0.12 if s > 0 else -0.42), 0.86),
        fontsize=9.5,
        color="#d62728",
    )
ax2.annotate(
    "$x=0$：无拉力",
    xy=(0.0, 0.0),
    xytext=(-0.45, 0.30),
    fontsize=9.5,
    color="0.3",
    arrowprops=dict(arrowstyle="-", color="0.5", lw=0.8),
)
ax2.text(
    0.0, 0.99, "双峰：误差太小或太大，拉力都弱",
    ha="center", va="top", fontsize=9, color="0.3",
)

ax2.set_xlim(-3.0, 3.0)
ax2.set_ylim(0.0, 1.0)
ax2.set_xlabel("归一化误差 $x=\\varepsilon/\\sigma$")
ax2.set_ylabel("$|dr/dx|$")
ax2.xaxis.set_major_locator(MultipleLocator(1))
ax2.grid(axis="y", color="0.92", lw=0.8)
ax2.set_title("(b) 斜率绝对值：双峰，不是高斯", loc="left", fontsize=11.5)

fig.suptitle(
    "高斯奖励核 $r=\\exp(-\\varepsilon^{2}/\\sigma^{2})$ 及其斜率（归一化，$\\sigma$=0.30 m/s）",
    fontsize=13,
    y=0.995,
)
fig.tight_layout(rect=(0, 0, 1, 0.94))

OUT.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT, dpi=200, facecolor="white")
print(f"written: {OUT}")
