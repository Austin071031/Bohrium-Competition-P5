# Synthetic example — battery charge-discharge and cycling performance

All rows in `data.csv` are invented for demonstrating the skill. This is not an
official Playground case and contains no measured data.

Inputs: `data.csv` (six cycles, cycle 4 absent, cycle 6 has only a charge
branch, one missing voltage row and one missing capacity row; specific capacity
is already in mAh/g and the counter is cumulative across the whole test) and
`requirements.json`.

Expected outputs: `figure.svg` and `result.json`, produced with:

    python3 scripts/plot_cycles.py data.csv requirements.json out

The independent read-back check is:

    python3 scripts/verify_figure.py out
