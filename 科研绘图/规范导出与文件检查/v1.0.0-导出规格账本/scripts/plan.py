"""Derive a concrete export plan from a parsed Requirement and the figure.

All arithmetic lives here so the preflight can cite how each target value was
obtained.  No artwork is modified in this module.
"""
from __future__ import annotations

import math
import os
from pathlib import Path, PurePosixPath

from spec import Requirement, MM_PER_IN, PT_PER_IN, FORMAT_EXT


def _safe_rel_name(name: str) -> tuple[str, str | None]:
    """Return a path relative to the output directory, or a sanitised name."""
    raw = str(name).replace("\\", "/").strip()
    if not raw:
        return "figure.tiff", "empty file_name replaced by figure.tiff"
    p = PurePosixPath(raw)
    note = None
    if p.is_absolute() or ".." in p.parts:
        p = PurePosixPath(p.name)
        note = f"unsafe file_name {raw!r} reduced to {str(p)!r}"
    if str(p) in ("", "."):
        p = PurePosixPath("figure.tiff")
        note = f"file_name {raw!r} reduced to figure.tiff"
    return str(p), note


def derive_plan(req: Requirement, fig, out_dir: str | Path) -> dict:
    fig_w_in = fig_h_in = None
    if fig is not None:
        try:
            fig_w_in, fig_h_in = [float(x) for x in fig.get_size_inches()]
        except Exception:
            fig_w_in = fig_h_in = None

    w, h = req.width_mm, req.height_mm
    unit_note = None
    # If width/height were unitless and the raw numbers match the figure's
    # current size in inches, the author almost certainly meant inches.
    if (
        w is not None and h is not None and fig_w_in and fig_h_in
        and not req.width_unit_explicit and not req.height_unit_explicit
        and req.width_raw and req.height_raw
    ):
        if (
            abs(fig_w_in - req.width_raw) / max(abs(fig_w_in), 1e-9) < 0.03
            and abs(fig_h_in - req.height_raw) / max(abs(fig_h_in), 1e-9) < 0.03
        ):
            w = req.width_raw * MM_PER_IN
            h = req.height_raw * MM_PER_IN
            unit_note = (
                "unitless width/height matched the figure's current figsize in inches; "
                "reinterpreted as inches"
            )
            req.width_mm, req.height_mm = w, h
            req.width_unit = req.height_unit = "in"
            req.width_unit_explicit = req.height_unit_explicit = True
            req.assumptions = [
                a for a in req.assumptions
                if not (("width" in a.lower() or "height" in a.lower()) and "interpreted as mm" in a)
            ]
            req.assumptions.append(unit_note)
            for key in ("width_mm", "height_mm"):
                if key in req.provenance:
                    req.provenance[key]["note"] = "unit=in (reinterpreted from the figure's figsize)"

    size_assumed = False
    if w is None and h is None:
        if fig_w_in and fig_h_in:
            w = fig_w_in * MM_PER_IN
            h = fig_h_in * MM_PER_IN
            size_assumed = True
            unit_note = "no physical size in requirements; kept the figure's current size"
    elif w is None and h is not None:
        if fig_w_in and fig_h_in:
            w = h * fig_w_in / fig_h_in
            unit_note = "width missing; derived from figure aspect ratio"
    elif h is None and w is not None:
        if fig_w_in and fig_h_in:
            h = w * fig_h_in / fig_w_in
            unit_note = "height missing; derived from figure aspect ratio"

    dpi = req.dpi if req.dpi else 300.0
    fmt = req.fmt or "TIFF"
    file_name, name_note = _safe_rel_name(req.file_name or f"figure.{FORMAT_EXT.get(fmt, 'tiff')}")
    # keep the extension consistent with file_name; normally already is
    out_path = Path(out_dir) / Path(file_name)

    width_in = height_in = None
    if w is not None and h is not None:
        width_in = w / MM_PER_IN
        height_in = h / MM_PER_IN
    expected_px = None
    if fmt == "TIFF" and width_in and height_in:
        expected_px = [int(round(width_in * dpi)), int(round(height_in * dpi))]
    page_pt = None
    if width_in and height_in:
        page_pt = [width_in * PT_PER_IN, height_in * PT_PER_IN]
    # For raster output the achievable physical size is quantised by the pixel
    # grid.  Choose the figure size that produces the rounded integer pixel
    # dimensions, so no avoidable rounding error is added by matplotlib's
    # truncation of figsize*dpi.
    render_width_in, render_height_in = width_in, height_in
    if fmt == "TIFF" and expected_px:
        render_width_in = expected_px[0] / dpi
        render_height_in = expected_px[1] / dpi

    effective_transparent = bool(req.transparent) if req.transparent is not None else False
    background = req.background if req.background and req.background != "transparent" else None
    color_mode = req.color_mode
    if fmt == "TIFF":
        if color_mode in (None, "RGB", "RGBA"):
            color_mode = "RGBA" if effective_transparent else ("RGB" if color_mode != "RGBA" else "RGBA")
        if color_mode == "CMYK" and effective_transparent:
            color_mode = "CMYK"
    elif color_mode in (None, "RGBA"):
        color_mode = "RGB"

    return {
        "format": fmt,
        "file_name": file_name,
        "file_name_note": name_note,
        "output_path": str(out_path),
        "width_mm": w,
        "height_mm": h,
        "width_in": width_in,
        "height_in": height_in,
        "render_width_in": render_width_in,
        "render_height_in": render_height_in,
        "dpi": dpi,
        "dpi_source": req.dpi_source or "default 300 (no dpi in requirements)",
        "expected_px": expected_px,
        "page_pt": page_pt,
        "size_assumed": size_assumed,
        "unit_note": unit_note,
        "transparent": effective_transparent,
        "background": background,
        "color_mode": color_mode,
        "compression": req.compression,
        "min_linewidth_pt": req.min_linewidth_pt,
        "max_file_size_bytes": req.max_file_size_bytes,
        "max_file_size_value": req.max_file_size_value,
        "max_file_size_unit": req.max_file_size_unit,
        "require_vector": req.require_vector,
        "font_family": req.font_family,
        "font_families": list(req.font_families),
        "font_embed": req.font_embed,
        "font_type": req.font_type,
        "page_geometry_note": None if (width_in and height_in) else "page size unavailable",
    }
