# B direction (render-contract): independent implementation module.
# This file is part of the curve-svg-render-contract skill.
"""Pixel <-> value calibration for curve digitization (direction A)."""
from __future__ import annotations

import math

import numpy as np


def _scaled(v, log):
    return math.log10(v) if log else v


def _robust_fit(coords, values, log):
    """Fit scaled_value = a*coord + b with simple outlier rejection."""
    coords = np.asarray(coords, dtype=float)
    vals = np.asarray([_scaled(v, log) for v in values], dtype=float)
    if len(coords) < 2:
        return None
    keep = np.ones(len(coords), dtype=bool)
    a = b = None
    for _ in range(3):
        if keep.sum() < 2:
            break
        A = np.vstack([coords[keep], np.ones(keep.sum())]).T
        try:
            sol, *_ = np.linalg.lstsq(A, vals[keep], rcond=None)
        except Exception:
            return None
        a, b = float(sol[0]), float(sol[1])
        if not np.isfinite(a) or not np.isfinite(b) or a == 0:
            return None
        resid = np.abs(vals - (a * coords + b)) / max(abs(a), 1e-12)
        med = float(np.median(resid[keep])) if keep.any() else 0.0
        newkeep = resid <= max(1.5, med * 3.0 + 0.5)
        if newkeep.sum() < 2 or (newkeep == keep).all():
            break
        keep = newkeep
    if a is None:
        return None
    resid = np.abs(vals - (a * coords + b)) / max(abs(a), 1e-12)
    rms = float(np.sqrt(np.mean(resid[keep] ** 2))) if keep.any() else float("inf")
    return {"a": a, "b": b, "rms_px": rms, "inliers": int(keep.sum()),
            "residuals_px": [float(x) for x in resid]}


def _dedupe_positions(positions, lengths=None, tol=1.5):
    order = sorted(range(len(positions)), key=lambda i: positions[i])
    out = []
    for i in order:
        p = float(positions[i])
        if out and abs(p - out[-1][0]) <= tol:
            # keep the longer tick / average position
            lp = lengths[i] if (lengths is not None and i < len(lengths)) else 1
            if lp > out[-1][1]:
                out[-1] = [p, lp]
            continue
        out.append([p, lengths[i] if (lengths is not None and i < len(lengths)) else 1])
    return [o[0] for o in out], [o[1] for o in out]


def _pair_candidate(coords, values, log, tol=3.0):
    """Try to pair coordinate positions (increasing with value) with values."""
    coords = sorted(coords)
    n = len(values)
    if n < 2 or len(coords) < 2:
        return None
    # exact count: pair in order
    if len(coords) == n:
        pairs = list(zip(coords, values))
        fit = _robust_fit([p for p, _ in pairs], [v for _, v in pairs], log)
        if fit and fit["a"] > 0:
            return pairs, fit
    # try first and last value against every pair of positions
    best = None
    for i in range(len(coords)):
        for j in range(i + 1, len(coords)):
            c0, c1 = coords[i], coords[j]
            if c1 <= c0:
                continue
            v0, v1 = values[0], values[-1]
            z0, z1 = _scaled(v0, log), _scaled(v1, log)
            if z1 == z0:
                continue
            a = (z1 - z0) / (c1 - c0)
            if a <= 0:
                continue
            b = z0 - a * c0
            matched = []
            used = set()
            total_err = 0.0
            for v in values:
                z = _scaled(v, log)
                pred = (z - b) / a
                k = min(range(len(coords)), key=lambda q: abs(coords[q] - pred))
                if abs(coords[k] - pred) <= tol and k not in used:
                    used.add(k)
                    matched.append((coords[k], v))
                    total_err += (coords[k] - pred) ** 2
            if len(matched) < 2:
                continue
            fit = _robust_fit([p for p, _ in matched], [v for _, v in matched], log)
            if not fit or fit["a"] <= 0:
                continue
            score = (len(matched), -round(fit["rms_px"], 3), c1 - c0)
            if best is None or score > best[0]:
                best = (score, matched, fit)
    if best:
        return best[1], best[2]
    return None


def _pair_subsets(coords, values, log, tol=3.0):
    """When fewer positions than values, try contiguous value subsets."""
    n = len(coords)
    if n < 2 or len(values) < n:
        return None
    best = None
    for start in range(0, len(values) - n + 1):
        sub = values[start:start + n]
        res = _pair_candidate(coords, sub, log, tol=tol)
        if res:
            matched, fit = res
            score = (len(matched), -round(fit["rms_px"], 3))
            if best is None or score > best[0]:
                best = (score, matched, fit)
    return best[1:] if best else None


