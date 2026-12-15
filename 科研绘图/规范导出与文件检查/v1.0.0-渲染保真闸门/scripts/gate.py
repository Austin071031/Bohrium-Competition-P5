"""Gate decision and contract reports for render-fidelity-gate."""
from __future__ import annotations

import json
import math
import os
import platform
import re
from pathlib import Path

from specmap import Spec, spec_summary

SKILL = "render-fidelity-gate"
VERSION = "1.0.0"


def _norm(x) -> str:
    return re.sub(r"[^a-z0-9]", "", str(x).lower())


def _round(x, n=4):
    return round(x, n) if isinstance(x, float) else x


def _canon_comp(c):
    if c is None:
        return None
    s = str(c).upper()
    if s in ("ZIP", "FLATE", "ADOBE_DEFLATE"):
        return "DEFLATE"
    if s in ("RAW", "UNCOMPRESSED"):
        return "NONE"
    return s


def _color_ok(spec_color, meas, plan, extra):
    fmt = meas.get("format")
    req = spec_color.upper()
    if fmt == "TIFF":
        m = (meas.get("mode") or "").upper()
        if req == "RGB":
            if m == "RGB":
                return True, ""
            if m == "RGBA" and plan.get("transparent"):
                return True, "RGBA; RGB base with alpha"
            return False, f"file mode {m}"
        if req == "RGBA":
            return m == "RGBA", f"file mode {m}"
        if req == "CMYK":
            return m == "CMYK", f"file mode {m}"
        if req == "GRAYSCALE":
            return m in ("L", "LA"), f"file mode {m}"
        if req == "BITMAP":
            return m == "1", f"file mode {m}"
        return False, f"unknown requirement {spec_color}"
    m = meas.get("color_mode") or "UNKNOWN"
    if req == "RGBA":
        req = "RGB"
    if req == "RGB":
        if m == "RGB":
            return True, ""
        if m == "GRAYSCALE" and not extra.get("source_has_color"):
            return True, "source artwork is monochrome"
        if m == "MIXED_RGB_CMYK":
            ops = meas.get("color_ops") or {}
            if ops.get("RGB", 0) > 0:
                return True, "DeviceRGB present with minimal CMYK operators"
        return False, f"file colour mode {m}"
    if req == "CMYK":
        if m == "CMYK":
            return True, ""
        if m == "MIXED_RGB_CMYK":
            ops = meas.get("color_ops") or {}
            if ops.get("CMYK", 0) > 0:
                return True, "DeviceCMYK present"
        return False, f"file colour mode {m}"
    if req == "GRAYSCALE":
        return m == "GRAYSCALE", f"file colour mode {m}"
    return False, f"unknown requirement {spec_color}"


def _comp_ok(spec_c, meas):
    fmt = meas.get("format")
    req = _canon_comp(spec_c)
    if fmt == "TIFF":
        return _canon_comp(meas.get("compression")) == req, str(meas.get("compression")), "TIFF tag 259"
    if fmt == "PDF":
        filt = meas.get("content_filter_actual") or []
        if req == "NONE":
            return (not any("FlateDecode" in str(x) or "LZWDecode" in str(x) for x in filt)), ";".join(filt) if filt else "none", "raw content stream filter"
        if req == "DEFLATE":
            ok = any("FlateDecode" in str(x) for x in filt)
            return ok, ";".join(filt) if filt else "none", "raw content stream filter"
        return False, ";".join(filt) if filt else "none", "unsupported PDF filter request"
    if fmt == "EPS":
        ok = req == "NONE"
        return ok, meas.get("compression") or "UNKNOWN", "plain PostScript text"
    return False, "unknown", "unknown"


def _family_ok(spec_font, names, fonts):
    if not names:
        return False, "no font objects in the file"
    if fonts.get("substitution") and _norm(spec_font) != _norm(fonts.get("primary") or ""):
        return False, f"requested {spec_font!r}; used {fonts.get('primary')!r}"
    wanted = _norm(fonts.get("primary") or spec_font)
    hits = [n for n in names if wanted and wanted in _norm(n)]
    return bool(hits), "" if hits else f"fonts {names} do not include {spec_font!r}"


