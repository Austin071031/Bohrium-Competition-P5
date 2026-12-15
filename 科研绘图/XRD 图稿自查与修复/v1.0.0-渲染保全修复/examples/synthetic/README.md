# SYNTHETIC example package (self-check fixture)

Locally generated single-column, vertically stacked two-panel XRD package, **not an official contest case**. Material system: LiFePO4 / FePO4.
`figure.svg` contains **5 deliberately injected defects**: 1 wrong numeric peak label, 1 duplicated sample name, 1 wrong PDF card number, 1 wrong legend swatch colour, 1 wrong axis tick label. `expected_issues.json` lists them. Curve data is correct and must survive byte-identical.

Run: `python3 ../../fix_figure.py . <outdir>` (from the skill root).