def _scaled_to_value(z, log):
    if log:
        try:
            return float(10.0 ** z)
        except Exception:
            return None
    return float(z)


def _range_ok(fit, coord_edges, values, log):
    """Reject a fit whose inferred axis range excludes a declared tick.

    This disambiguates a missing edge tick: the wrong shift maps one of the
    declared ticks outside the box.
    """
    if not coord_edges or fit is None:
        return True
    c0, c1 = coord_edges
    z0 = fit["a"] * c0 + fit["b"]
    z1 = fit["a"] * c1 + fit["b"]
    v0, v1 = _scaled_to_value(z0, log), _scaled_to_value(z1, log)
    if v0 is None or v1 is None:
        return False
    if v1 < v0:
        v0, v1 = v1, v0
    span = v1 - v0
    if span <= 0:
        return False
    tol = 0.05 * span
    return all((v >= v0 - tol and v <= v1 + tol) for v in values)


def _pair_general(coords, values, log, coord_edges, tol=3.0, lengths=None):
    """Search value subsets and position subsets for a range-consistent fit."""
    m = len(coords)
    n = len(values)
    if m < 2 or n < 2:
        return None
    best = None
    for a in range(n - 1):
        for b in range(a + 1, n):
            v0, v1 = _scaled(values[a], log), _scaled(values[b], log)
            if v1 == v0:
                continue
            for i in range(m - 1):
                for j in range(i + 1, m):
                    c0, c1 = coords[i], coords[j]
                    if c1 <= c0:
                        continue
                    slope = (v1 - v0) / (c1 - c0)
                    if slope <= 0:
                        continue
                    b0 = v0 - slope * c0
                    matched = []
                    used = set()
                    for k in range(a, b + 1):
                        z = _scaled(values[k], log)
                        pred = (z - b0) / slope
                        q = min(range(m), key=lambda t: abs(coords[t] - pred))
                        if abs(coords[q] - pred) <= tol and q not in used:
                            used.add(q)
                            matched.append((coords[q], values[k]))
                    if len(matched) < 2:
                        continue
                    fit = _robust_fit([p for p, _ in matched], [v for _, v in matched], log)
                    if not fit or fit["a"] <= 0:
                        continue
                    if not _range_ok(fit, coord_edges, values, log):
                        continue
                    lens = [lengths[coords.index(p)] for p, _ in matched] if lengths else []
                    mean_len = float(np.mean(lens)) if lens else 0.0
                    sep = max(p for p, _ in matched) - min(p for p, _ in matched)
                    score = (len(matched), mean_len, -round(fit["rms_px"], 3), sep)
                    if best is None or score > best[0]:
                        best = (score, matched, fit)
    return best[1:] if best else None


class AxisCal:
    def __init__(self, orientation, atype, box, pairs, fit, source, confidence,
                 meta_range, render_ticks, detected_positions=None):
        self.orientation = orientation
        self.type = atype
        self.box = box
        self.pairs = pairs
        self.fit = fit
        self.source = source
        self.confidence = confidence
        self.meta_range = meta_range
        self.render_ticks = render_ticks or []
        self.detected_positions = detected_positions or []
        self.range = self._compute_range()

    def _coord(self, px):
        return px if self.orientation == "x" else -px

    def px2val(self, px):
        if not self.fit:
            return None
        z = self.fit["a"] * self._coord(px) + self.fit["b"]
        if self.type == "log":
            try:
                return float(10.0 ** z)
            except Exception:
                return None
        return float(z)

    def val2px(self, val):
        if not self.fit or self.fit["a"] == 0:
            return None
        if self.type == "log":
            if val is None or val <= 0:
                return None
            z = math.log10(val)
        else:
            z = float(val)
        c = (z - self.fit["b"]) / self.fit["a"]
        return c if self.orientation == "x" else -c

    def _compute_range(self):
        if self.meta_range and len(self.meta_range) == 2:
            lo, hi = float(self.meta_range[0]), float(self.meta_range[1])
            if hi > lo and (self.type != "log" or lo > 0):
                return (lo, hi)
        if self.fit:
            if self.orientation == "x":
                lo, hi = self.px2val(self.box["x0"]), self.px2val(self.box["x1"])
            else:
                lo, hi = self.px2val(self.box["y1"]), self.px2val(self.box["y0"])
            if lo is not None and hi is not None and hi > lo:
                lo, hi = float(lo), float(hi)
                # An inferred range can land a fraction of a pixel inside the
                # edge tick.  Expand (never shrink) to include every declared
                # tick so the redrawn axis shows the same tick set.
                tick_vals = [t["value"] for t in self.render_ticks if t.get("value") is not None]
                if tick_vals:
                    lo = min(lo, min(tick_vals))
                    hi = max(hi, max(tick_vals))
                return (lo, hi)
        if self.render_ticks:
            vals = [t["value"] for t in self.render_ticks]
            lo, hi = min(vals), max(vals)
            if hi > lo:
                return (float(lo), float(hi))
        return (0.0, 1.0)

    def evidence(self):
        return {
            "orientation": self.orientation, "type": self.type,
            "source": self.source, "confidence": self.confidence,
            "range": [self.range[0], self.range[1]],
            "fit": self.fit,
            "pairs": [[round(float(p), 2), v] for p, v in self.pairs],
            "detected_positions": [round(float(p), 2) for p in self.detected_positions],
        }