def _font_type_ok(spec_type, meas):
    fmt = meas.get("format")
    if fmt == "TIFF":
        return None, "not applicable to a raster file"
    s = str(spec_type).lower()
    if fmt == "PDF":
        types = []
        for f in meas.get("fonts") or []:
            types.append(str(f.get("subtype") or ""))
            types.extend(str(x) for x in f.get("descendant_types") or [])
        j = " ".join(types).lower()
        if "type3" in s or s.strip() == "3":
            return "/type3" in j, f"subtypes {types}"
        if "42" in s or "truetype" in s:
            return ("cidfonttype2" in j or "truetype" in j), f"subtypes {types}"
        return None, "unrecognised font type"
    if fmt == "EPS":
        vals = [f.get("font_type") for f in meas.get("fonts") or []]
        if "type3" in s or s.strip() == "3":
            return 3 in vals, f"font types {vals}"
        if "42" in s or "truetype" in s:
            return 42 in vals, f"font types {vals}"
        return None, "unrecognised font type"
    return None, "unknown format"


def contract_paths(spec: Spec, plan: dict) -> list[tuple[str, str, str]]:
    out = []
    if not spec.output_contract:
        return out
    fig = plan.get("file_name")
    for field, value in spec.output_contract.items():
        fn = _norm(field)
        vp = value if isinstance(value, str) else None
        if vp is None and isinstance(value, dict):
            for k in ("file", "path", "filename", "file_name", "target", "value"):
                if k in value and isinstance(value[k], str):
                    vp = value[k]
                    break
        kind = None
        if "preflight" in fn or "report" in fn or "check" in fn:
            kind = "preflight"
        elif fn == "result" or fn.endswith("result"):
            kind = "result"
        elif any(w in fn for w in ("figure", "image", "artwork", "file", "tiff", "pdf", "eps", "export", "output")):
            kind = "figure"
        elif vp:
            if vp.lower().endswith((".tif", ".tiff", ".pdf", ".eps")):
                kind = "figure"
            elif vp.lower().endswith(".json"):
                kind = "preflight"
        if kind and vp:
            v = vp.replace("\\", "/").lstrip("./")
            if v and not v.startswith("/") and ".." not in Path(v).parts:
                base = {"figure": fig, "preflight": "preflight.json", "result": "result.json"}[kind]
                if v != base:
                    out.append((field, v, kind))
    seen = set()
    uniq = []
    for x in out:
        if (x[1], x[2]) not in seen:
            seen.add((x[1], x[2]))
            uniq.append(x)
    return uniq


def contract_map(spec: Spec, plan: dict, extra_figs: dict, extra_pres: dict, extra_res: dict):
    fig = plan.get("file_name")
    declared = spec.output_contract
    issues = []
    if not declared:
        return {"figure": fig, "preflight": "preflight.json"}, issues
    out = {}
    for field, value in declared.items():
        fn = _norm(field)
        vp = value if isinstance(value, str) else None
        if vp is None and isinstance(value, dict):
            for k in ("file", "path", "filename", "file_name", "target", "value"):
                if k in value and isinstance(value[k], str):
                    vp = value[k]
                    break
        kind = None
        if "preflight" in fn or "report" in fn or "check" in fn:
            kind = "preflight"
        elif fn == "result" or fn.endswith("result"):
            kind = "result"
        elif any(w in fn for w in ("figure", "image", "artwork", "file", "tiff", "pdf", "eps", "export", "output")):
            kind = "figure"
        elif vp:
            if vp.lower().endswith((".tif", ".tiff", ".pdf", ".eps")):
                kind = "figure"
            elif vp.lower().endswith(".json"):
                kind = "preflight"
        if kind == "figure":
            if vp and vp in extra_figs:
                out[field] = extra_figs[vp]
            elif vp and vp == fig:
                out[field] = fig
            elif vp and not vp.lower().endswith((".tif", ".tiff", ".pdf", ".eps")):
                out[field] = fig
            elif vp:
                out[field] = None
                issues.append(f"contract field {field!r} requests {vp!r}, not produced")
            else:
                out[field] = fig
        elif kind == "preflight":
            out[field] = extra_pres.get(vp, "preflight.json") if vp else "preflight.json"
        elif kind == "result":
            out[field] = extra_res.get(vp, "result.json") if vp else "result.json"
        else:
            out[field] = None
            issues.append(f"contract field {field!r} cannot be mapped")
    return out, issues


