"""Build preflight.json from real artifact measurements.

Each gating check carries exactly three contract fields - ``required``,
``measured`` and ``pass`` - plus its provenance and the method used to read the
property.  Checks that a format cannot carry (for example font embedding in a
TIFF) are marked ``applicable: false`` and explained, never silently passed as
if they had been measured.
"""
from __future__ import annotations

import re
from pathlib import Path

SKILL_NAME = "export-spec-ledger"
SKILL_VERSION = "1.0.0"


def _round(x, n=4):
    if isinstance(x, float):
        return round(x, n)
    return x


def _norm(s) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def _canon_comp(c: str | None) -> str | None:
    if c is None:
        return None
    s = str(c).upper()
    if s in ("ZIP", "FLATE", "ADOBE_DEFLATE"):
        return "DEFLATE"
    if s in ("RAW", "UNCOMPRESSED"):
        return "NONE"
    return s


def _color_ok(req_color: str, measurement: dict, plan: dict, export_info: dict) -> tuple[bool, str]:
    fmt = measurement.get("format")
    if fmt == "TIFF":
        m = (measurement.get("mode") or "").upper()
        req = req_color.upper()
        if req == "RGB":
            if m == "RGB":
                return True, ""
            if m == "RGBA" and plan.get("transparent"):
                return True, "RGBA carries the required RGB base plus transparency"
            return False, f"file mode is {m}"
        if req == "RGBA":
            return (m == "RGBA"), f"file mode is {m}"
        if req == "CMYK":
            return (m == "CMYK"), f"file mode is {m}"
        if req == "GRAYSCALE":
            return (m in ("L", "LA")), f"file mode is {m}"
        if req == "BITMAP":
            return (m == "1"), f"file mode is {m}"
        return False, f"unrecognised required colour mode {req_color!r}"
    # vector formats
    m = measurement.get("color_mode") or "UNKNOWN"
    req = req_color.upper()
    if req == "RGBA":
        req = "RGB"
    if req == "RGB":
        if m == "RGB":
            return True, ""
        if m == "GRAYSCALE" and not export_info.get("source_has_color"):
            return True, "source artwork is monochrome; output is DeviceGray-compatible"
        if m == "MIXED_RGB_CMYK":
            ops = measurement.get("color_ops") or {}
            if ops.get("RGB", 0) > 0 and measurement.get("color_spaces_declared", {}).get("RGB", 0) > 0:
                return True, "DeviceRGB is present, along with minimal CMYK operators"
        return False, f"file colour mode is {m}"
    if req == "CMYK":
        if m == "CMYK":
            return True, ""
        if m == "MIXED_RGB_CMYK":
            decl = measurement.get("color_spaces_declared", {})
            ops = measurement.get("color_ops") or {}
            if decl.get("CMYK", 0) > 0 and ops.get("CMYK", 0) > 0:
                return True, "DeviceCMYK is present and used"
        return False, f"file colour mode is {m}"
    if req == "GRAYSCALE":
        if m == "GRAYSCALE":
            return True, ""
        if m == "MIXED_RGB_CMYK":
            ops = measurement.get("color_ops") or {}
            if ops.get("GRAY", 0) > 0 and ops.get("RGB", 0) == 0 and ops.get("CMYK", 0) == 0:
                return True, ""
        return False, f"file colour mode is {m}"
    return False, f"unrecognised required colour mode {req_color!r}"


