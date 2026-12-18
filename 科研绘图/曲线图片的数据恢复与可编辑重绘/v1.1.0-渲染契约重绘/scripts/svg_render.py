# B direction (render-contract): independent implementation module.
# This file is part of the curve-svg-render-contract skill.
"""Editable SVG rendering for the render-contract direction (B)."""
from __future__ import annotations

import math
from xml.sax.saxutils import escape

import numpy as np


def _fmt(v):
    if v is None:
        return ""
    if v == 0:
        return "0"
    a = abs(v)
    if a >= 1e4 or a < 1e-3:
        return f"{v:.3e}"
    return f"{v:.4f}".rstrip("0").rstrip(".")


def _fmt_tick(v, log=False):
    if log and v > 0:
        z = math.log10(v)
        if abs(z - round(z)) < 1e-9:
            return f"10^{int(round(z))}"
    return _fmt(v)


def suggest_ticks(lo, hi, n=6, log=False):
    if lo is None or hi is None or hi <= lo:
        return []
    if log:
        if lo <= 0:
            return []
        a, b = math.floor(math.log10(lo)), math.ceil(math.log10(hi))
        ticks = [10.0 ** k for k in range(a, b + 1)]
        return [t for t in ticks if lo * 0.999 <= t <= hi * 1.001]
    span = hi - lo
    step = 10 ** math.floor(math.log10(span / max(1, n)))
    for m in (1, 2, 2.5, 5, 10):
        if span / (step * m) <= n:
            step *= m
            break
    start = math.ceil(lo / step) * step
    out = []
    v = start
    while v <= hi + 1e-9 and len(out) < 50:
        out.append(round(v, 12))
        v += step
    return out