def build_gate(spec: Spec, plan: dict, meas: dict, prep: dict, fonts: dict,
               export: dict, compare: dict | None, ref: dict | None,
               plot: dict, extra: dict, candidates: list[dict], chosen: int):
    checks: list[dict] = []
    uncertainty: list[str] = []
    limitations: list[str] = []
    unverified: list[str] = []

    def ck(name, required, measured, passed, **kw):
        x = {"name": name, "required": required, "measured": measured, "pass": bool(passed)}
        x.update(kw)
        checks.append(x)

    fmt = meas.get("format") or plan.get("format")
    is_tiff = fmt == "TIFF"
    layout = prep.get("layout") or {}
    lines = prep.get("lines") or {}
    fit_scale = prep.get("fit_scale") or 1.0
    source_color = extra.get("source_has_color")

    out_path = Path(plan.get("output_path", ""))
    exists = out_path.is_file()
    ck("file_name", spec.file_name or plan.get("file_name"), plan.get("file_name"),
       bool(exists and plan.get("file_name") == (spec.file_name or plan.get("file_name"))),
       source=spec.file_name_source or "requirements",
       method="exact file_name under the output directory")
    ck("file_exists", spec.file_name or plan.get("file_name"), bool(exists), exists,
       method="os.path.isfile")
    if not exists:
        uncertainty.append(f"figure {plan.get('file_name')!r} was not produced")

    ck("format", spec.fmt or fmt, meas.get("format"),
       str(meas.get("format") or "").upper() == str(spec.fmt or fmt).upper(),
       source=spec.sources.get("format") or "file extension",
       method="magic/container parser")

    dpi = plan.get("dpi") or 72.0
    tol = max(0.25, 12.7 / dpi) if is_tiff else 0.15
    dims_ok = True
    for name, reqv, measv, src in (("width_mm", spec.width_mm, meas.get("width_mm"), spec.width_source),
                                   ("height_mm", spec.height_mm, meas.get("height_mm"), spec.height_source)):
        if reqv is not None:
            ok = measv is not None and abs(measv - reqv) <= tol
            dims_ok &= ok
            ck(name, _round(reqv), _round(measv), ok, tolerance_mm=_round(tol),
               source=src or "requirements",
               method="pixels/dpi tags (raster); page box (vector)")
    if spec.width_mm is not None and spec.height_mm is not None:
        ck("physical_size_mm", [_round(spec.width_mm), _round(spec.height_mm)],
           [_round(meas.get("width_mm")), _round(meas.get("height_mm"))], dims_ok,
           tolerance_mm=_round(tol), method="same measurements as width/height")

    if spec.dpi is not None:
        if is_tiff:
            md = meas.get("dpi")
            ok = bool(md) and all(float(x) >= spec.dpi - 0.5 for x in md)
            ck("dpi", spec.dpi, md, ok, source=spec.dpi_source, method="TIFF tags 282/283/296")
        elif meas.get("embedded_image_count", 0) == 0:
            ck("dpi", spec.dpi, "not applicable: vector page, no raster image", True,
               applicable=False, source=spec.dpi_source,
               method="image XObject/colorimage scan")
        else:
            md = meas.get("image_min_dpi")
            ok = md is not None and md >= spec.dpi - 0.5
            ck("dpi", spec.dpi, _round(md), ok, source=spec.dpi_source,
               method="pdfimages/content cm/Do or EPS rectclip/colorimage")
            srcs = extra.get("source_images") or []
            nat = [x.get("native_dpi") for x in srcs if x.get("native_dpi")]
            if nat and min(nat) < spec.dpi:
                limitations.append("source raster native ppi is lower than requested dpi; it was resampled at export, no new native detail is claimed")

    if spec.color_mode is not None:
        ok, note = _color_ok(spec.color_mode, meas, plan, extra)
        ck("color_mode", spec.color_mode, meas.get("color_mode"), ok, source=spec.color_source,
           method="mode/Pillow, PDF colour operators/spaces, EPS setrgbcolor/setcmykcolor/setgray and image components",
           note=note)
        if not ok:
            uncertainty.append("colour requirement not met: " + note)

    if spec.compression is not None:
        ok, m, method = _comp_ok(spec.compression, meas)
        ck("compression", spec.compression, m, ok, source=spec.compression_source, method=method)
        if not ok:
            limitations.append(f"compression {spec.compression!r} cannot be carried by {fmt}")

    names = meas.get("font_names") or []
    if spec.font_family:
        if is_tiff:
            applied = fonts.get("primary") or spec.font_family
            ok = _norm(applied) == _norm(spec.font_family)
            ck("font_family", spec.font_family, applied, ok, source=spec.font_source,
               method="font applied to Text artists in the render that produced the TIFF")
        else:
            ok, note = _family_ok(spec.font_family, names, fonts)
            if not names and (fonts.get("text_count") or 0) == 0:
                ok, note = True, "no text in figure"
            ck("font_family", spec.font_family, names, ok, source=spec.font_source,
               method="embedded font names", note=note)
        if not ok:
            uncertainty.append("font family requirement not met")
    if spec.font_embed is not None:
        if is_tiff:
            ck("fonts_embedded", spec.font_embed, "not applicable: raster", True, applicable=False,
               method="raster file has no font objects")
        else:
            emb = meas.get("fonts_embedded")
            no_text = (fonts.get("text_count") or 0) == 0 and not names
            if spec.font_embed:
                if no_text:
                    ck("fonts_embedded", True, "no text/fonts", True, applicable=False,
                       method="no text artists")
                else:
                    ck("fonts_embedded", True, emb, emb is True,
                       method="PDF FontFile*/Type3 CharProcs; EPS FontType 3 CharStrings/embedded fonts")
                    if emb is not True:
                        uncertainty.append("font embedding not met or not measurable")
            else:
                ck("fonts_embedded", False, emb, True,
                   method="embedding not required; embedded fonts allowed")
    if spec.font_type:
        ok, note = _font_type_ok(spec.font_type, meas)
        if ok is not None:
            ck("font_type", spec.font_type,
               [{"name": f.get("name"), "subtype": f.get("subtype")} if fmt == "PDF"
                else {"name": f.get("name"), "font_type": f.get("font_type")}
                for f in meas.get("fonts") or []], ok, method="font dictionaries/resource blocks", note=note)

    if spec.transparent is not None:
        ok = meas.get("transparent") is not None and bool(meas.get("transparent")) == bool(spec.transparent)
        ck("transparent", bool(spec.transparent), meas.get("transparent"), ok,
           source=spec.transparency_source or "requirements",
           method="Pillow alpha channel (TIFF) or actual ghostscript alpha render / content background-fill heuristic")
        if not ok:
            uncertainty.append("transparency requirement not met")
        if fmt == "EPS" and extra.get("partial_alpha_artists"):
            limitations.append(f"EPS has no object-level alpha; {extra['partial_alpha_artists']} semi-transparent artist(s) were flattened")
            if spec.transparent:
                uncertainty.append("EPS background transparency preserved, but object-level alpha was flattened")

    if spec.min_linewidth_pt is not None:
        if is_tiff:
            applied = lines.get("min_applied")
            effective = applied * fit_scale if applied is not None else None
            ok = effective is not None and effective >= spec.min_linewidth_pt - 0.01
            ck("min_line_width_pt", _round(spec.min_linewidth_pt), _round(effective), ok,
               source=spec.linewidth_source or "requirements",
               method="minimum visible stroke/marker edge in the prepared render, multiplied by the recorded fit scale; raster does not encode line widths")
            limitations.append("TIFF line width is enforced in the render context; it cannot be re-measured as a vector property")
        else:
            md = meas.get("min_linewidth_pt")
            if md is None:
                ok = not meas.get("has_vector")
                ck("min_line_width_pt", _round(spec.min_linewidth_pt), None, ok,
                   method="stroke operators in the PDF content stream/EPS body", note="no stroked path found")
            else:
                ok = md >= spec.min_linewidth_pt - 0.01
                ck("min_line_width_pt", _round(spec.min_linewidth_pt), _round(md), ok,
                   method="effective stroke width (CTM/wrapper scale included)")

    if spec.max_file_size_bytes is not None:
        unit = spec.max_file_size_unit or "BYTES"
        mult = {"KB": 1024, "MB": 1024 * 1024, "BYTES": 1}[unit]
        bytes_ = meas.get("bytes")
        val = None if bytes_ is None else bytes_ / mult
        ok = bytes_ is not None and bytes_ <= spec.max_file_size_bytes
        ck("max_file_size_" + unit.lower(), spec.max_file_size_value, _round(val), ok,
           source=spec.max_file_size_source or "requirements", unit=unit,
           required_bytes=spec.max_file_size_bytes, measured_bytes=bytes_,
           method="os.stat of the finished file")
        if not ok:
            uncertainty.append("file size limit not met")

    if spec.require_vector is True:
        if is_tiff:
            ck("vector_preserved", True, False, False,
               method="TIFF is raster; vector primitives cannot be retained")
            uncertainty.append("vector preservation requested for a raster format")
        else:
            ok = bool(meas.get("has_vector"))
            ck("vector_preserved", True, bool(meas.get("has_vector")), ok,
               source=spec.vector_source or "requirements",
               method="path/paint/text operators; image XObjects/colorimage count",
               vector_ops=meas.get("vector_ops"), embedded_images=meas.get("embedded_image_count"))

    missing = list(fonts.get("missing_chars") or [])
    gw = list(extra.get("glyph_warnings") or [])
    text_count = fonts.get("text_count") or 0
    ck("text_complete", True if text_count else "not applicable: no text",
       {"missing_chars": missing, "glyph_warnings": gw, "text_artists": text_count},
       (not missing and not gw), applicable=bool(text_count),
       method="font cmap coverage plus renderer missing-glyph warnings")
    if missing:
        uncertainty.append(f"uncovered glyphs: {missing}")
    if gw:
        uncertainty.append("renderer reported missing glyphs in the final save")

    overflow = layout.get("overflow_after") or []
    fit_needed = layout.get("fit") == "tight"
    save_fit = export.get("fit")
    if not overflow and not fit_needed:
        clip_ok = True
    elif fit_needed:
        clip_ok = save_fit == "tight_bbox_scale" and not export.get("error")
    else:
        clip_ok = False
    ck("no_clipped_text", True,
       {"overflow_artists": len(overflow), "fit": save_fit or "none",
        "layout_mode": layout.get("mode"), "methods": layout.get("methods")},
       clip_ok, method="display-space Text bbox audit; whole-content tight fit if needed")
    if fit_needed:
        if save_fit == "tight_bbox_scale":
            limitations.append("content was scaled into the requested page (tight-bbox fit) to avoid clipping")
        else:
            uncertainty.append("clipping could not be repaired")

    readable = meas.get("readable") is True
    ck("readable", True, readable, readable,
       method="Pillow/pypdf/DSC parse of the finished file")
    if meas.get("render_verified"):
        r = meas.get("render") or {}
        not_blank = True
        if compare is not None:
            not_blank = compare.get("ink_file_px", 0) > 0
        elif is_tiff and meas.get("blank") is not None:
            not_blank = not bool(meas.get("blank"))
        ck("not_blank", True, not_blank, not_blank,
           method=f"actual file rendered with {meas.get('renderer')} and inspected; ink px from comparison")
    else:
        struct = bool(meas.get("vector_ops") or meas.get("embedded_image_count") or meas.get("text_extractable") or text_count)
        ck("not_blank", True, struct, struct, method="structural non-empty check; no external renderer")
        unverified.append("no external render of the finished PDF/EPS")

    # render gate: actual file render vs reference render of the prepared figure
    render_ok = False
    render_applicable = False
    render_reason = ""
    if compare is not None and meas.get("render_verified") and (ref or {}).get("path"):
        render_applicable = True
        render_ok = bool(compare.get("match"))
        ck("render_match", "file render matches source reference", compare, render_ok,
           method="actual file rendered at 96 dpi (ghostscript/poppler) and compared with the reference render: ink mask xor/union, ink ratio, bbox IoU, luma MAE")
        if not render_ok:
            uncertainty.append("render gate failed: the file render does not match the reference render")
    else:
        ck("render_match", "file render matches source reference", None, True, applicable=False,
           method="no reference/file render pair available")
        unverified.append("render gate unavailable; no raster comparison was performed")

    if extra.get("layout_error"):
        uncertainty.append("layout: " + str(extra["layout_error"]))
    for a in spec.assumptions:
        uncertainty.append("requirement reading assumption: " + a)
    for w in spec.warnings:
        uncertainty.append("requirement warning: " + w)
    if spec.unknown_keys:
        uncertainty.append("unmapped requirement keys: " + ", ".join(spec.unknown_keys))
    if fonts.get("fallback_families"):
        limitations.append("glyphs missing from the requested primary font were rendered with fallback fonts: "
                           + ", ".join(fonts["fallback_families"][:8]))
    if export.get("error"):
        uncertainty.append("export note: " + str(export["error"]))
    if (prep.get("layout") or {}).get("mode"):
        pass

    check_map = {c["name"]: c for c in checks}
    all_pass = all(c["pass"] for c in checks) if checks else False
    failed = [c["name"] for c in checks if not c["pass"]]
    report = {
        "schema": "render-gate/v1",
        "skill": SKILL,
        "skill_version": VERSION,
        "case_id": spec.case_id,
        "file": {"name": spec.file_name, "path": str(out_path), "format": meas.get("format"),
                 "bytes": meas.get("bytes")},
        "all_pass": all_pass,
        "check_count": len(checks),
        "passed_count": sum(1 for c in checks if c["pass"]),
        "failed_checks": failed,
        "checks": check_map,
        "checks_list": checks,
        "gate": {
            "render_gate": compare if render_applicable else None,
            "render_gate_applicable": render_applicable,
            "render_gate_pass": render_ok if render_applicable else None,
            "renderer": meas.get("renderer"),
            "reference_render": ref,
            "layout": layout,
            "fit_scale": fit_scale,
            "layout_mode": prep.get("layout_mode"),
            "candidates": candidates,
            "chosen_candidate": chosen,
        },
        "measured_file": {
            "format": meas.get("format"), "bytes": meas.get("bytes"),
            "width_px": meas.get("width_px"), "height_px": meas.get("height_px"),
            "width_mm": _round(meas.get("width_mm")), "height_mm": _round(meas.get("height_mm")),
            "dpi": meas.get("dpi") if is_tiff else (meas.get("image_min_dpi") if meas.get("embedded_image_count", 0) else "vector"),
            "color_mode": meas.get("color_mode"), "compression": meas.get("compression") if is_tiff else (meas.get("content_filter_actual") if fmt == "PDF" else meas.get("compression")),
            "font_names": meas.get("font_names"), "fonts_embedded": meas.get("fonts_embedded"),
            "transparent": meas.get("transparent"), "min_linewidth_pt": meas.get("min_linewidth_pt") if not is_tiff else (lines.get("min_applied") * fit_scale if lines.get("min_applied") else None),
            "vector_ops": meas.get("vector_ops"), "has_vector": meas.get("has_vector"),
            "embedded_images": meas.get("embedded_image_count", len(meas.get("images") or [])),
            "render_verified": bool(meas.get("render_verified")),
        },
        "measurement": meas,
        "requirements": spec_summary(spec),
        "export_context": {
            "export": {k: v for k, v in export.items() if k != "attempts"},
            "attempts": export.get("attempts"),
            "font_plan": fonts, "prepare": prep, "plot": plot,
            "source_has_color": source_color,
            "partial_alpha_artists": extra.get("partial_alpha_artists"),
            "source_images": extra.get("source_images"),
        },
        "uncertainty": uncertainty,
        "limitations": limitations,
        "unverified": unverified,
        "notes": {
            "external_render_claim": "actual render performed" if meas.get("render_verified") else "no external render claim",
            "gate_purpose": "the render gate compares the real exported file with the reference render of the prepared figure",
        },
    }
    return report


