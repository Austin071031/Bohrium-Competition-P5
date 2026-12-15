# Synthetic example — battery charge-discharge and cycling performance

This example is entirely invented for demonstrating the skill. It is not an
official Playground case and contains no measured data.

Inputs: `data.csv` (12 cycles, cycle 7 absent, cycle 10 has only a charge
branch, one missing voltage and one missing capacity row) and `requirements.json`.
Expected outputs: `figure.svg` and `result.json`, produced with:

    python3 scripts/plot_cycles.py data.csv requirements.json out
