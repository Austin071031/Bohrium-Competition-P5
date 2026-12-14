# Build record — JRM manuscript (repaired tree)

## Class
- `jrm.cls`, `\ProvidesClass{jrm}[2026/01/10 v2.3 Journal of Reproducible Materials]`
- Loads `article` with options `twocolumn,10pt`
- Class-required packages: `booktabs`, `graphicx`, `amsmath`, `siunitx`, `xcolor`

## Engine
- Target engine: **pdfLaTeX** (the class is a plain `article` derivative and the
  figure is a PDF, so pdfLaTeX or LuaLaTeX both work; XeLaTeX also works).
- **Not verified on the authoring host**: no TeX engine is installed there
  (`pdflatex`, `xelatex`, `lualatex`, `latexmk`, `tectonic`, `bibtex`, `biber`
  are all absent from PATH). The build below is the intended, documented
  procedure, not an observed run.

## Additional packages required by the manuscript (added in `main.tex`)
- `natbib` (options `numbers,round`) — provides `\citep` / `\citet`
- `mhchem` (`version=4`) — provides `\ce{}`

## Build sequence (4 passes: LaTeX, BibTeX, LaTeX, LaTeX)
```
pdflatex main.tex
bibtex   main.aux
pdflatex main.tex
pdflatex main.tex
```

## Expected toolchain floor
- TeX Live 2021+ / MiKTeX 21+ (siunitx v3, mhchem v4, natbib 8.31+)
- BibTeX (the bundled `jrm.bst` is a hand-written minimal style; it is not the
  publisher's official `.bst`)

## Known gaps carried into the build
- `figures/rate_capability.pdf` in the supplied materials is a 193-byte stub
  (no xref table, no page content stream) and is not a valid PDF. It is kept as
  `figures/rate_capability.pdf.invalid-stub`; the figure environment compiles to
  an explicitly labelled placeholder until a real plot is supplied.
- `refs.bib` entry `komaba2013` has no DOI in the source record; none was
  invented.
