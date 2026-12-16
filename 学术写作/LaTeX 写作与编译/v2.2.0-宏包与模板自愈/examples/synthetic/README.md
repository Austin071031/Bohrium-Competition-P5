Synthetic example for the template-healing skill. NOT an official case and NOT
a prepared answer.

Deliberate defects: mismatched preamble order (`tikz` before `xcolor`,
`cleveref` before `hyperref`), `\usepackage{amssymb}` before `amsmath`,
`\citep`/`\ce` packages absent (natbib, mhchem), no `\bibliographystyle`,
missing `\author`, missing `\end{document}`, one over-full and one short table
row, a ghost citation and a missing reference.

Run from the skill root:

```bash
python3 scripts/run.py \
  --input examples/synthetic \
  --work /tmp/latex-template-heal-work \
  --output /tmp/latex-template-heal-out
```