def _compression_ok(req_comp: str, measurement: dict) -> tuple[bool, str, str]:
    fmt = measurement.get("format")
    req = _canon_comp(req_comp)
    if fmt == "TIFF":
        measured = measurement.get("compression")
        return _canon_comp(measured) == req, str(measured), f"TIFF tag 259 -> {measured}"
    if fmt == "PDF":
        filt = measurement.get("content_filter_actual") or []
        raw_counts = measurement.get("raw_filter_counts") or {}
        if req == "NONE":
            ok = not any("FlateDecode" in str(x) or "LZWDecode" in str(x) for x in filt)
            return ok, ";".join(filt) if filt else "none", "raw /Contents stream /Filter"
        if req == "DEFLATE":
            ok = any("FlateDecode" in str(x) for x in filt) or raw_counts.get("FlateDecode", 0) > 0
            return ok, ";".join(filt) if filt else ("FlateDecode" if raw_counts.get("FlateDecode", 0) else "none"), "raw /Contents stream /Filter + /FlateDecode count"
        return False, ";".join(filt) if filt else "none", "requested PDF stream filter is not produced by this exporter"
    if fmt == "EPS":
        measured = measurement.get("compression") or "UNKNOWN"
        if req == "NONE":
            return measured == "NONE", measured, "DSC header / plain PostScript text"
        return False, measured, "EPS is not stream-compressed by this exporter"
    return False, "unknown", "unknown"


def _font_type_ok(req_type: str, measurement: dict) -> tuple[bool | None, str]:
    fmt = measurement.get("format")
    if fmt == "TIFF":
        return None, "not applicable to a raster file"
    s = str(req_type).lower()
    if fmt == "PDF":
        types = []
        for f in measurement.get("fonts") or []:
            types.append(str(f.get("subtype") or ""))
            types.extend(str(x) for x in (f.get("descendant_types") or []))
        joined = " ".join(types).lower()
        if "type3" in s or s.strip() == "3":
            return ("/type3" in joined), f"font subtypes: {types}"
        if "42" in s or "truetype" in s or "type42" in s:
            return ("cidfonttype2" in joined or "truetype" in joined or "/type42" in joined), f"font subtypes: {types}"
        return None, f"unrecognised font type {req_type!r}"
    if fmt == "EPS":
        fts = [f.get("font_type") for f in measurement.get("fonts") or []]
        if "type3" in s or s.strip() == "3":
            return (3 in fts), f"EPS /FontType values: {fts}"
        if "42" in s or "truetype" in s or "type42" in s:
            return (42 in fts), f"EPS /FontType values: {fts}"
        return None, f"unrecognised font type {req_type!r}"
    return None, "unknown format"


def _family_match(requested: str, actual_names: list[str], font_plan: dict) -> tuple[bool, str]:
    if not actual_names:
        return False, "no fonts found in the file"
    if font_plan.get("substitution") and _norm(requested) != _norm(font_plan.get("primary") or ""):
        return False, f"required {requested!r}; substituted {font_plan.get('primary')!r} (not installed)"
    wanted = _norm(font_plan.get("primary") or requested)
    hits = [n for n in actual_names if wanted and wanted in _norm(n)]
    if hits:
        return True, ""
    return False, f"file fonts {actual_names} do not include {requested!r}"


