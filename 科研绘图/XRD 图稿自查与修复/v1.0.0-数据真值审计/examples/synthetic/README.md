# SYNTHETIC example package (self-check fixture)

Locally generated two-panel XRD figure package, **not an official contest case**.
`data.json` is the ground truth; `figure.svg` follows the agreed two-panel template.
`figure.svg` here contains **5 deliberately injected annotation defects** (1 wrong hkl peak label, 2 swapped sample-name labels, 1 wrong PDF card number, 1 wrong legend swatch colour). `expected_issues.json` lists them. All curve data is correct and must survive any repair byte-identical.

Run: `python3 ../../fix_figure.py . <outdir>` (from the skill root).
