"""Shared plotting style, colours and small statistics helpers for the experiments."""
from __future__ import annotations

from math import sqrt
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
FIG, IMG = ROOT / "paper" / "figures", ROOT / "docs" / "img"

# One palette, used everywhere. Semantic colours first, then neutrals.
C = {"ok": "#15803d", "bad": "#dc2626", "blue": "#2563eb", "amber": "#d97706",
     "violet": "#7c3aed", "teal": "#0d9488", "grey": "#94a3b8", "ink": "#0f172a",
     "mute": "#64748b", "line": "#e2e8f0", "paper": "#ffffff"}


def style():
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 8.5, "axes.titlesize": 9.5,
        "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.labelcolor": C["ink"],
        "axes.edgecolor": C["mute"], "axes.linewidth": .7, "axes.spines.top": False,
        "axes.spines.right": False, "axes.grid": True, "grid.color": C["line"], "grid.linewidth": .6,
        "xtick.color": C["mute"], "ytick.color": C["mute"], "text.color": C["ink"],
        "legend.frameon": False, "legend.fontsize": 8, "figure.dpi": 110,
        "savefig.bbox": "tight", "savefig.pad_inches": .06, "pdf.fonttype": 42,
        "figure.constrained_layout.use": True, "mathtext.default": "regular"})


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    IMG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.pdf", metadata={"CreationDate": None})
    fig.savefig(IMG / f"{name}.png", dpi=200)
    plt.close(fig)


def wilson(k: int, n: int, z: float = 1.96):
    """Wilson score interval for a binomial proportion; returns (low, high)."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, centre - half), min(1.0, centre + half))


def panel(ax, tag):
    """Prefix the panel letter to the (left-aligned) title so it can never overlap it."""
    t = ax.get_title(loc="left")
    ax.set_title(f"{tag}   {t}" if t else tag, loc="left")
