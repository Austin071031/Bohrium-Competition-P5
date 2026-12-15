# Limits & honest failure modes

- Scope: 2D line/bar plots (linear x; linear/log/fraction y). No photos,
  illustrations, engineering drawings, 3D, pie/radar.
- Output is an estimate read off the image, NOT the lost original record.
- Never embeds the source bitmap into the SVG (audit `E_no_raster` enforces).
- Needs a detectable plot box and a declared range (or enough ticks); otherwise
  calibration fails -> partial.
- Fraction y needs the top frame edge.
- Same-colour overlapping series / low contrast / heavy JPEG artefacts can
  merge or lose series -> reported, not guessed.
- Bars: top-edge quantisation ~1–2px; very thin bars may be missed.
- Dependencies: numpy + Pillow; stdlib PNG fallback (PNG only); JPG without
  Pillow is an honest failure.
- The round-trip gate verifies internal data<->vector consistency; it does not
  by itself prove fidelity to the source image (that is direction A's emphasis).