def build_result(spec: Spec, plan: dict, pf: dict, extra: dict, artifacts: dict,
                 exit_code: int, candidates: list[dict], chosen: int) -> dict:
    contract, issues = contract_map(spec, plan, artifacts.get("figures", {}),
                                    artifacts.get("preflights", {}), artifacts.get("results", {}))
    fig_exists = bool(artifacts.get("figure_abs") and Path(artifacts["figure_abs"]).is_file())
    status = "success" if (pf.get("all_pass") and fig_exists and not issues) else "partial"
    uncertainty = list(pf.get("uncertainty") or []) + issues
    if not fig_exists:
        uncertainty.append("figure was not produced")
    uncertainty.extend("unverified: " + x for x in pf.get("unverified") or [])
    return {
        "schema": "contest-result/v1",
        "case_id": spec.case_id,
        "status": status,
        "skill": SKILL,
        "skill_version": VERSION,
        "outputs": {
            "figure": artifacts.get("figure_abs"), "preflight": artifacts.get("preflight_abs"),
            "result": artifacts.get("result_abs"),
        },
        "output_contract": contract,
        "summary": {
            "all_pass": pf.get("all_pass"), "check_count": pf.get("check_count"),
            "passed_count": pf.get("passed_count"), "failed_checks": pf.get("failed_checks"),
            "figure_written": fig_exists, "figure_bytes": (extra.get("export") or {}).get("bytes"),
            "layout_mode": (pf.get("gate") or {}).get("layout_mode"),
            "fit_scale": (pf.get("gate") or {}).get("fit_scale"),
            "render_gate": (pf.get("gate") or {}).get("render_gate_pass"),
        },
        "gate": {
            "render_gate": (pf.get("gate") or {}).get("render_gate"),
            "layout_mode": (pf.get("gate") or {}).get("layout_mode"),
            "fit_scale": (pf.get("gate") or {}).get("fit_scale"),
            "candidates": candidates,
            "chosen_candidate": chosen,
        },
        "uncertainty": uncertainty,
        "limitations": pf.get("limitations") or [],
        "unverified": pf.get("unverified") or [],
        "spec": spec_summary(spec),
        "preflight": pf,
        "run": {
            "script": "export_artwork.py", "skill": SKILL, "skill_version": VERSION,
            "exit_code": int(exit_code), "format": plan.get("format"),
            "file_name": plan.get("file_name"), "python": platform.python_version(),
            "matplotlib": extra.get("matplotlib_version"),
        },
        "environment": {"network_used": False, "model_requests": 0, "needs_credentials": False},
    }


def _jsonable(o):
    if o is None or isinstance(o, (str, int, bool)):
        return o
    if isinstance(o, float):
        if math.isnan(o) or math.isinf(o):
            return None
        return o
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [_jsonable(v) for v in o]
    try:
        import numpy as np
        if isinstance(o, np.generic):
            return _jsonable(o.item())
        if isinstance(o, np.ndarray):
            return _jsonable(o.tolist())
    except Exception:
        pass
    try:
        if hasattr(o, "numerator") and hasattr(o, "denominator"):
            return float(o.numerator) / float(o.denominator) if o.denominator else None
        return float(o)
    except Exception:
        return str(o)


def write_json(path: str | Path, obj: dict) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(_jsonable(obj), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, p)