class SvgRenderer:
    def __init__(self, spec, xcal, ycal, extracted, box, gridlines=None, legend_region=None,
                 title="", width=1000, height=680):
        self.spec = spec
        self.xcal = xcal
        self.ycal = ycal
        self.extracted = extracted
        self.box = box
        self.gridlines = gridlines or {"x": [], "y": []}
        self.legend_region = legend_region
        self.title = title or spec.get("title", "")
        self.W, self.H = width, height
        self.L, self.R, self.T, self.B = 110, 45, 80 if self.title else 58, 90
        self.pw = width - self.L - self.R
        self.ph = height - self.T - self.B
        self.xr = xcal.range if xcal else (0.0, 1.0)
        self.yr = ycal.range if ycal else (0.0, 1.0)
        self.xtype = (xcal.type if xcal else spec["x"].get("type", "linear"))
        self.ytype = (ycal.type if ycal else spec["y"].get("type", "linear"))
        self.xticks = self._ticks("x", spec["x"], xcal, self.xr)
        self.yticks = self._ticks("y", spec["y"], ycal, self.yr)

    def _ticks(self, which, axis_spec, cal, rng):
        ticks = cal.render_ticks if cal else []
        if not ticks:
            ticks = axis_spec.get("ticks") or []
        if ticks:
            out = []
            lo, hi = rng
            for t in ticks:
                v = t.get("value")
                if v is None:
                    continue
                if lo is not None and hi is not None:
                    if v < min(lo, hi) - 1e-9 or v > max(lo, hi) + 1e-9:
                        continue
                out.append({"value": v, "label": t.get("label")})
            if out:
                return out
        return [{"value": v, "label": None} for v in suggest_ticks(rng[0], rng[1], log=(cal.type == "log" if cal else False))]

    def sx(self, v):
        lo, hi = self.xr
        if self.xtype == "log":
            if v is None or v <= 0 or lo <= 0:
                return self.L
            z, zl, zh = math.log10(v), math.log10(lo), math.log10(hi)
        else:
            z, zl, zh = v, lo, hi
        if zh == zl:
            return self.L
        return self.L + (z - zl) / (zh - zl) * self.pw

    def sy(self, v):
        lo, hi = self.yr
        if self.ytype == "log":
            if v is None or v <= 0 or lo <= 0:
                return self.T + self.ph
            z, zl, zh = math.log10(v), math.log10(lo), math.log10(hi)
        else:
            z, zl, zh = v, lo, hi
        if zh == zl:
            return self.T + self.ph
        return self.T + self.ph - (z - zl) / (zh - zl) * self.ph

    def _grid_vals(self, ticks):
        return [t["value"] for t in ticks]

    def render(self):
        p = []
        p.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.W}" height="{self.H}" '
                 f'viewBox="0 0 {self.W} {self.H}" font-family="DejaVu Sans, Arial, sans-serif">')
        p.append(f'<rect x="0" y="0" width="{self.W}" height="{self.H}" fill="white"/>')
        if self.title:
            p.append(f'<text id="title" x="{self.W/2:.2f}" y="30" text-anchor="middle" '
                     f'font-size="18" fill="#111111">{escape(str(self.title))}</text>')
        # grid
        if self.gridlines.get("x") or self.gridlines.get("y"):
            p.append('<g id="grid" stroke="#e6e6e6" stroke-width="0.8">')
            for t in self.xticks:
                x = self.sx(t["value"])
                p.append(f'<line x1="{x:.2f}" y1="{self.T}" x2="{x:.2f}" y2="{self.T+self.ph}"/>')
            for t in self.yticks:
                y = self.sy(t["value"])
                p.append(f'<line x1="{self.L}" y1="{y:.2f}" x2="{self.L+self.pw}" y2="{y:.2f}"/>')
            p.append('</g>')
        # frame: match detected spines
        frame_lines = []
        frame_lines.append(f'<line x1="{self.L}" y1="{self.T}" x2="{self.L}" y2="{self.T+self.ph}"/>')
        frame_lines.append(f'<line x1="{self.L}" y1="{self.T+self.ph}" x2="{self.L+self.pw}" y2="{self.T+self.ph}"/>')
        if self.box.get("has_top", True):
            frame_lines.append(f'<line x1="{self.L}" y1="{self.T}" x2="{self.L+self.pw}" y2="{self.T}"/>')
        if self.box.get("has_right", True):
            frame_lines.append(f'<line x1="{self.L+self.pw}" y1="{self.T}" x2="{self.L+self.pw}" y2="{self.T+self.ph}"/>')
        p.append('<g id="plot-frame" stroke="#222222" stroke-width="1.3" fill="none">')
        p.extend(frame_lines)
        p.append('</g>')
        # ticks and labels
        p.append('<g id="x-ticks" font-size="13" fill="#222222" text-anchor="middle">')
        for t in self.xticks:
            x = self.sx(t["value"])
            p.append(f'<line x1="{x:.2f}" y1="{self.T+self.ph}" x2="{x:.2f}" y2="{self.T+self.ph+6}" stroke="#222222"/>')
            label = t.get("label")
            if label is None:
                label = _fmt_tick(t["value"], self.xtype == "log")
            p.append(f'<text class="tick-label" data-value="{t["value"]:.6g}" x="{x:.2f}" '
                     f'y="{self.T+self.ph+22}">{escape(str(label))}</text>')
        p.append('</g>')
        p.append('<g id="y-ticks" font-size="13" fill="#222222" text-anchor="end">')
        for t in self.yticks:
            y = self.sy(t["value"])
            p.append(f'<line x1="{self.L-6}" y1="{y:.2f}" x2="{self.L}" y2="{y:.2f}" stroke="#222222"/>')
            label = t.get("label")
            if label is None:
                label = _fmt_tick(t["value"], self.ytype == "log")
            p.append(f'<text class="tick-label" data-value="{t["value"]:.6g}" x="{self.L-10}" '
                     f'y="{y+4:.2f}">{escape(str(label))}</text>')
        p.append('</g>')
        p.append(f'<text id="x-label" x="{self.L+self.pw/2:.2f}" y="{self.H-18}" text-anchor="middle" '
                 f'font-size="16" fill="#111111">{escape(str(self.spec["x"].get("label") or "x"))}</text>')
        p.append(f'<text id="y-label" x="24" y="{self.T+self.ph/2:.2f}" text-anchor="middle" '
                 f'font-size="16" fill="#111111" transform="rotate(-90 24 {self.T+self.ph/2:.2f})">'
                 f'{escape(str(self.spec["y"].get("label") or "y"))}</text>')
        # series
        for s in self.spec["series"]:
            nm = s["name"]
            col = s.get("color") or (31, 119, 180)
            hexc = "#%02x%02x%02x" % tuple(col)
            d = self.extracted.get(nm, {"points": [], "bars": []})
            p.append(f'<g id="series-{escape(nm)}" data-series="{escape(nm)}">')
            if s.get("kind") == "bar" and d.get("bars"):
                for b in d["bars"]:
                    x = self.sx(b["x"])
                    y = self.sy(b["y"])
                    base = b.get("base_value")
                    if base is None:
                        base = self.yr[0]
                    y0 = self.sy(base)
                    bw = max(2.0, b.get("width_px", 12) * self.pw / max(1, self.box["x1"] - self.box["x0"]))
                    p.append(f'<rect class="bar" x="{x-bw/2:.2f}" y="{min(y, y0):.2f}" width="{bw:.2f}" '
                             f'height="{abs(y0-y):.2f}" fill="{hexc}"/>')
            elif d.get("points"):
                pts = " ".join(f"{self.sx(q['x']):.2f},{self.sy(q['y']):.2f}" for q in d["points"])
                dash = ""
                ls = s.get("linestyle")
                if isinstance(ls, str) and any(w in ls.lower() for w in ("dash", "--", "dot", ":")):
                    dash = ' stroke-dasharray="6 4"'
                p.append(f'<polyline class="curve" points="{pts}" fill="none" stroke="{hexc}" '
                         f'stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"{dash}/>')
            p.append('</g>')
        # legend
        p.append(self._legend())
        p.append('</svg>')
        return "\n".join(p) + "\n"

    def _final_label(self, tick, log):
        label = tick.get("label")
        if label is None:
            label = _fmt_tick(tick["value"], log)
        return str(label)

    def contract(self, case_id, contract_values=None):
        """Describe exactly what the SVG is expected to contain.

        The audit later reads this contract and verifies the rendered SVG
        against it; the renderer and the auditor do not share a mask.
        """
        def axis(tick_list, axis_spec, cal, is_log, fallback):
            return {
                "label": axis_spec.get("label") or fallback,
                "type": cal.type if cal else axis_spec.get("type", "linear"),
                "range": [float(v) for v in (cal.range if cal else (0.0, 1.0))],
                "ticks": [{"value": float(t["value"]),
                           "label": self._final_label(t, is_log == "log")}
                          for t in tick_list],
            }
        return {
            "schema": "curve-svg-render-contract/v1",
            "case_id": case_id,
            "canvas": {"width": self.W, "height": self.H},
            "plot_area": {"x0": self.L, "y0": self.T,
                          "x1": self.L + self.pw, "y1": self.T + self.ph},
            "x_axis": axis(self.xticks, self.spec["x"], self.xcal, self.xtype == "log", "x"),
            "y_axis": axis(self.yticks, self.spec["y"], self.ycal, self.ytype == "log", "y"),
            "series": [{
                "name": s["name"],
                "color": "#%02x%02x%02x" % tuple(s.get("color") or (31, 119, 180)),
                "kind": s.get("kind", "line"),
                "points": len(self.extracted.get(s["name"], {}).get("points") or []),
                "bars": len(self.extracted.get(s["name"], {}).get("bars") or []),
            } for s in self.spec["series"]],
            "legend": {"entries": [s["name"] for s in self.spec["series"]],
                       "corner": self._legend_corner(),
                       "rendered": bool(self.spec["series"])},
            "spines": {"left": True, "bottom": True,
                       "top": bool(self.box.get("has_top", True)),
                       "right": bool(self.box.get("has_right", True))},
            "grid": {"x": bool(self.gridlines.get("x")),
                     "y": bool(self.gridlines.get("y"))},
            "title": self.title,
            "editability": {"raster_free": True, "editable_text": True,
                            "vector_series": True},
            "output_contract": contract_values or {},
        }

    def _legend_corner(self):
        if self.legend_region:
            try:
                cx = (self.legend_region["x0"] + self.legend_region["x1"]) / 2
                cy = (self.legend_region["y0"] + self.legend_region["y1"]) / 2
                bx0, bx1 = self.box["x0"], self.box["x1"]
                by0, by1 = self.box["y0"], self.box["y1"]
                if cx > (bx0 + bx1) / 2 and cy < (by0 + by1) / 2:
                    return "upper right"
                if cx < (bx0 + bx1) / 2 and cy < (by0 + by1) / 2:
                    return "upper left"
                if cx > (bx0 + bx1) / 2:
                    return "lower right"
                return "lower left"
            except Exception:
                pass
        return "upper right"

    def _legend(self):
        series = self.spec["series"]
        if not series:
            return ""
        corner = self._legend_corner()
        lw, lh = 150, 20 * len(series) + 16
        pad = 10
        if corner == "upper right":
            x0, y0 = self.L + self.pw - lw - pad, self.T + pad
        elif corner == "upper left":
            x0, y0 = self.L + pad, self.T + pad
        elif corner == "lower right":
            x0, y0 = self.L + self.pw - lw - pad, self.T + self.ph - lh - pad
        else:
            x0, y0 = self.L + pad, self.T + self.ph - lh - pad
        p = [f'<g id="legend" font-size="13" fill="#111111">',
             f'<rect x="{x0}" y="{y0}" width="{lw}" height="{lh}" fill="white" fill-opacity="0.88" '
             f'stroke="#cccccc" stroke-width="1"/>']
        for i, s in enumerate(series):
            col = s.get("color") or (31, 119, 180)
            hexc = "#%02x%02x%02x" % tuple(col)
            yy = y0 + 18 + i * 20
            if s.get("kind") == "bar":
                p.append(f'<rect x="{x0+8}" y="{yy-9}" width="16" height="10" fill="{hexc}"/>')
            else:
                p.append(f'<line x1="{x0+8}" y1="{yy-4}" x2="{x0+24}" y2="{yy-4}" stroke="{hexc}" stroke-width="2.4"/>')
            p.append(f'<text class="legend-label" x="{x0+30}" y="{yy}">{escape(str(s["name"]))}</text>')
        p.append('</g>')
        return "\n".join(p)
