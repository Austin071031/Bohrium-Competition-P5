# render-fidelity-gate

A self-contained agent skill for the "科研绘图·规范导出与文件检查" task. It
exports a matplotlib figure from a technical-requirements JSON and then gates
the **finished file** on its real rendering: the actual TIFF/PDF/EPS is
re-opened, measured, rendered and compared with a reference render of the
prepared figure. Requirement checks and render evidence are reported in
`preflight.json`; the platform contract is in `result.json`.

This bundle is **direction B (downstream rendering engineering)**. There is a
companion direction A, `export-spec-ledger`, which centres on the upstream
requirement ledger; the two bundles have no shared files and this one adds the
render gate and candidate repair loop.

## Quick start

```bash
python3 export_artwork.py <requirements.json> <plot_script.py> <output_dir>
```

The plot script must define `make_figure()` returning a matplotlib `Figure`.
The output directory receives the file named by the requirements,
`preflight.json` and `result.json`. An `output_contract` may declare extra
copies; those are mapped in `result.json.output_contract`.

Run the synthetic examples and self-check:

```bash
python3 scripts/selftest.py
```

The examples in `examples/minimal/` are **synthetic** (invented data and
wording), not official contest cases. Binary outputs are written to temporary
or user-selected directories, never into this bundle.

## What is measured

- physical size/page box and dpi; TIFF tags or PDF/EPS page box;
- colour mode and compression from the actual container/operators;
- font names, embedding and type from PDF resources or EPS font blocks;
- transparency from alpha/Pillow or a real alpha render;
- effective minimum line width (TIFF render context, PDF CTM, EPS wrapper scale);
- vector operators and embedded raster images/ppi;
- text coverage and display-space text clipping;
- file-size limit;
- **render gate**: actual file render vs reference render, with ink-mask
  mismatch, dilated mismatch, ink ratio, bbox IoU and luma error.

## Honesty

A missing Ghostscript/poppler marks the render gate `unavailable` under
`unverified`; it is not claimed as visually checked. RGB PDF page fitting does
not need Ghostscript: it is a pure-Python `pypdf` content transform. TIFF cannot
carry fonts or vectors; those checks are `applicable: false`. EPS cannot carry
object-level alpha; the flattened artists are counted. A source image with
lower native ppi is documented, not "improved" by a higher export dpi. There is
no network use, model request, or credential requirement.

## Layout policies

`tight` (default) preserves relative typography and scales the whole content
into the requested page. If the gate fails on `render_match`, `no_clipped_text`
or `not_blank`, a second `shrink` candidate is tried; the better audited
candidate is delivered and both are listed in the report.

## Files

| Path | Contents |
| --- | --- |
| `export_artwork.py` | fixed CLI |
| `scripts/specmap.py` | requirement targets |
| `scripts/studio.py` | fonts, layout, export, reference render |
| `scripts/audit.py` | file probes, render, comparison |
| `scripts/gate.py` | checks, contract, result |
| `scripts/pipeline.py` | candidates and orchestration |
| `scripts/selftest.py` | synthetic end-to-end self-test |
| `references/` | gate method, probes, format capabilities |
| `examples/minimal/` | synthetic TIFF/PDF/EPS example |

## Limits

The render gate is a fidelity screen, not a scientific proof or OCR. It is
calibrated on synthetic examples. PDF image-ppi fallback (without `pdfimages`)
does not follow every nested CTM; Ghostscript or poppler is recommended for
render verification. See `references/gate.md`, `references/probes.md` and
`references/formats.md`.