def build_preflight(req, plan: dict, measurement: dict, export_info: dict) -> dict:
    checks: list[dict] = []
    uncertainty: list[str] = []
    limitations: list[str] = []
    unverified: list[str] = []

    def ck(name: str, required, measured, passed: bool, **extra):
        item = {
            "name": name,
            "required": required,
            "measured": measured,
            "pass": bool(passed),
        }
        item.update(extra)
        checks.append(item)

    fmt = measurement.get("format") or plan.get("format")
    font_plan = export_info.get("font_plan") or {}
    prep = export_info.get("prepare") or {}
    layout = prep.get("layout") or {}
    lines = prep.get("lines") or {}
    save = export_info.get("save") or {}
    source_has_color = bool(export_info.get("source_has_color"))

    # ---- exact file name and existence ---------------------------------
    out_path = Path(plan.get("output_path", ""))
    exists = out_path.is_file()
    declared_name = req.file_name or plan.get("file_name") or ""
    actual_name = plan.get("file_name") or ""
    ck("file_name", declared_name, actual_name,
       bool(exists and actual_name == declared_name),
       source=req.file_name_source or "requirements",
       method="output path is the exact file_name under the output directory")
    ck("file_exists", declared_name, bool(exists),
       bool(exists),
       source="file_name",
       method="os.path.isfile on the exact output path")
    if not exists:
        uncertainty.append(f"output figure {declared_name!r} was not produced")
        # still write a valid report; all remaining checks fail honestly

    # ---- format --------------------------------------------------------
    if req.fmt or fmt:
        required_fmt = req.fmt or fmt
        ck("format", required_fmt, measurement.get("format"),
           str(measurement.get("format") or "").upper() == str(required_fmt).upper(),
           source=req.provenance.get("format", {}).get("pointer") or "format/file_name extension",
           method="file magic + container parser (Pillow/pypdf/DSC)")
    else:
        ck("format", "any of TIFF/PDF/EPS", measurement.get("format"), bool(measurement.get("format")),
           method="file magic + container parser")

    # ---- physical size -------------------------------------------------
    dpi_val = plan.get("dpi") or 72.0
    is_tiff = fmt == "TIFF"
    size_tol = max(0.25, 12.7 / dpi_val) if is_tiff else 0.15
    dims_ok = True
    if req.width_mm is not None:
        m = measurement.get("width_mm")
        ok = m is not None and abs(m - req.width_mm) <= size_tol
        dims_ok = dims_ok and ok
        ck("width_mm", _round(req.width_mm, 4), _round(m, 4), ok,
           tolerance_mm=_round(size_tol, 4),
           source=req.width_source or "requirements",
           method="pixels / DPI tags for raster; page MediaBox/BoundingBox for vector")
    if req.height_mm is not None:
        m = measurement.get("height_mm")
        ok = m is not None and abs(m - req.height_mm) <= size_tol
        dims_ok = dims_ok and ok
        ck("height_mm", _round(req.height_mm, 4), _round(m, 4), ok,
           tolerance_mm=_round(size_tol, 4),
           source=req.height_source or "requirements",
           method="pixels / DPI tags for raster; page MediaBox/BoundingBox for vector")
    if req.width_mm is not None and req.height_mm is not None:
        ck("physical_size_mm", [_round(req.width_mm, 4), _round(req.height_mm, 4)],
           [_round(measurement.get("width_mm"), 4), _round(measurement.get("height_mm"), 4)],
           dims_ok, tolerance_mm=_round(size_tol, 4),
           source="derived from width/height requirements",
           method="same measurements as width_mm and height_mm")

    # ---- resolution ----------------------------------------------------
    if req.dpi is not None:
        if is_tiff:
            mdpi = measurement.get("dpi")
            ok = bool(mdpi) and all(float(x) >= float(req.dpi) - 0.5 for x in mdpi)
            ck("dpi", float(req.dpi), mdpi, ok,
               source=req.dpi_source,
               method="TIFF XResolution/YResolution tags 282/283 with ResolutionUnit",
               semantics="at least required")
        else:
            if measurement.get("embedded_image_count", 0) == 0:
                ck("dpi", float(req.dpi), "not applicable: vector page, no embedded raster image",
                   True, applicable=False,
                   source=req.dpi_source,
                   method="image XObject / colorimage scan found no raster image; vector artwork is resolution-independent")
            else:
                mdpi = measurement.get("image_min_dpi")
                ok = mdpi is not None and mdpi >= float(req.dpi) - 0.5
                ck("dpi", float(req.dpi), _round(mdpi, 3), ok,
                   source=req.dpi_source,
                   method="effective embedded-image ppi from pdfimages -list or content cm/Do placement"
                          if fmt == "PDF" else "effective colorimage ppi from rectclip placement")
                src = export_info.get("source_images") or []
                if src:
                    native = [x.get("native_dpi") for x in src if x.get("native_dpi")]
                    if native and min(native) < float(req.dpi):
                        limitations.append(
                            "source raster artists have lower native ppi than the requested dpi; "
                            "they were resampled at export time. The file has the requested pixel "
                            "resolution, but no new native detail was created.")

    # ---- colour mode ---------------------------------------------------
    if req.color_mode is not None:
        ok, note = _color_ok(req.color_mode, measurement, plan, export_info)
        measured_color = measurement.get("color_mode")
        ck("color_mode", req.color_mode, measured_color, ok,
           source=req.color_mode_source,
           method="Pillow mode for TIFF; PDF colour spaces/operators; EPS setrgbcolor/setcmykcolor/setgray and colorimage components",
           note=note)
        if not ok:
            uncertainty.append(f"colour mode requirement not met: {note}")

    # ---- compression ---------------------------------------------------
    if req.compression is not None:
        ok, measured, method = _compression_ok(req.compression, measurement)
        ck("compression", req.compression, measured, ok,
           source=req.compression_source, method=method)
        if not ok:
            limitations.append(f"compression requirement {req.compression!r} not satisfiable for {fmt}")

    # ---- fonts ---------------------------------------------------------
    actual_names = measurement.get("font_names") or []
    if req.font_family:
        if is_tiff:
            applied = font_plan.get("primary") or req.font_family
            ok = _norm(applied) == _norm(req.font_family) and not (
                font_plan.get("substitution") and _norm(font_plan.get("substitution", {}).get("used", "")) != _norm(req.font_family)
            )
            ck("font_family", req.font_family, applied, ok,
               source=req.font_source,
               method="font actually applied to the Text artists in the render that produced the TIFF; TIFF stores pixels, not font names")
            if not ok:
                uncertainty.append(f"font {req.font_family!r} not available; used {applied!r}")
        else:
            ok, note = _family_match(req.font_family, actual_names, font_plan)
            if not actual_names and (font_plan.get("text_count") or 0) == 0:
                ok, note = True, "no text in figure"
            ck("font_family", req.font_family, actual_names, ok,
               source=req.font_source,
               method="embedded font names from PDF resources / EPS /FontName resource blocks",
               note=note)
            if not ok:
                uncertainty.append(f"font family requirement not met: {note}")
    if req.font_embed is not None:
        if is_tiff:
            ck("fonts_embedded", req.font_embed,
               "not applicable: raster format bakes glyphs into pixels", True,
               applicable=False, source=req.provenance.get("font_embed", {}).get("pointer") or "requirements",
               method="format has no font objects")
        else:
            measured_emb = measurement.get("fonts_embedded")
            if not req.font_embed:
                ck("fonts_embedded", False, measured_emb, True,
                   source=req.provenance.get("font_embed", {}).get("pointer") or "requirements",
                   method="PDF FontDescriptor FontFile* / Type3 CharProcs; EPS FontType 3 CharStrings / embedded font programs",
                   note="embedding was not required; embedded fonts are allowed")
            elif (font_plan.get("text_count") or 0) == 0 and not actual_names:
                ck("fonts_embedded", True, "no text/fonts in figure", True,
                   applicable=False, source=req.provenance.get("font_embed", {}).get("pointer") or "requirements",
                   method="no text artists")
            else:
                ok = measured_emb is True
                ck("fonts_embedded", True, measured_emb, ok,
                   source=req.provenance.get("font_embed", {}).get("pointer") or "requirements",
                   method="PDF FontDescriptor FontFile* / Type3 CharProcs; EPS FontType 3 CharStrings / embedded font programs")
                if not ok:
                    uncertainty.append("font embedding requirement not met or not measurable")
    if req.font_type:
        ok, note = _font_type_ok(req.font_type, measurement)
        if ok is not None:
            ck("font_type", req.font_type,
               [{"name": f.get("name"), "subtype": f.get("subtype"),
                 "descendant_types": f.get("descendant_types")} if fmt == "PDF" else
                {"name": f.get("name"), "font_type": f.get("font_type")}
                for f in (measurement.get("fonts") or [])],
               ok, source=req.provenance.get("font_type", {}).get("pointer") or "requirements",
               method="PDF font dictionaries / EPS font resource blocks", note=note)
        else:
            uncertainty.append(f"font type could not be checked: {note}")

    # ---- transparency --------------------------------------------------
    if req.transparent is not None:
        measured_tr = measurement.get("transparent")
        ok = measured_tr is not None and bool(measured_tr) == bool(req.transparent)
        method = ("alpha channel/corner alpha of the decoded TIFF" if is_tiff else
                  (measurement.get("transparency_method") or
                   "page-corner alpha of an actual ghostscript render when available; otherwise content-stream background-fill heuristic"))
        ck("transparent", bool(req.transparent), measured_tr, ok,
           source=req.transparency_source or "requirements", method=method)
        if not ok:
            uncertainty.append(f"transparency requirement not met (measured {measured_tr})")
        if fmt == "EPS":
            pa = export_info.get("partial_alpha_artists", 0)
            if pa:
                limitations.append(
                    f"EPS has no object-level alpha; {pa} semi-transparent artist(s) "
                    "were flattened opaque. Background transparency is preserved.")
                if req.transparent:
                    uncertainty.append(
                        "EPS cannot preserve semi-transparent artists; background transparency was preserved "
                        "but object-level alpha was flattened (see limitations)")
        if fmt in ("PDF", "TIFF") and (export_info.get("partial_alpha_artists") or 0) and not is_tiff:
            if not measurement.get("has_partial_alpha_artists"):
                limitations.append(
                    "the figure had semi-transparent artists but no partial-alpha ExtGState was found in the PDF")

    # ---- line width ----------------------------------------------------
    if req.min_linewidth_pt is not None:
        if is_tiff:
            md = lines.get("min_after")
            if md is None:
                ok = bool(lines.get("artists") == 0)
                ck("min_line_width_pt", _round(req.min_linewidth_pt, 4), None, ok,
                   source=req.linewidth_source or "requirements",
                   method="visible stroke artists in the render context; raster file has no line-width metadata",
                   note="no visible stroked artist found" if ok else "no stroked artist measured")
            else:
                ok = md >= req.min_linewidth_pt - 0.01
                ck("min_line_width_pt", _round(req.min_linewidth_pt, 4), _round(md, 4), ok,
                   source=req.linewidth_source or "requirements",
                   method="minimum visible positive line width enforced on the figure that produced the TIFF; raster file cannot encode line widths")
                limitations.append("TIFF line width was enforced in the render context; it cannot be re-measured from raster pixels as a vector property")
        else:
            md = measurement.get("min_linewidth_pt")
            if md is None:
                ok = not measurement.get("has_vector")
                ck("min_line_width_pt", _round(req.min_linewidth_pt, 4), None, ok,
                   source=req.linewidth_source or "requirements",
                   method="stroke-width operators in the PDF content stream / EPS body",
                   note="no stroked vector path found")
            else:
                ok = md >= req.min_linewidth_pt - 0.01
                ck("min_line_width_pt", _round(req.min_linewidth_pt, 4), _round(md, 4), ok,
                   source=req.linewidth_source or "requirements",
                   method="stroke-width operators in the PDF content stream / EPS body")
                if not ok:
                    uncertainty.append("minimum line width requirement not met")

    # ---- file size -----------------------------------------------------
    if req.max_file_size_bytes is not None:
        unit = req.max_file_size_unit or "BYTES"
        mult = {"KB": 1024, "MB": 1024 * 1024, "BYTES": 1}.get(unit, 1)
        name = "max_file_size_" + unit.lower()
        size = path_size = measurement.get("bytes")
        measured = None if path_size is None else path_size / mult
        ok = path_size is not None and path_size <= req.max_file_size_bytes
        ck(name, req.max_file_size_value, _round(measured, 4) if measured is not None else None, ok,
           source=req.max_file_size_source or "requirements",
           unit=unit, required_bytes=req.max_file_size_bytes, measured_bytes=path_size,
           method="os.stat of the finished artifact")
        if not ok:
            uncertainty.append("file size limit not met")

    # ---- vector preservation -------------------------------------------
    if req.require_vector is True:
        if is_tiff:
            ck("vector_preserved", True, False, False,
               source=req.provenance.get("vector", {}).get("pointer") or "requirements",
               method="TIFF is a raster format; vector primitives cannot be retained", applicable=True)
            uncertainty.append("vector preservation requested for a raster-only format")
        else:
            ok = bool(measurement.get("has_vector")) and not (
                measurement.get("embedded_image_count", 0) > 0 and not measurement.get("has_vector"))
            ck("vector_preserved", True, bool(measurement.get("has_vector")), ok,
               source=req.provenance.get("vector", {}).get("pointer") or "requirements",
               method="path/paint/text operators in the PDF content stream or EPS drawing body; image XObjects/colorimage count",
               vector_ops=measurement.get("vector_ops"),
               raster_image_count=measurement.get("embedded_image_count"))

    # ---- text completeness ---------------------------------------------
    missing = sorted(set(font_plan.get("missing_chars") or []))
    glyph_warn = list(export_info.get("glyph_warnings") or [])
    text_count = font_plan.get("text_count") or 0
    ok_text = (not missing) and (not glyph_warn)
    ck("text_complete", True if text_count else "not applicable: no text",
       {"missing_chars": missing, "glyph_warnings": glyph_warn, "text_artists": text_count},
       ok_text, applicable=bool(text_count),
       method="font cmap coverage for every Text artist plus matplotlib missing-glyph warnings captured during the final save")
    if missing:
        uncertainty.append(f"glyphs without an installed covering font: {missing}")
    if glyph_warn:
        uncertainty.append("matplotlib reported missing glyphs during the final save")

    # ---- clipped text ---------------------------------------------------
    overflow_after = layout.get("overflow_after") or []
    fit_needed = layout.get("fit") == "tight"
    save_fit = save.get("fit")
    if not overflow_after and not fit_needed:
        clip_ok = True
    elif fit_needed:
        clip_ok = save_fit == "tight_bbox_scale" and not save.get("error")
    else:
        clip_ok = False
    ck("no_clipped_text", True,
       {"overflow_artists": len(overflow_after), "fit": save_fit or "none",
        "methods": layout.get("methods") or []},
       clip_ok,
       method="display-space bbox of every visible Text artist against the figure canvas; if repair was needed, a tight-bbox export was scaled into the requested page")
    if fit_needed:
        if save_fit == "tight_bbox_scale":
            limitations.append("content was scaled into the requested page (tight-bbox fit) to avoid clipping")
        else:
            uncertainty.append("clipping could not be repaired (fit was needed but not applied)")

    # ---- readability and a non-blank visual check ----------------------
    readable = measurement.get("readable") is True
    ck("readable", True, readable, readable,
       method="actual file parsed/decoded by Pillow (TIFF), pypdf (PDF) or the DSC parser (EPS); optional external render is reported separately")
    render = measurement.get("render") or {}
    render_verified = bool(render.get("verified"))
    if render_verified:
        not_blank = render.get("blank") is False
        method = f"actual file rendered with {render.get('renderer')} at {render.get('dpi')} dpi and inspected; blank={render.get('blank')}"
    elif is_tiff and measurement.get("blank") is not None:
        not_blank = measurement.get("blank") is False
        method = "TIFF decoded and inspected for non-constant luminance"
    else:
        structural = bool(measurement.get("vector_ops") or measurement.get("embedded_image_count")
                          or measurement.get("text_extractable") or text_count)
        not_blank = structural
        method = "structural non-empty check (no external renderer available)"
        unverified.append("external render of the finished PDF/EPS was not available")
    ck("not_blank", True, not_blank, not_blank,
       method=method, render_verified=render_verified)

    # ---- unverified / assumptions --------------------------------------
    for a in req.assumptions:
        uncertainty.append("requirement reading assumption: " + a)
    for w in req.warnings:
        uncertainty.append("requirement warning: " + w)
    if req.case_id_source.endswith("(fallback)"):
        uncertainty.append(f"case_id missing; used {req.case_id!r} from {req.case_id_source}")
    if req.unknown_requirement_keys:
        uncertainty.append("unmapped top-level requirement keys: " + ", ".join(req.unknown_requirement_keys))
    if not render_verified:
        note = render.get("error") or "renderer unavailable"
        unverified.append(f"external render check: {note}")
    if req.transparent is not None and is_tiff and measurement.get("transparent") is False and req.transparent:
        uncertainty.append("transparent TIFF requested, but no alpha channel was measured")
    if save.get("error"):
        uncertainty.append("export post-processing note: " + str(save.get("error")))
    if font_plan.get("substitution"):
        uncertainty.append(
            f"font substitution: requested {font_plan['substitution'].get('requested')!r}, "
            f"used {font_plan['substitution'].get('used')!r}")
    if font_plan.get("fallback_families"):
        limitations.append("glyphs missing from the requested primary font were rendered with fallback fonts: "
                           + ", ".join(str(x) for x in font_plan.get("fallback_families")[:8]))
    if export_info.get("layout_wrapped"):
        limitations.append("long labels were wrapped to avoid clipping")
    if export_info.get("layout_shrunk"):
        limitations.append("overflowing text was reduced in font size to fit the canvas")
    if export_info.get("layout_clamped"):
        limitations.append("figure-level text was moved inside the canvas to avoid clipping")

    # ---- assemble -------------------------------------------------------
    checks_by_name = {c["name"]: c for c in checks}
    all_pass = all(c["pass"] for c in checks) if checks else False
    failed = [c["name"] for c in checks if not c["pass"]]
    measured_file = {
        "path": str(out_path),
        "format": measurement.get("format"),
        "bytes": measurement.get("bytes"),
        "width_px": measurement.get("width_px"),
        "height_px": measurement.get("height_px"),
        "width_mm": _round(measurement.get("width_mm"), 4),
        "height_mm": _round(measurement.get("height_mm"), 4),
        "dpi": measurement.get("dpi") if is_tiff else (
            "vector (no embedded raster image)" if measurement.get("embedded_image_count", 0) == 0
            else measurement.get("image_min_dpi")),
        "color_mode": measurement.get("color_mode"),
        "compression": measurement.get("compression") if is_tiff else (
            measurement.get("content_filter_actual") if fmt == "PDF" else measurement.get("compression")),
        "fonts_embedded": measurement.get("fonts_embedded"),
        "fonts": measurement.get("font_names"),
        "transparent": measurement.get("transparent"),
        "min_linewidth_pt": measurement.get("min_linewidth_pt") if not is_tiff else lines.get("min_after"),
        "vector_ops": measurement.get("vector_ops"),
        "has_vector": measurement.get("has_vector"),
        "embedded_images": measurement.get("embedded_image_count", len(measurement.get("images") or [])),
        "render_verified": render_verified,
        "render": render,
    }
    report = {
        "schema": "artwork-preflight/v1",
        "skill": SKILL_NAME,
        "skill_version": SKILL_VERSION,
        "case_id": req.case_id,
        "file": {"name": declared_name, "path": str(out_path), "format": measurement.get("format"),
                 "bytes": measurement.get("bytes")},
        "all_pass": all_pass,
        "passed_count": sum(1 for c in checks if c["pass"]),
        "check_count": len(checks),
        "failed_checks": failed,
        "checks": checks_by_name,
        "checks_list": checks,
        "measured_file": measured_file,
        "requirements": {
            "format": req.fmt,
            "file_name": req.file_name,
            "width_mm": req.width_mm,
            "height_mm": req.height_mm,
            "dpi": req.dpi,
            "color_mode": req.color_mode,
            "compression": req.compression,
            "font_family": req.font_family,
            "font_embed": req.font_embed,
            "transparent": req.transparent,
            "min_linewidth_pt": req.min_linewidth_pt,
            "max_file_size_bytes": req.max_file_size_bytes,
            "require_vector": req.require_vector,
            "output_contract": req.output_contract,
            "sources": req.provenance,
        },
        "export_context": {
            "layout": layout,
            "linewidth": lines,
            "save": {k: v for k, v in save.items() if k not in ("attempts",)},
            "font_plan": {k: v for k, v in font_plan.items() if k != "fallback_for"},
            "source_has_color": source_has_color,
            "source_images": export_info.get("source_images") or [],
        },
        "measurement": measurement,
        "uncertainty": uncertainty,
        "limitations": limitations,
        "unverified": unverified,
        "notes": {
            "external_render_claim": ("actual ghostscript/poppler render was performed" if render_verified
                                      else "no external software compatibility is claimed"),
            "all_pass_meaning": "every gating check above passed; non-applicable checks are marked applicable=false",
        },
    }
    return report
