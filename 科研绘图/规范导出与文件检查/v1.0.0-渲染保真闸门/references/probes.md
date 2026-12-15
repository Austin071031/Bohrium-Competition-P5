# Independent probes

All values in `preflight.json.measured_file` and the per-check `measured` fields
come from the finished file. The exporter's own intentions are in
`export_context`, not in the measured namespace.

## TIFF (Pillow)

- pixel size and mode;
- tag 259 compression (`NONE`, `LZW`, `DEFLATE`, `PACKBITS`, `JPEG`, ...);
- tags 282/283/296 for ppi and resolution unit, with an `info["dpi"]` fallback;
- physical size from pixels / ppi;
- alpha channel and corner alpha for transparency;
- a thumbnail luma range for a blank-file check;
- bytes from `os.stat`.

Limitations: a TIFF has no font objects or vector primitives; those checks are
reported as not applicable. A minimum line width is a render-context property
and cannot be read back as a vector attribute.

## PDF (pypdf + optional pdfimages)

- page box (MediaBox) in points and millimetres;
- content stream operators for paths, paint, text, vector and stroke widths,
  with a CTM-aware stroke-width calculation;
- fonts from page resources, including Type0 descendants, with embedding from
  `/FontFile`, `/FontFile2`, `/FontFile3` or Type3 `/CharProcs`;
- colour spaces/operators (DeviceRGB, DeviceCMYK, DeviceGray);
- images from `pdfimages -list` when poppler is available, otherwise from
  `cm ... /Name Do` image XObjects;
- transparency from an actual alpha render when possible, otherwise from the
  first content background-fill heuristic and `/ExtGState` alpha values;
- content-stream filters for the compression request;
- text extractability as a weak readable indicator.

Limitations: the fallback image-ppi parser does not follow every nested CTM; it
uses the immediate image matrix. `pdfimages -list` is preferred when installed.
PDF line widths are effective values under the content CTM (a `pypdf` or
Ghostscript page-fitting CTM introduces one).

## EPS (DSC/PostScript text)

- `%%HiResBoundingBox`/`%%BoundingBox` for page size;
- font resources, `FontType` and embedded `FontFile`/Type3 `CharStrings`;
- `setrgbcolor`, `setcmykcolor`, `setgray` and `colorimage` component counts;
- `setlinewidth` values, multiplied by the wrapper's `% gate-fit-scale` when a
  whole-content page fit was applied;
- raster placements from `rectclip`/`colorimage` with an effective ppi;
- the `% gate-transparent` marker and a background-fill heuristic;
- a render with Ghostscript `pngalpha`/`-dEPSCrop` when available.

Limitations: EPS has no object-level alpha; matplotlib flattens semi-transparent
artists. The gate records the number of affected artists. Page fitting is a
plain PostScript `scale` + `translate` wrapper around the original vector
content; it does not rasterise the figure.

## Render comparison

Ghostscript and poppler are optional external programs. Without them:

- TIFF still compares the decoded file with the reference (Pillow is enough);
- PDF/EPS still get structural and requirement checks;
- the render gate is `unavailable` and listed under `unverified`.

No external renderer is invoked as part of the export when the format only
needs a direct matplotlib save and no colour/page conversion.
