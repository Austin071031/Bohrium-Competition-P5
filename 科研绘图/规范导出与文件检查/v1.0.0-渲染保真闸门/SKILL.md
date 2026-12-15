---
name: render-fidelity-gate
description: >
  Export a matplotlib artwork from a technical-requirements JSON and a plot
  script defining make_figure(), then treat the finished file as untrusted:
  independently measure it, render the real TIFF/PDF/EPS and compare that
  render with a reference render of the prepared figure, optionally retry an
  alternative layout candidate, and write a measured preflight.json and
  platform result.json. Use when a task demands spec-faithful export plus
  evidence that the file actually displays the complete picture (no blank or
  corrupt output, no missing labels, no silently clipped content). Do NOT use
  it to choose scientific content, invent data, or redraw a figure.
---

# Render fidelity gate

This direction is **downstream rendering engineering**: producing a file is
only half the job. The delivered file is reopened, measured, rendered and
compared with the figure the plot script intended to show. The gate must be
able to say "this file renders like the reference", "this file does not", or
"there is no renderer here, so I did not check". It must never convert the last
case into a silent pass.

The skill is installed under `/app/submission` (or wherever its files live);
`$SKILL` means the directory containing this file. The fixed runtime entry is
`export_artwork.py` at the skill root.

## Run contract

- **Input** (`/input`): a technical-requirements JSON and a Python plot script
  defining `make_figure()` that returns a matplotlib `Figure`. The data and
  science in the script are authoritative; do not replace them.
- **Work** (`/app/work`): matplotlib config, temporary exports, the reference
  render and the render of the finished file. Nothing there is a deliverable.
- **Output** (`/app/output`): the figure at the exact `file_name` (TIFF, PDF or
  EPS), `preflight.json`, and `result.json`. A declared `output_contract` may
  add explicitly named copies; unknown contract fields are reported as `null`.
- **Fixed call**:

```bash
python3 "$SKILL/export_artwork.py" /input/<requirements>.json \
        /input/<plot_script>.py /app/output
```

Directories (or `--input-dir` and `--output-dir`) are accepted as a fallback;
the launcher then finds the requirement JSON and the script containing
`make_figure` by content. The three-argument form is the contest contract.

`preflight.json` carries, for every gating check, `required`, `measured`,
`pass`, and an overall `all_pass`. Its `gate` block contains the render gate:
the reference render, the render of the real file, and the comparison metrics
(ink-mask XOR/union, ink ratio, bbox IoU, luminance error).

`result.json` carries `case_id` and every field declared by the case's
`output_contract`. `status` is `success` only when the figure exists and every
gating check passed, otherwise it is an honest `partial` with reasons. The
render gate is gating when both renders exist; when it is not measurable the
report says so under `unverified` and does not claim an external render check.

## One-command workflow

1. Run the fixed call above. Do not hand-edit the generated reports.
2. Read the printed summary (case id, status, failed checks, paths).
3. Read `preflight.json`:
   - `checks_list` for the measured evidence per requirement;
   - `gate.render_gate` for the actual file-versus-reference comparison;
   - `gate.candidates` for the initial candidate and any alternative attempted;
   - `uncertainty`, `limitations`, `unverified` for things that could not be
     established.
4. If `status` is `partial`, report the failed checks and the recorded
   limitations. If the render gate is `unavailable`, say that the external
   render was not verified; do not describe it as visually checked.
5. Do not paste tokens, account credentials, or private paths into inputs,
   outputs or the skill.

## What the gate does

- **Requirements** (`scripts/specmap.py`): folds a possibly nested JSON object
  into targets, tolerates field aliases, normalises units and records source
  pointers. Unitless dimensions default to mm, with a disclosed reinterpretation
  when they match the figure's current inch size. It does not invent missing
  requirements.
- **Studio** (`scripts/studio.py`): imports the script with `Agg`, applies the
  requested font (with installed fallbacks for missing glyphs), enforces a
  minimum visible stroke width, and lays out the figure. The default `tight`
  policy keeps relative typography and scales the whole content into the page;
  if the gate fails on a layout-related check, a second `shrink` candidate may
  shrink only the overflowing labels instead. The better audited candidate is
  kept. Line widths are compensated for any whole-content scale.
