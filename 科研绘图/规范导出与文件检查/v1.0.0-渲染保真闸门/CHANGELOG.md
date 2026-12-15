# Changelog

## 1.0.0

- Initial direction B bundle: `render-fidelity-gate`.
- Fixed CLI `export_artwork.py <requirements.json> <plot_script.py> <output_dir>`;
  directory discovery fallback.
- Requirements normalisation, unit handling, aliases/nesting, output contract.
- TIFF/PDF/EPS export with colour, compression, fonts, transparency, line width
  and page fitting.
- PDF page fitting uses a pure-Python `pypdf` content transform; Ghostscript is
  needed only for CMYK/grayscale PDF conversion (or as a fit fallback).
- Independent probes plus actual-file render versus reference render.
- Render gate in `preflight.json` and `result.json`; unavailable renderer is
  reported as unverified.
- Two layout candidates (`tight`, `shrink`) selected by audited gate results.
- Synthetic example and end-to-end self-test.
