---
name: export-spec-ledger
description: >
  Export an existing matplotlib artwork from a technical-requirements JSON and
  a plot script that defines make_figure(), then verify the real TIFF/PDF/EPS
  file and write an evidence-led preflight.json and platform result.json. Use
  when a task requires spec-faithful export with physical size, dpi, colour
  mode, compression, font embedding, transparency, line width, vector
  preservation or a file-size limit, and a measured preflight report. Do NOT
  use it to choose scientific content, invent data, or redraw a figure.
---

# Export spec ledger

This direction is **upstream requirement truth**: the requirement document is
the contract. Every exported setting is derived from a normalised requirement
(or from a disclosed default), and every preflight value is read back from the
finished file. The skill does not redesign the science; it makes the export
reproducible and makes the report auditable.

The skill is installed under `/app/submission` (or wherever its files live);
`$SKILL` means the directory containing this file. The fixed runtime entry is
`export_artwork.py` at the skill root.

## Run contract

- **Input** (`/input`): a technical-requirements JSON and a Python plot script
  defining `make_figure()` that returns a matplotlib `Figure`. The script is
  provided by the task; do not replace its data.
- **Work** (`/app/work`): scratch space for matplotlib config, temporary
  exports and optional render previews. Nothing there is a deliverable.
- **Output** (`/app/output`): the figure at the exact `file_name` (TIFF, PDF or
  EPS), `preflight.json`, and `result.json`. A declared `output_contract` may
  add explicitly named copies; unknown contract fields are reported as `null`.
- **Fixed call**:

```bash
python3 "$SKILL/export_artwork.py" /input/<requirements>.json \
        /input/<plot_script>.py /app/output
```

The launcher also accepts an input directory (or `--input-dir`) and an output
directory; it then finds the requirement JSON and the script containing
`make_figure` by their content. Directories are a fallback, not a substitute
for the explicit three-argument contract.

`result.json` carries `case_id` and **every** field declared by the case's
`output_contract`; `status` is `success` only when the figure exists and every
gating preflight check passed, otherwise it is an honest `partial` with reasons.
`preflight.json` carries, for each gating check, `required`, `measured`,
`pass`, and an overall `all_pass`.

## One-command workflow

1. Run the fixed call above. Do not hand-edit or regenerate the bundled scripts.
2. Read the printed summary (case id, status, failed checks, paths).
3. Read `/app/output/preflight.json` for the per-check evidence, and
   `/app/output/result.json` for the contract mapping, assumptions and
   uncertainty. If a check is `applicable: false`, that format cannot carry the
   property (for example font objects in a TIFF); it is not a silent pass.
4. If `status` is `partial`, report the failed checks and the recorded
   limitations instead of claiming success.

Do not paste tokens or account credentials into inputs, outputs or the skill.

## What the pipeline does

- **Requirements** (`scripts/spec.py`): reads a single JSON object (or the first
  object of a list), tolerates nested containers and field aliases, normalises
  units, and records a JSON-pointer citation for every value. Unitless
  dimensions default to mm; if they match the figure's current inch size they
  are reinterpreted as inches and the change is disclosed. `figsize` is inches;
  `max_file_size*` units are taken from the key/value (with a disclosed
  magnitude fallback for unitless limits).
- **Plan** (`scripts/plan.py`): derives the target page/pixel geometry. For TIFF
  the pixel dimensions are `round(mm / 25.4 * dpi)`; the figure is sized from
  those rounded pixels so matplotlib does not add avoidable truncation error.
  PDF/EPS receive an exact page box.
- **Render** (`scripts/render.py`): imports the script with `Agg`, applies the
  requested font family (with installed fallbacks for missing glyphs), raises
  visible line widths and marker edges to the requested minimum, and exports.
  TIFF colour modes are produced by Pillow conversions (RGB/RGBA/CMYK/L/1) with
  the requested compression and DPI tags. PDF uses embedded TrueType (font
  type 42) by default; EPS uses embedded Type 3 by default. PDF colour changes
  and page fitting use Ghostscript when present; EPS colour changes replace
  PostScript colour operators and preserve the exact page box; EPS tight-bbox
  fitting wraps the original Prolog/body in a PostScript scale (no rasterisation,
  exact `HiResBoundingBox`). Raster data is never resampled merely to change a
  DPI tag.
- **Layout** (`render.py`): measures every visible Text artist against the
  figure canvas. If needed it tries constrained layout, wraps long horizontal
  labels, shrinks overflowing text to a bounded minimum, moves figure-level
  text inside, and finally fits the tight bbox into the requested page. The
  method used is recorded in `preflight.json` (`export_context.layout`). Tight
  fitting preserves all content at the cost of scaling; that is disclosed.
- **Measurement** (`scripts/inspect_artifact.py`): parses the finished file.
  TIFF uses Pillow (mode, pixels, DPI tags, compression tag, alpha, blank
  check). PDF uses pypdf (page box, embedded fonts, image ppi via
  `pdfimages -list` or the content transform, colour spaces/operators,
  transparency, stroke widths with the CTM scale); EPS uses its DSC box,
  font-resource blocks, colour operators, `colorimage` placement and stroke
  widths. Optional rendering uses Ghostscript (alpha-capable) or pdftoppm; when
  no renderer exists the report says so and never claims external software was
  tested.
- **Report** (`scripts/preflight.py`, `scripts/result.py`): builds the gating
  checks, uncertainty, limitations and the contract result. Source-image
  native ppi lower than a requested dpi is disclosed; no new detail is
  claimed. Superimposed EPS alpha flattened by PostScript is disclosed.

## Format notes and limits

- TIFF line widths cannot be read from pixels; the value is measured on the
  visible strokes of the figure that produced the raster and is labelled as
  such. PDF/EPS line widths are measured from the actual stroke operators
  (including a page-fit CTM).
- EPS has no object-level alpha. A transparent EPS background is supported by
  omitting the page background; semi-transparent artists are flattened and
  listed in `limitations`. PDF preserves partial alpha (and reports ExtGState
  alpha values).
- Vector preservation is checked only when the requirements ask for it; a
  `rasterized=True` artist is legitimate raster content, not a whole-page
  flattening. The exporter never flattens PDF/EPS to satisfy colour or size.
- If a requirement cannot be met (for example a compression algorithm the
  format cannot carry, or PDF CMYK without Ghostscript), the check fails and
  `result.json` is `partial`; it is not silently rewritten as a success.
- The exporter is offline: no network, no model requests, no credentials.

## Synthetic example

`examples/minimal/` is explicitly synthetic. It contains one invented figure
and three requirement files (TIFF, PDF, EPS). Run:

```bash
bash "$SKILL/examples/minimal/run_example.sh" /tmp/export-spec-ledger-example
```

The outputs are binary artwork written outside the bundle. The shipped checks
were run locally; see `SUBMISSION.md` for the actual observed results. For the
field-by-field contract see `references/preflight-fields.md`; for the tolerant
schema and aliases see `references/requirements-schema.md`; for the export
policy see `references/export-rules.md`.
