#!/usr/bin/env python3
"""Raw-text SVG reader for the agreed two-panel XRD template.

Reads figure.svg as text and records every relevant element together with
its byte span, so repairs can splice exact ranges and everything outside
the targeted ranges stays byte-identical. No re-serialisation happens here.

Element roles are inferred from geometry and content, never from assumed
ids: ids are used when present but the reader also works on anonymous SVG.
Stdlib only.
"""
from __future__ import annotations

import re
from pathlib import Path

TEXT_RE = re.compile(r"<text\b[^>]*>.*?</text\s*>", re.S)
OPEN_RE = re.compile(r"<text\b[^>]*>", re.S)
POLY_RE = re.compile(r"<polyline\b[^>]*/?>", re.S)
PATH_RE = re.compile(r"<path\b[^>]*/?>", re.S)
LINE_RE = re.compile(r"<line\b[^>]*/?>", re.S)
RECT_RE = re.compile(r"<rect\b[^>]*/?>", re.S)
ATTR_RE = re.compile(r'([\w:-]+)\s*=\s*"([^"]*)"')
TAGstrip_RE = re.compile(r"<[^>]+>")
NUM_RE = re.compile(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?")


def attrs(tag):
    return dict(ATTR_RE.findall(tag))


def fnum(v, default=None):
    try:
        return float(v)
    except Exception:
        return default


def inner_text(raw):
    """Concatenated character content of a <text> element (tspans included)."""
    body = raw[raw.index(">") + 1: raw.rindex("</")]
    return TAGstrip_RE.sub("", body)


def polyline_points(a):
    nums = [float(x) for x in NUM_RE.findall(a.get("points", ""))]
    return list(zip(nums[0::2], nums[1::2]))


def path_points(a):
    """Absolute M/L/H/V/Z polyline approximation of a path's d attribute."""
    d = a.get("d", "")
    pts = []
    cx = cy = 0.0
    for cmd, args in re.findall(r"([MLHVZmlhvz])\s*([^MLHVZmlhvz]*)", d):
        nums = [float(x) for x in NUM_RE.findall(args)]
        if cmd in "Mm":
            for i in range(0, len(nums) - 1, 2):
                cx, cy = (nums[i], nums[i + 1]) if cmd == "M" else (cx + nums[i], cy + nums[i + 1])
                pts.append((cx, cy))
        elif cmd in "Ll":
            for i in range(0, len(nums) - 1, 2):
                cx, cy = (nums[i], nums[i + 1]) if cmd == "L" else (cx + nums[i], cy + nums[i + 1])
                pts.append((cx, cy))
        elif cmd in "Hh":
            for n in nums:
                cx = n if cmd == "H" else cx + n
                pts.append((cx, cy))
        elif cmd in "Vv":
            for n in nums:
                cy = n if cmd == "V" else cy + n
                pts.append((cx, cy))
    return pts


class SvgDoc:
    def __init__(self, text):
        self.text = text
        self.texts = []
        self.curves = []
        self.lines = []
        self.rects = []
        m = re.search(r"<svg\b[^>]*>", text)
        svg_attrs = attrs(m.group(0)) if m else {}
        self.width = fnum(svg_attrs.get("width"), 1000.0)
        self.height = fnum(svg_attrs.get("height"), 440.0)
        vb = [fnum(x) for x in NUM_RE.findall(svg_attrs.get("viewBox", ""))]
        self.viewbox = vb if len(vb) == 4 else [0, 0, self.width, self.height]
        self._scan()

    def _scan(self):
        for m in TEXT_RE.finditer(self.text):
            raw = m.group(0)
            a = attrs(OPEN_RE.match(raw).group(0))
            self.texts.append({
                "id": a.get("id"), "span": (m.start(), m.end()),
                "content": inner_text(raw), "raw": raw,
                "x": fnum(a.get("x"), 0.0), "y": fnum(a.get("y"), 0.0),
                "anchor": a.get("text-anchor", "start"),
                "fill": a.get("fill", "#000000"),
                "font_size": fnum(a.get("font-size"), 12.0),
                "transform": a.get("transform", ""),
                "attrs": a,
            })
        for rex, kind in ((POLY_RE, "polyline"), (PATH_RE, "path")):
            for m in rex.finditer(self.text):
                a = attrs(m.group(0))
                pts = polyline_points(a) if kind == "polyline" else path_points(a)
                if len(pts) < 2:
                    continue
                self.curves.append({
                    "id": a.get("id"), "kind": kind, "span": (m.start(), m.end()),
                    "raw": m.group(0), "stroke": a.get("stroke", "none"),
                    "stroke_width": fnum(a.get("stroke-width"), 1.0),
                    "fill": a.get("fill", "none"), "points": pts,
                    "geom_raw": a.get("points") if kind == "polyline" else a.get("d"),
                    "transform": a.get("transform", ""), "attrs": a,
                })
        for m in LINE_RE.finditer(self.text):
            a = attrs(m.group(0))
            self.lines.append({
                "id": a.get("id"), "span": (m.start(), m.end()), "raw": m.group(0),
                "x1": fnum(a.get("x1"), 0.0), "y1": fnum(a.get("y1"), 0.0),
                "x2": fnum(a.get("x2"), 0.0), "y2": fnum(a.get("y2"), 0.0),
                "stroke": a.get("stroke", "none"),
                "stroke_width": fnum(a.get("stroke-width"), 1.0),
                "attrs": a,
            })
        for m in RECT_RE.finditer(self.text):
            a = attrs(m.group(0))
            self.rects.append({
                "id": a.get("id"), "span": (m.start(), m.end()), "raw": m.group(0),
                "x": fnum(a.get("x"), 0.0), "y": fnum(a.get("y"), 0.0),
                "w": fnum(a.get("width"), 0.0), "h": fnum(a.get("height"), 0.0),
                "fill": a.get("fill", "none"), "stroke": a.get("stroke", "none"),
                "attrs": a,
            })

    # ---------- geometry helpers ----------
    def numeric_texts(self):
        out = []
        for t in self.texts:
            v = fnum(t["content"].strip().rstrip("°"))
            if v is not None and not t["transform"]:
                out.append((v, t))
        return out

    def calibrate_panels(self):
        """Infer 2theta->x_px maps from numeric tick labels under each axis.

        Primary grouping: long horizontal axis lines in the lower half of
        the canvas; tick labels are the numeric texts sitting just below an
        axis line and within its x span. Fallback when no axis line is
        found: cluster the bottom numeric-text row by x gaps. Least-squares
        fit per panel; returns [{slope, intercept, residual, texts, ...}].
        """
        axis_lines = [ln for ln in self.lines
                      if abs(ln["y1"] - ln["y2"]) <= 0.6
                      and abs(ln["x2"] - ln["x1"]) >= 80
                      and ln["y1"] > self.height * 0.4]
        panels = []
        if axis_lines:
            axis_lines.sort(key=lambda ln: ln["x1"])
            for ln in axis_lines:
                ay = ln["y1"]
                ticks = [(v, t) for v, t in self.numeric_texts()
                         if ay < t["y"] <= ay + 35
                         and ln["x1"] - 15 <= t["x"] <= ln["x2"] + 15]
                if len(ticks) < 2:
                    continue
                fit = self._fit_ticks(ticks)
                if fit:
                    panels.append(fit)
        if not panels:
            cands = self.numeric_texts()
            if len(cands) < 3:
                return []
            ymax = max(t["y"] for _, t in cands)
            row = sorted([(v, t) for v, t in cands if abs(t["y"] - ymax) <= 12],
                         key=lambda vt: vt[1]["x"])
            if len(row) < 3:
                return []
            gaps = [b[1]["x"] - a[1]["x"] for a, b in zip(row, row[1:])]
            med = sorted(gaps)[len(gaps) // 2]
            clusters, cur = [], [row[0]]
            for gap, vt in zip(gaps, row[1:]):
                if gap > max(40.0, med * 2.2):
                    clusters.append(cur)
                    cur = [vt]
                else:
                    cur.append(vt)
            clusters.append(cur)
            for cl in clusters:
                fit = self._fit_ticks(cl)
                if fit:
                    panels.append(fit)
        panels.sort(key=lambda p: p["x_min"])
        return panels

    def _fit_ticks(self, ticks):
        """Robust fit: iteratively drop the worst-residual tick (a wrong
        tick label is an outlier, not noise); dropped ticks are returned
        as 'outliers' for adjudication."""
        kept = list(ticks)
        outliers = []
        fit = self._fit_once(kept)
        while fit and fit["residual"] > 1.0 and len(kept) >= 4:
            worst = max(kept, key=lambda vt: abs(vt[1]["x"] - (fit["slope"] * vt[0] + fit["intercept"])))
            kept.remove(worst)
            outliers.append(worst[1])
            fit = self._fit_once(kept)
        if not fit:
            return None
        fit["outliers"] = outliers
        fit["texts"] = [t for _, t in kept]
        fit["values"] = [v for v, _ in kept]
        return fit

    def _fit_once(self, ticks):
        if len(ticks) < 2:
            return None
        xs = [t["x"] for _, t in ticks]
        vs = [v for v, _ in ticks]
        n = len(ticks)
        mx, mv = sum(xs) / n, sum(vs) / n
        den = sum((v - mv) ** 2 for v in vs)
        if den == 0:
            return None
        slope = sum((v - mv) * (x - mx) for v, x in zip(vs, xs)) / den
        intercept = mx - slope * mv
        resid = max(abs(x - (slope * v + intercept)) for v, x in zip(vs, xs))
        return {"slope": slope, "intercept": intercept, "residual": resid,
                "x_min": min(xs), "x_max": max(xs), "y": ticks[0][1]["y"]}

    def to_px(self, panel, two_theta):
        return panel["slope"] * two_theta + panel["intercept"]

    def to_theta(self, panel, x_px):
        if panel["slope"] == 0:
            return None
        return (x_px - panel["intercept"]) / panel["slope"]

    def curve_end(self, c):
        return max(c["points"], key=lambda p: p[0])

    def curve_apex_near(self, c, x_px, tol=10.0):
        """Highest curve point (min y) within tol of x_px."""
        near = [p for p in c["points"] if abs(p[0] - x_px) <= tol]
        return min(near, key=lambda p: p[1]) if near else None


def load(svg_path):
    return SvgDoc(Path(svg_path).read_text(encoding="utf-8"))
