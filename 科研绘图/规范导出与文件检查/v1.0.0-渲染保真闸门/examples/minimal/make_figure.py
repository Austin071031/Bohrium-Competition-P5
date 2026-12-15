"""Synthetic example figure for render-fidelity-gate.

The data and wording are invented for this example and are not an official
contest case.  Call make_figure() to obtain a matplotlib Figure.
"""
import numpy as np
import matplotlib.pyplot as plt


def make_figure():
    x = np.linspace(0.0, 2.0 * np.pi, 121)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(4.8, 3.6), sharey=True)

    y1 = np.sin(x)
    y2 = np.cos(x)
    ax1.fill_between(x, 0.0, y1, color="#4c72b0", alpha=0.25, linewidth=0)
    ax1.plot(x, y1, color="#1f77b4", linewidth=1.4, label=r"signal ($\alpha$)")
    ax2.fill_between(x, 0.0, y2, color="#dd8452", alpha=0.25, linewidth=0)
    ax2.plot(x, y2, color="#d62728", linewidth=1.2, linestyle="--",
             label=r"control ($\beta$)")

    ax1.set_xlabel(r"phase $\varphi$ (rad)")
    ax2.set_xlabel(r"phase $\varphi$ (rad)")
    ax1.set_ylabel(r"normalised response ($\mu$A, Å$^{-1}$)")
    ax1.set_ylim(-1.35, 1.35)
    ax1.grid(True, linewidth=0.5, alpha=0.4, color="#888888")
    ax2.grid(True, linewidth=0.5, alpha=0.4, color="#888888")
    ax1.legend(loc="lower left", fontsize=8)
    ax2.legend(loc="lower left", fontsize=8)
    fig.suptitle("Synthetic two-panel example: response, phase and bounded envelope")
    fig.text(0.99, 0.008, "SYNTHETIC EXAMPLE", ha="right", va="bottom",
             fontsize=7, color="#555555")
    return fig