- **Export** (`scripts/studio.py`): writes the requested TIFF, PDF or EPS at
  the exact name. TIFF uses Pillow for colour conversion/compression and gives
  honest ppi metadata. PDF page fitting is a pure-Python `pypdf` content-stream
  transform (scale/translate, boxes updated); Ghostscript is used for CMYK or
  grayscale colour conversion (and as a fit fallback). EPS uses embedded fonts
  plus vector colour-operator substitution, and a plain PostScript page wrapper
  for whole-content fitting (no rasterisation). If a required colour conversion
  needs Ghostscript and it is absent, the fitted/raw file is copied and the
  failure is reported.
- **Audit** (`scripts/audit.py`): reopens the real file and measures format,
  dimensions, ppi, colour mode, compression, fonts/embedding, transparency,
  effective line width, vector operators, embedded images and bytes. It renders
  the finished PDF/EPS with Ghostscript (or poppler for PDF) and compares that
  render with a reference render of the prepared figure. TIFF is decoded by
  Pillow and compared with the same reference. A missing renderer is recorded
  as `unverified`, not as a success.
- **Gate and report** (`scripts/gate.py`): builds required/measured/pass checks,
  the contract mapping, limitations and uncertainty. The render gate's
  comparison is part of `all_pass` only when it was actually measured. A
  `not_blank`/`no_clipped_text`/`render_match` failure triggers one alternative
  candidate with the `shrink` policy; both candidates are audited and the better
  one is delivered.

## Format and honesty boundaries

- **TIFF** is raster: line width is enforced in the render context and cannot
  be re-measured as a vector property. Font embedding and vector preservation
  are not applicable; the report marks those checks `applicable: false` instead
  of pretending.
- **PDF/EPS** keep vectors and embedded fonts. EPS has no object-level alpha:
  semi-transparent artists are flattened by matplotlib, and the gate records
  this limitation. Background transparency is preserved through the EPS page
  wrapper where needed.
- **ppi** on a raster file is metadata plus actual pixel dimensions. A source
  image with a lower native ppi is not magically improved by exporting at a
  higher dpi; that is recorded as a limitation.
- **Ghostscript/poppler** are optional for the render check. With them, the
  real file is rendered and compared. Without them, the file is still exported
  (RGB PDF page fitting uses `pypdf`; EPS fitting uses its PostScript wrapper)
  and structurally measured, but the render gate is `unavailable` and listed
  under `unverified`. Ghostscript is still required for PDF CMYK/grayscale
  colour conversion; its absence is reported as a failed conversion.
- **No network** is used, no model requests are made, and no credentials are
  needed. The report's `environment` states this.

## Repository layout

| Path | Purpose |
| --- | --- |
| `export_artwork.py` | fixed CLI entry point |
| `scripts/specmap.py` | requirement reader/normaliser |
| `scripts/studio.py` | figure preparation, fonts, layout, export, reference render |
| `scripts/audit.py` | independent file probes and image comparison |
| `scripts/gate.py` | checks, contract mapping, result report |
| `scripts/pipeline.py` | candidate selection and orchestration |
| `scripts/selftest.py` | end-to-end self-test of the three synthetic examples |
| `references/gate.md` | render-gate method, thresholds and interpretation |
| `references/probes.md` | per-format probes and measurement limitations |
| `references/formats.md` | what each format can and cannot carry |
| `examples/minimal/` | **synthetic** two-panel example (not an official case) |

## Validation expectation

Run `python3 scripts/selftest.py` before delivering a change. It runs the three
synthetic examples (TIFF, PDF, EPS), checks `all_pass`, checks that the figure
and reports exist, and checks that a measured render gate passed (or that it
was honestly marked unavailable). The examples are synthetic; they are not
official hidden tests. The implementation must also be tested with the task's
own requirements and plot script when those are supplied.
