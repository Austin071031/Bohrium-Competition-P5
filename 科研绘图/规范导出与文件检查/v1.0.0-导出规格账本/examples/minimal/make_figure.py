"""Synthetic example figure for export-spec-ledger.

The data below is invented for the example and carries no scientific meaning.
Import this module and call make_figure() to obtain a matplotlib Figure.
"""
import numpy as np
import matplotlib.pyplot as plt


def make_figure():
    x = np.linspace(0.0, 10.0, 101)
    signal = 1.0 + 0.35 * np.sin(x) + 0.06 * np.cos(3.0 * x)
    envelope = 1.0 + 0.40 * np.exp(-0.25 * x)

    fig, ax = plt.subplots(figsize=(4.8, 3.6))
    ax.fill_between(x, 1.0 - 0.25 * np.exp(-0.3 * x), envelope,
                    color="#9ecae1", alpha=0.35, linewidth=0,
                    label="synthetic envelope")
    ax.plot(x, signal, color="#1f77b4", linewidth=1.6,
            label=r"signal ($\alpha$, arb. u.)")
    ax.plot(x, envelope, color="#d62728", linewidth=1.2, linestyle="--",
            label="envelope")
    ax.scatter(x[::10], signal[::10], s=16, color="#2ca02c", zorder=4,
               label="synthetic samples")
    ax.set_xlabel(r"position $x$ (mm), phase $\delta$")
    ax.set_ylabel(r"normalised response ($\mu$A, Å$^{-1}$)")
    ax.set_title("Synthetic example: response vs position")
    ax.set_xlim(0, 10)
    ax.set_ylim(0.7, 1.55)
    ax.grid(True, linewidth=0.5, alpha=0.45, color="#888888")
    ax.legend(frameon=True, fontsize=8, loc="upper right")
    ax.text(0.02, 0.04, "SYNTHETIC EXAMPLE", transform=ax.transAxes,
            fontsize=7, color="#555555")
    fig.text(0.99, 0.01, "synthetic data", ha="right", va="bottom",
             fontsize=7, color="#555555")
    return fig
