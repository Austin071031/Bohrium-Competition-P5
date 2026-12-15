"""Minimal meta-driven editable SVG writer (direction A).

Direction A's rendering is deliberately straightforward: its engineering
budget goes to measurement truth. It still emits real <text> and real vector
primitives (polyline/rect), never an embedded raster. Direction B owns the
deep render-contract/editability audit.
"""
from __future__ import annotations

import math
from xml.sax.saxutils import escape

from meta import LOG, FRACTION


def nice_ticks(lo, hi, n=6):
    if hi <= lo:
        hi = lo + 1
    span = hi - lo
    step = 10 ** math.floor(math.log10(span / n))
    for m in (1, 2, 2.5, 5, 10):
        if span / (step * m) <= n:
            step *= m
            break
    start = math.ceil(lo / step) * step
    out = []
    v = start
    while v <= hi + 1e-9:
        out.append(round(v, 10))
        v += step
    return out


def _fmt(v):
    if v == 0:
        return "0"
    a = abs(v)
    if a >= 10000 or a < 0.001:
        return f"{v:.2e}"
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return s


class Svg:
    def __init__(self, meta, data, width=960, height=640):
        self.meta = meta
        self.data = data
        self.W, self.H = width, height
        self.L, self.R, self.T, self.B = 92, 28, 54, 74
        self.pw = width - self.L - self.R
        self.ph = height - self.T - self.B
        self.xtype = meta["x"]["type"]
        self.ytype = meta["y"]["type"]
        self.xlim = self._lim("x")
        self.ylim = self._lim("y")
        self.xtick = meta["x"]["ticks"] or nice_ticks(*self.xlim)
        self.ytick = meta["y"]["ticks"] or (
            self._logticks() if self.ytype == LOG else nice_ticks(*self.ylim))

    def _lim(self, ax):
        m = self.meta[ax]
        if m["range"]:
            return tuple(m["range"])
        vals = []
        for s in self.data.values():
            for p in s["points"] + s["bars"]:
                vals.append(p["x"] if ax == "x" else p["y"])
        if m["ticks"]:
            vals += m["ticks"]
        if not vals:
            return (0.0, 1.0)
        lo, hi = min(vals), max(vals)
        if hi <= lo:
            hi = lo + 1
        pad = 0.04 * (hi - lo)
        return (lo - pad, hi + pad)

    def _logticks(self):
        lo, hi = self.ylim
        lo = max(lo, 1e-12)
        a, b = math.floor(math.log10(lo)), math.ceil(math.log10(hi))
        return [10 ** k for k in range(a, b + 1) if lo <= 10 ** k <= hi] or [lo, hi]

    def sx(self, v):
        lo, hi = self.xlim
        if self.xtype == LOG:
            v, lo, hi = math.log10(max(v, 1e-12)), math.log10(max(lo, 1e-12)), math.log10(max(hi, 1e-12))
        return self.L + (v - lo) / (hi - lo) * self.pw

    def sy(self, v):
        lo, hi = self.ylim
        if self.ytype == LOG:
            v, lo, hi = math.log10(max(v, 1e-12)), math.log10(max(lo, 1e-12)), math.log10(max(hi, 1e-12))
        return self.T + (hi - v) / (hi - lo) * self.ph

    def render(self):
        m = self.meta
        p = []
        p.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.W}" height="{self.H}" '
                 f'viewBox="0 0 {self.W} {self.H}" font-family="DejaVu Sans, Arial, sans-serif">')
        p.append(f'<rect x="0" y="0" width="{self.W}" height="{self.H}" fill="white"/>')
        if m.get("title"):
            p.append(f'<text x="{self.W/2}" y="26" text-anchor="middle" font-size="18" '
                     f'fill="#111">{escape(str(m["title"]))}</text>')
        p.append(f'<g id="plot-frame"><rect x="{self.L}" y="{self.T}" width="{self.pw}" '
                 f'height="{self.ph}" fill="none" stroke="#333" stroke-width="1.2"/></g>')
        # grid + ticks + labels
        p.append('<g id="grid" stroke="#e6e6e6" stroke-width="0.8">')
        for v in self.xtick:
            x = self.sx(v)
            p.append(f'<line x1="{x:.2f}" y1="{self.T}" x2="{x:.2f}" y2="{self.T+self.ph}"/>')
        for v in self.ytick:
            y = self.sy(v)
            p.append(f'<line x1="{self.L}" y1="{y:.2f}" x2="{self.L+self.pw}" y2="{y:.2f}"/>')
        p.append('</g>')
        p.append('<g id="x-ticks" font-size="13" fill="#222" text-anchor="middle">')
        for v in self.xtick:
            x = self.sx(v)
            p.append(f'<line x1="{x:.2f}" y1="{self.T+self.ph}" x2="{x:.2f}" y2="{self.T+self.ph+6}" stroke="#333"/>')
            p.append(f'<text x="{x:.2f}" y="{self.T+self.ph+22}">{escape(_fmt(v))}</text>')
        p.append('</g>')
        p.append('<g id="y-ticks" font-size="13" fill="#222" text-anchor="end">')
        for v in self.ytick:
            y = self.sy(v)
            p.append(f'<line x1="{self.L-6}" y1="{y:.2f}" x2="{self.L}" y2="{y:.2f}" stroke="#333"/>')
            p.append(f'<text x="{self.L-10}" y="{y+4:.2f}">{escape(_fmt(v))}</text>')
        p.append('</g>')
        p.append(f'<text id="x-label" x="{self.L+self.pw/2}" y="{self.H-16}" text-anchor="middle" '
                 f'font-size="15" fill="#111">{escape(str(m["x"]["label"] or "x"))}</text>')
        p.append(f'<text id="y-label" x="20" y="{self.T+self.ph/2}" text-anchor="middle" font-size="15" '
                 f'fill="#111" transform="rotate(-90 20 {self.T+self.ph/2})">{escape(str(m["y"]["label"] or "y"))}</text>')
        # series
        for s in m["series"]:
            nm = s["name"]
            col = s["color"] or (31, 119, 180)
            hexc = "#%02x%02x%02x" % tuple(col)
            d = self.data.get(nm, {"points": [], "bars": []})
            p.append(f'<g id="series-{escape(nm)}" data-series="{escape(nm)}">')
            if d["bars"]:
                for i, b in enumerate(d["bars"]):
                    x = self.sx(b["x"])
                    y = self.sy(b["y"])
                    bw = max(3.0, b.get("width_px", 12) * self.pw / max(1, (self.meta["x"]["ticks"] and 1 or 1)))
                    bw = min(bw, self.pw / max(1, len(d["bars"])) * 0.7)
                    y0 = self.sy(self.ylim[0])
                    p.append(f'<rect class="bar" x="{x-bw/2:.2f}" y="{y:.2f}" width="{bw:.2f}" '
                             f'height="{max(0,y0-y):.2f}" fill="{hexc}" data-x="{b["x"]:.6g}" data-y="{b["y"]:.6g}"/>')
            elif d["points"]:
                pts = " ".join(f"{self.sx(q['x']):.2f},{self.sy(q['y']):.2f}" for q in d["points"])
                p.append(f'<polyline class="curve" points="{pts}" fill="none" stroke="{hexc}" '
                         f'stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>')
            p.append('</g>')
        # legend
        lx, ly = self.L + self.pw - 150, self.T + 12
        p.append(f'<g id="legend" font-size="13" fill="#111">')
        for i, s in enumerate(m["series"]):
            col = s["color"] or (31, 119, 180)
            hexc = "#%02x%02x%02x" % tuple(col)
            yy = ly + i * 20
            if s["kind"] == "bar":
                p.append(f'<rect x="{lx}" y="{yy-9}" width="16" height="10" fill="{hexc}"/>')
            else:
                p.append(f'<line x1="{lx}" y1="{yy-4}" x2="{lx+16}" y2="{yy-4}" stroke="{hexc}" stroke-width="2.5"/>')
            p.append(f'<text x="{lx+22}" y="{yy}">{escape(s["name"])}</text>')
        p.append('</g>')
        p.append('</svg>')
        return "\n".join(p) + "\n"