def _choose_position_set(position_sets, ticks, log, orientation, box, tol=3.0):
    best = None
    coord_edges = (box["x0"], box["x1"]) if orientation == "x" else (-box["y1"], -box["y0"])
    for name, positions, lengths in position_sets:
        if len(positions) < 2:
            continue
        pos, lens = _dedupe_positions(positions, lengths if lengths else None)
        # coords increasing with value: x = pos, y = -pos
        coords = [p if orientation == "x" else -p for p in pos]
        order = sorted(range(len(coords)), key=lambda i: coords[i])
        coords = [coords[i] for i in order]
        lens = [lens[i] for i in order]
        values = [t["value"] for t in ticks]
        # try all, and major-length subsets when tick marks carry lengths
        subsets = [(coords, lens, "all")]
        if lens:
            mx = max(lens)
            for frac in (0.75, 0.5):
                sel = [i for i in range(len(coords)) if lens[i] >= frac * mx]
                if len(sel) >= 2 and len(sel) < len(coords):
                    subsets.append(([coords[i] for i in sel], [lens[i] for i in sel], f"len>={frac}"))
        for sc, sl, tag in subsets:
            res = _pair_candidate(sc, values, log, tol=tol)
            if res is None:
                res = _pair_subsets(sc, values, log, tol=tol)
            if not res:
                continue
            matched, fit = res
            if not _range_ok(fit, coord_edges, values, log):
                continue
            # convert matched coords back to original pixel positions for evidence
            pairs = []
            for c, v in matched:
                px = c if orientation == "x" else -c
                pairs.append((px, v))
            lens_matched = []
            for c, v in matched:
                if c in coords:
                    lens_matched.append(lens[coords.index(c)])
            mean_len = float(np.mean(lens_matched)) if lens_matched else 0.0
            sep = max(c for c, _ in matched) - min(c for c, _ in matched)
            score = (len(matched), mean_len, -round(fit["rms_px"], 3), sep)
            if best is None or score > best[0]:
                best = (score, name, tag, positions, pairs, fit)
        # General search handles hidden edge ticks and a few spurious marks.
        res = _pair_general(coords, values, log, coord_edges, tol=tol, lengths=lens)
        if res:
            matched, fit = res
            pairs = []
            for c, v in matched:
                px = c if orientation == "x" else -c
                pairs.append((px, v))
            lens_matched = []
            for c, v in matched:
                if c in coords:
                    lens_matched.append(lens[coords.index(c)])
            mean_len = float(np.mean(lens_matched)) if lens_matched else 0.0
            sep = max(c for c, _ in matched) - min(c for c, _ in matched)
            score = (len(matched), mean_len, -round(fit["rms_px"], 3), sep)
            if best is None or score > best[0]:
                best = (score, name, "general", positions, pairs, fit)
    return best


