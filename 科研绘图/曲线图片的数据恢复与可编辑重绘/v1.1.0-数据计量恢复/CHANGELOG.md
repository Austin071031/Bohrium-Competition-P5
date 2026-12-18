# CHANGELOG

## v1.1.0 — data-measurement recovery

- Rebuilt the pipeline around a real frame/tick/legend/colour measurement
  instead of relying on a synthetic fixture.
- Neutral-ink frame detection with long-run extents: curves crossing a spine
  no longer truncate the box; open axes are accepted; bars covering the
  bottom spine still yield the true right edge.
- Calibration: linear/log/frame-fraction; outward, inward, gridline and
  meta-pixel positions; major ticks preferred; range-consistency check for
  hidden edge ticks; range inferred from frame and expanded to declared
  ticks when meta has no range.
- Series: colour alpha + white→colour residual test; black/gray tight-core
  separation with anti-aliased edge suppression; light-gray gridline removal.
- Legend: small horizontal/bar swatches with text evidence, single-letter
  labels, swatch area preference, data-fragment false-positive rejection.
- Bars: grouped/coloured bars, log y, negative baseline; bar-edge runs are
  no longer mistaken for inward ticks.
- Output contract: `case.json` case_id/output_contract first; every contract
  field mirrored at the top level with its declared value; nested contract
  kept; default contract when absent.
- SKILL.md first command is directly runnable (`/skills/weekly-skill`
  fallback, zero arguments); fixed three-argument CLI kept.
- Added Pillow-only synthetic fixture generator and 114-check selftest;
  references; SUBMISSION evidence; text-only bundle hygiene.
- Local evidence: 22/22 Matplotlib-style regression, worst NRMSE 0.56%;
  22/22 SVG audit; 114/114 bundled selftest checks.

## v1.0.0 — initial synthetic-only version

- Initial digitization + SVG prototype. Replaced in v1.1.0 after real-plot
  failures (axis mask swallowed black data, legend swatches counted as data,
  open frames failed, contract fields were nested/absolute, first command had
  placeholders).
