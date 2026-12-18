# B direction (render-contract): independent implementation module.
# This file is part of the curve-svg-render-contract skill.
"""Validation and evidence for direction A (measurement truth)."""
from __future__ import annotations

import math

import numpy as np


def _interp(x, xs, ys):
    if not xs:
        return None
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            t = (x - xs[i]) / (xs[i + 1] - xs[i]) if xs[i + 1] != xs[i] else 0.0
            return ys[i] + t * (ys[i + 1] - ys[i])
    return ys[-1]


def validate_lines(points, mask, box):
    x0, x1, y0, y1 = box["x0"], box["x1"], box["y0"], box["y1"]
    pw = max(1, x1 - x0)
    if not points or mask is None or not mask.any():
        return {"n": len(points or []), "mask_pixels": int(mask.sum()) if mask is not None else 0,
                "mask_coverage": 0.0, "column_coverage": 0.0, "x_span": 0.0,
                "x_span_mask": 0.0, "warnings": ["no recovered points or empty series mask"]}
    xs = [p["px"] for p in points]
    ys = [p["py"] for p in points]
    # sample at mask pixel columns
    mask_cols = np.where(mask[y0 + 1:y1, x0 + 1:x1].any(axis=0))[0] + x0 + 1
    mask_xspan = (mask_cols.max() - mask_cols.min()) / pw if len(mask_cols) else 0.0
    covered_px = 0
    total_px = 0
    covered_cols = 0
    for x in mask_cols:
        col_ys = np.where(mask[y0 + 1:y1, x])[0] + y0 + 1
        if len(col_ys) == 0:
            continue
        pred = _interp(x, xs, ys)
        total_px += len(col_ys)
        if pred is None:
            continue
        # Markers and thick lines legitimately have vertical extent around the
        # recovered centre line; use a tolerance that admits marker glyphs.
        hit = np.abs(col_ys - pred) <= 6.0
        covered_px += int(hit.sum())
        if hit.any():
            covered_cols += 1
    mask_coverage = covered_px / total_px if total_px else 0.0
    column_coverage = covered_cols / len(mask_cols) if len(mask_cols) else 0.0
    x_span = (max(xs) - min(xs)) / pw
    warnings = []
    if mask_coverage < 0.75:
        warnings.append(f"series mask coverage {mask_coverage:.2f} < 0.75")
    if column_coverage < 0.75:
        warnings.append(f"series column coverage {column_coverage:.2f} < 0.75")
    if x_span < 0.15 and len(points) < 0.2 * pw:
        warnings.append(f"recovered x-span only {x_span:.2f} of the plot width")
    return {"n": len(points), "mask_pixels": int(mask.sum()),
            "mask_coverage": float(mask_coverage), "column_coverage": float(column_coverage),
            "x_span": float(x_span), "x_span_mask": float(mask_xspan),
            "mask_columns": int(len(mask_cols)), "warnings": warnings}


def validate_bars(bars, mask, box):
    x0, x1, y0, y1 = box["x0"], box["x1"], box["y0"], box["y1"]
    pw = max(1, x1 - x0)
    if not bars or mask is None or not mask.any():
        return {"n_bars": len(bars or []), "mask_pixels": int(mask.sum()) if mask is not None else 0,
                "mask_coverage": 0.0, "x_span": 0.0, "warnings": ["no recovered bars or empty series mask"]}
    total = int(mask[y0 + 1:y1, x0 + 1:x1].sum())
    covered = 0
    if total:
        for b in bars:
            xa = int(round(b["px"] - b["width_px"] / 2)) - 1
            xb = int(round(b["px"] + b["width_px"] / 2)) + 2
            ya = int(round(b["py"])) - 1
            yb = int(round(b["base_px"])) + 2
            xa, xb = max(x0 + 1, xa), min(x1, xb)
            ya, yb = max(y0 + 1, ya), min(y1, yb)
            covered += int(mask[ya:yb, xa:xb].sum())
    mask_coverage = covered / total if total else 0.0
    xs = [b["px"] for b in bars]
    x_span = (max(xs) - min(xs)) / pw if len(xs) >= 2 else 0.0
    warnings = []
    if mask_coverage < 0.70:
        warnings.append(f"bar mask coverage {mask_coverage:.2f} < 0.70")
    if len(bars) < 1:
        warnings.append("no bars recovered")
    return {"n_bars": len(bars), "mask_pixels": int(mask.sum()),
            "mask_coverage": float(mask_coverage), "x_span": float(x_span),
            "warnings": warnings}


def evaluate(series, extracted, masks, box, xcal, ycal):
    per = {}
    warnings = []
    for s in series:
        nm = s["name"]
        d = extracted.get(nm, {})
        if s.get("kind") == "bar":
            ev = validate_bars(d.get("bars", []), masks.get(nm), box)
            ev["kind"] = "bar"
        else:
            ev = validate_lines(d.get("points", []), masks.get(nm), box)
            ev["kind"] = "line"
        ev["color"] = s.get("color")
        ev["color_hex"] = "#%02x%02x%02x" % tuple(s["color"]) if s.get("color") else None
        per[nm] = ev
        warnings.extend([f"{nm}: {w}" for w in ev.get("warnings", [])])
    return per, warnings


def decide_status(xcal, ycal, per, required_ok=True):
    reasons = []
    if xcal is None or xcal.confidence not in ("high", "medium"):
        reasons.append("x-axis calibration is not high/medium confidence")
    if ycal is None or ycal.confidence not in ("high", "medium"):
        reasons.append("y-axis calibration is not high/medium confidence")
    if not per:
        reasons.append("no series found")
    for nm, ev in per.items():
        if ev.get("kind") == "bar":
            if ev.get("n_bars", 0) < 1:
                reasons.append(f"series {nm} has no bars")
            elif ev.get("mask_coverage", 0) < 0.55:
                reasons.append(f"series {nm} bar mask coverage {ev.get('mask_coverage', 0):.2f} is low")
        else:
            if ev.get("n", 0) < 2:
                reasons.append(f"series {nm} has too few points")
            elif ev.get("mask_coverage", 0) < 0.55:
                reasons.append(f"series {nm} mask coverage {ev.get('mask_coverage', 0):.2f} is low")
    if not required_ok:
        reasons.append("required outputs are incomplete")
    return ("success" if not reasons else "partial"), reasons