def calibrate_axis(spec, box, ticks_detected, gridlines, orientation):
    atype = spec.get("type", "linear")
    log = atype == "log"
    meta_range = spec.get("range")
    ticks = spec.get("ticks") or []
    if log:
        ticks = [t for t in ticks if t.get("value") is not None and t["value"] > 0]
    values = [t["value"] for t in ticks]
    # render ticks: prefer declared ticks; keep labels
    render_ticks = [{"value": t["value"], "label": t.get("label")} for t in ticks]

    if orientation == "x":
        sets = [
            ("outward", [t["pos"] for t in ticks_detected.get("x_out", [])],
             [t["length"] for t in ticks_detected.get("x_out", [])]),
            ("inward", [t["pos"] for t in ticks_detected.get("x_in", [])],
             [t["length"] for t in ticks_detected.get("x_in", [])]),
            ("grid", gridlines.get("x", []), []),
        ]
        edges = (box["x0"], box["x1"])
    else:
        sets = [
            ("outward", [t["pos"] for t in ticks_detected.get("y_out", [])],
             [t["length"] for t in ticks_detected.get("y_out", [])]),
            ("inward", [t["pos"] for t in ticks_detected.get("y_in", [])],
             [t["length"] for t in ticks_detected.get("y_in", [])]),
            ("grid", gridlines.get("y", []), []),
        ]
        edges = (box["y1"], box["y0"])  # bottom, top
    meta_positions = []
    for t in ticks:
        if t.get("pixel") is not None:
            meta_positions.append({"pos": float(t["pixel"]), "length": 0})
    if len(meta_positions) >= 2:
        sets.insert(0, ("meta_pixels", [t["pos"] for t in meta_positions], []))

    # 1) declared ticks paired with detected tick positions (works without range)
    best = None
    if len(values) >= 2:
        best = _choose_position_set(sets, ticks, log, orientation, box)
    if best:
        score, name, tag, positions, pairs, fit = best
        conf = "high" if fit["rms_px"] <= 1.5 and fit["inliers"] >= 2 else (
            "medium" if fit["rms_px"] <= 3.0 else "low")
        cal = AxisCal(orientation, atype, box, pairs, fit, f"ticks:{name}:{tag}",
                      conf, meta_range, render_ticks, positions)
        if meta_range:
            # verify against the declared range at the box edges
            try:
                a_val = cal.px2val(box["x0"] if orientation == "x" else box["y1"])
                b_val = cal.px2val(box["x1"] if orientation == "x" else box["y0"])
                if a_val is not None and b_val is not None:
                    lo, hi = sorted((a_val, b_val))
                    if abs(lo - meta_range[0]) > 0.03 * max(1.0, abs(meta_range[1] - meta_range[0])) or \
                       abs(hi - meta_range[1]) > 0.03 * max(1.0, abs(meta_range[1] - meta_range[0])):
                        cal.confidence = "medium" if cal.confidence == "high" else "low"
                        cal.source += ":range_mismatch"
            except Exception:
                pass
        return cal

    # 2) declared range + plot-box edges (no tick positions needed)
    if meta_range and len(meta_range) == 2 and box.get("confidence") != "low":
        lo, hi = float(meta_range[0]), float(meta_range[1])
        if orientation == "x":
            c0, c1 = box["x0"], box["x1"]
        else:
            c0, c1 = -box["y1"], -box["y0"]
        z0, z1 = _scaled(lo, log), _scaled(hi, log)
        if c1 != c0 and z1 > z0:
            a = (z1 - z0) / (c1 - c0)
            b = z0 - a * c0
            fit = {"a": a, "b": b, "rms_px": 0.0, "inliers": 2,
                   "residuals_px": [0.0, 0.0]}
            pairs = [(box["x0"] if orientation == "x" else box["y1"], lo),
                     (box["x1"] if orientation == "x" else box["y0"], hi)]
            conf = "high" if box.get("confidence") == "high" else "medium"
            return AxisCal(orientation, atype, box, pairs, fit, "range+box", conf,
                           meta_range, render_ticks, [])

    # 3) fallback: first/last declared ticks on the box edges
    if len(values) >= 2:
        lo, hi = min(values), max(values)
        if orientation == "x":
            c0, c1 = box["x0"], box["x1"]
        else:
            c0, c1 = -box["y1"], -box["y0"]
        z0, z1 = _scaled(lo, log), _scaled(hi, log)
        if c1 != c0 and z1 > z0:
            a = (z1 - z0) / (c1 - c0)
            b = z0 - a * c0
            fit = {"a": a, "b": b, "rms_px": 0.0, "inliers": 2,
                   "residuals_px": [0.0, 0.0]}
            pairs = [(box["x0"] if orientation == "x" else box["y1"], lo),
                     (box["x1"] if orientation == "x" else box["y0"], hi)]
            return AxisCal(orientation, atype, box, pairs, fit, "tick_extremes_on_box",
                           "low", meta_range, render_ticks, [])

    # 4) fraction axis with no range/ticks: frame height represents 0..1
    if atype == "fraction":
        lo, hi = (0.0, 1.0)
        if orientation == "x":
            c0, c1 = box["x0"], box["x1"]
        else:
            c0, c1 = -box["y1"], -box["y0"]
        a = (hi - lo) / (c1 - c0)
        b = lo - a * c0
        fit = {"a": a, "b": b, "rms_px": 0.0, "inliers": 2, "residuals_px": [0.0, 0.0]}
        return AxisCal(orientation, atype, box, [], fit, "fraction_default", "low",
                       None, render_ticks, [])

    return AxisCal(orientation, atype, box, [], None, "failed", "none",
                   meta_range, render_ticks, [])
