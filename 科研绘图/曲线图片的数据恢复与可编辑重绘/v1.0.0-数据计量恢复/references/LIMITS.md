# Limits & honest failure modes

- Scope: 2D line/bar plots only (linear x; linear/log/fraction y). No photos,
  illustrations, engineering drawings, 3D, pie/radar.
- The output is an estimate read off the image, NOT the lost original record.
- Never embeds the source bitmap into the SVG.
- Calibration: needs a detectable frame and a declared `range` (or enough
  ticks). Without both, confidence drops and status becomes `partial`.
- Fraction y needs the top frame edge; open plots without a top spine may fail.
- Series separation: same-colour overlapping series, very low contrast, or
  heavy JPEG artefacts can merge/lose series -> reported, not guessed.
- Bars: top-edge quantisation gives ~1–2px error; very thin bars may be missed.
- Dependencies: numpy + Pillow main path; stdlib PNG fallback for PNG; JPG
  without Pillow is an honest failure. Missing deps -> `partial` with reason.
- Gaps in a curve are kept as gaps; no interpolation fabricates data.
