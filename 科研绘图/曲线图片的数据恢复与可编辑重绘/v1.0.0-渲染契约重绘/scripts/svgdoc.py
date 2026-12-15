"""Structured, editable SVG document model (direction B's centre of gravity).

Builds figure.svg as an explicit document: named groups (title, frame, grid,
x-ticks, y-ticks, x-label, y-label, series-<name>, legend), every label a real
<text> node, every datum a real vector primitive (<polyline> for lines,
<rect> for bars). No <image>, no base64, no text-as-path. The plot-frame rect
and contract limits define the mapping that the audit gate later inverts for
the data<->vector round-trip check.
"""
from __future__ import annotations

import math
from xml.sax.saxutils import escape

W, H = 960, 640
L, R, T, B = 92, 28, 54, 74
PW, PH = W - L - R, H - T - B


def fmt(v):
    if v == 0:
        return "0"
    a = abs(v)
    if a >= 10000 or a < 0.001:
        return f"{v:.2e}"
    return f"{v:.4f}".rstrip("0").rstrip(".")


class Layout:
    def __init__(self, contract):
        self.c = contract
        self.xt, self.yt = contract["x"]["type"], contract["y"]["type"]
        self.xlo, self.xhi = contract["x"]["lo"], contract["x"]["hi"]
        self.ylo, self.yhi = contract["y"]["lo"], contract["y"]["hi"]

    def _z(self, v, typ, lo, hi):
        if typ == "log":
            return math.log10(max(v, 1e-12)), math.log10(max(lo, 1e-12)), math.log10(max(hi, 1e-12))
        return v, lo, hi

    def sx(self, v):
        z, lo, hi = self._z(v, self.xt, self.xlo, self.xhi)
        return L + (z - lo) / (hi - lo) * PW

    def sy(self, v):
        z, lo, hi = self._z(v, self.yt, self.ylo, self.yhi)
        return T + (hi - z) / (hi - lo) * PH

    def inv_x(self, px):
        z = self.xlo + (px - L) / PW * (self.xhi - self.xlo)
        if self.xt == "log":
            zl, zh = math.log10(max(self.xlo, 1e-12)), math.log10(max(self.xhi, 1e-12))
            z = zl + (px - L) / PW * (zh - zl)
            return 10 ** z
        return z

    def inv_y(self, py):
        if self.yt == "log":
            zl, zh = math.log10(max(self.ylo, 1e-12)), math.log10(max(self.yhi, 1e-12))
            return 10 ** (zh - (py - T) / PH * (zh - zl))
        return self.yhi - (py - T) / PH * (self.yhi - self.ylo)


def render(contract, rows):
    ly = Layout(contract)
    c = contract
    by = {}
    for nm, x, y in rows:
        by.setdefault(nm, []).append((x, y))
    p = []
    p.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
             f'viewBox="0 0 {W} {H}" font-family="DejaVu Sans, Arial, sans-serif">')
    p.append(f'<rect x="0" y="0" width="{W}" height="{H}" fill="white"/>')
    if c["title"]:
        p.append(f'<text id="title" x="{W/2}" y="28" text-anchor="middle" font-size="18" '
                 f'fill="#111">{escape(c["title"])}</text>')
    p.append(f'<g id="plot-frame"><rect x="{L}" y="{T}" width="{PW}" height="{PH}" '
             f'fill="none" stroke="#333333" stroke-width="1.2"/></g>')
    xt = c["x"]["ticks"]
    yt = c["y"]["ticks"]
    p.append('<g id="grid" stroke="#e8e8e8" stroke-width="0.8">')
    for t in xt:
        x = ly.sx(t["value"])
        p.append(f'<line x1="{x:.2f}" y1="{T}" x2="{x:.2f}" y2="{T+PH}"/>')
    for t in yt:
        y = ly.sy(t["value"])
        p.append(f'<line x1="{L}" y1="{y:.2f}" x2="{L+PW}" y2="{y:.2f}"/>')
    p.append('</g>')
    p.append('<g id="x-ticks" font-size="13" fill="#222222" text-anchor="middle">')
    for t in xt:
        x = ly.sx(t["value"])
        p.append(f'<line x1="{x:.2f}" y1="{T+PH}" x2="{x:.2f}" y2="{T+PH+6}" stroke="#333333"/>')
        p.append(f'<text class="tick-label" data-value="{t["value"]:.6g}" x="{x:.2f}" '
                 f'y="{T+PH+22}">{escape(t["label"] or fmt(t["value"]))}</text>')
    p.append('</g>')
    p.append('<g id="y-ticks" font-size="13" fill="#222222" text-anchor="end">')
    for t in yt:
        y = ly.sy(t["value"])
        p.append(f'<line x1="{L-6}" y1="{y:.2f}" x2="{L}" y2="{y:.2f}" stroke="#333333"/>')
        p.append(f'<text class="tick-label" data-value="{t["value"]:.6g}" x="{L-10}" '
                 f'y="{y+4:.2f}">{escape(t["label"] or fmt(t["value"]))}</text>')
    p.append('</g>')
    p.append(f'<text id="x-label" x="{L+PW/2}" y="{H-16}" text-anchor="middle" font-size="15" '
             f'fill="#111111">{escape(c["x"]["label"] or "x")}</text>')
    p.append(f'<text id="y-label" x="22" y="{T+PH/2}" text-anchor="middle" font-size="15" '
             f'fill="#111111" transform="rotate(-90 22 {T+PH/2})">{escape(c["y"]["label"] or "y")}</text>')
    for s in c["series"]:
        nm = s["name"]
        hexc = s["hex"] or "#1f77b4"
        pts = by.get(nm, [])
        p.append(f'<g id="series-{escape(nm)}" data-series="{escape(nm)}">')
        if s["kind"] == "bar":
            n = max(1, len(pts))
            bw = min(40.0, PW / n * 0.6)
            y0 = ly.sy(c["y"]["lo"])
            for (x, y) in pts:
                cx, cy = ly.sx(x), ly.sy(y)
                p.append(f'<rect class="bar" x="{cx-bw/2:.2f}" y="{cy:.2f}" width="{bw:.2f}" '
                         f'height="{max(0.0, y0-cy):.2f}" fill="{hexc}"/>')
        elif pts:
            ptstr = " ".join(f"{ly.sx(x):.2f},{ly.sy(y):.2f}" for x, y in pts)
            p.append(f'<polyline class="curve" points="{ptstr}" fill="none" stroke="{hexc}" '
                     f'stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>')
        p.append('</g>')
    lx, ly0 = L + PW - 160, T + 14
    p.append('<g id="legend" font-size="13" fill="#111111">')
    for i, s in enumerate(c["series"]):
        hexc = s["hex"] or "#1f77b4"
        yy = ly0 + i * 20
        if s["kind"] == "bar":
            p.append(f'<rect x="{lx}" y="{yy-9}" width="16" height="10" fill="{hexc}"/>')
        else:
            p.append(f'<line x1="{lx}" y1="{yy-4}" x2="{lx+16}" y2="{yy-4}" stroke="{hexc}" stroke-width="2.5"/>')
        p.append(f'<text class="legend-label" x="{lx+22}" y="{yy}">{escape(s["name"])}</text>')
    p.append('</g>')
    p.append('</svg>')
    return "\n".join(p) + "\n"