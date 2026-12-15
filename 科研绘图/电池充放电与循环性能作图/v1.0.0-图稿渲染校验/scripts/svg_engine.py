#!/usr/bin/env python3
"""Render the battery figure as editable SVG and return a machine-readable manifest.

This module is the downstream half of battery-figure-forge.  It receives only a
render model (already-computed cycles, profiles and labels) and never reads the
CSV; that keeps the figure layer independent from measurement reconstruction.
The manifest records what was actually drawn so verify_figure.py can check the
file by reading it back.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple
from xml.sax.saxutils import escape as _escape

CHARGE = "#0072B2"
DISCHARGE = "#D55E00"
CAPACITY = "#0072B2"
CE = "#D55E00"
RETENTION = "#009E73"
INK = "#1f2328"
MUTED = "#5b6570"
GRID = "#e6e8eb"
FRAME = "#20252b"
DASHES = ["", "7 3", "1.6 2.8", "9 2 2 2", "3 2 1 2", "6 2 1 2", "2 2"]


def esc(value: Any) -> str:
    return _escape(str(value), {'"': "&quot;"})


def fnum(value: Any, nd: int = 2) -> str:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return ""
    if not math.isfinite(v):
        return ""
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:.{nd}f}".rstrip("0").rstrip(".")


def tick_label(v: float) -> str:
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    if abs(v) >= 100:
        return f"{v:.0f}"
    if abs(v) >= 10:
        return f"{v:.1f}".rstrip("0").rstrip(".")
    return f"{v:.2f}".rstrip("0").rstrip(".")


def nice_step(span: float, target: int = 5) -> float:
    if not math.isfinite(span) or span <= 0:
        return 1.0
    raw = span / max(1, target)
    exp = math.floor(math.log10(raw))
    frac = raw / (10 ** exp)
    if frac <= 1:
        nice = 1.0
    elif frac <= 2:
        nice = 2.0
    elif frac <= 2.5:
        nice = 2.5
    elif frac <= 5:
        nice = 5.0
    else:
        nice = 10.0
    return nice * (10 ** exp)


def ticks(lo: float, hi: float, target: int = 5) -> List[float]:
    if not math.isfinite(lo) or not math.isfinite(hi):
        return []
    if hi <= lo:
        hi = lo + 1.0
    step = nice_step(hi - lo, target)
    start = math.ceil((lo - 1e-12) / step) * step
    out: List[float] = []
    v = start
    while v <= hi + step * 1e-6 and len(out) < 40:
        out.append(round(v, 10))
        v += step
    return out or [lo, hi]


def warm(lo: float, hi: float, zero: bool = False) -> Tuple[float, float]:
    if not math.isfinite(lo) or not math.isfinite(hi):
        lo, hi = 0.0, 1.0
    if zero:
        lo = min(0.0, lo)
    if hi <= lo:
        hi = lo + 1.0 if lo == 0 else lo * 1.1 if lo > 0 else 1.0
    span = hi - lo
    pad = span * 0.06 if span > 0 else 1.0
    lo2, hi2 = lo - pad, hi + pad
    if zero:
        lo2 = min(0.0, lo2)
        hi2 = max(hi2, 0.0)
    return lo2, hi2


def wrap(text: str, max_chars: int) -> List[str]:
    if max_chars <= 0:
        return [text]
    words = str(text).split()
    if not words:
        return [""]
    lines: List[str] = []
    cur = ""
    for word in words:
        candidate = word if not cur else cur + " " + word
        if len(candidate) <= max_chars:
            cur = candidate
        else:
            if cur:
                lines.append(cur)
            cur = word
            while len(cur) > max_chars:
                lines.append(cur[:max_chars])
                cur = cur[max_chars:]
    if cur:
        lines.append(cur)
    return lines or [""]


class Builder:
    def __init__(self, width_px: float, height_px: float, width_attr: str, title: str):
        self.w = float(width_px)
        self.h = float(height_px)
        self.width_attr = width_attr
        self.title = title
        self.parts: List[str] = []
        self.texts: List[str] = []
        self.base = max(7.3, min(14.0, self.w / 78.0))
        self.all_text = ""

    def add(self, s: str) -> None:
        self.parts.append(s)

    def _attrs(self, fill=None, stroke=None, sw=None, dash=None, opacity=None) -> str:
        a = []
        if fill is not None:
            a.append(f'fill="{fill}"')
        if stroke is not None:
            a.append(f'stroke="{stroke}"')
        if sw is not None:
            a.append(f'stroke-width="{sw}"')
        if dash is not None:
            a.append(f'stroke-dasharray="{dash}"')
        if opacity is not None:
            a.append(f'opacity="{opacity}"')
        return " ".join(a)

    def text(self, x: float, y: float, value: Any, size: Optional[float] = None,
             anchor: str = "start", fill: str = INK, weight: str = "normal",
             rotate: Optional[float] = None, style: str = "normal") -> None:
        size = size if size is not None else self.base
        transform = f' transform="rotate({rotate} {x:.2f} {y:.2f})"' if rotate is not None else ""
        self.parts.append(
            f'<text x="{x:.2f}" y="{y:.2f}" font-family="Arial, Helvetica, DejaVu Sans, sans-serif" '
            f'font-size="{size:.2f}" font-weight="{weight}" font-style="{style}" '
            f'text-anchor="{anchor}" fill="{fill}"{transform}>{esc(value)}</text>'
        )
        self.texts.append(str(value))
        self.text_count = len(self.texts)

    def line(self, x1: float, y1: float, x2: float, y2: float, stroke: str = INK,
             sw: float = 1.0, dash: Optional[str] = None, opacity: Optional[float] = None) -> None:
        self.parts.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
                          f'{self._attrs(None, stroke, sw, dash, opacity)}/>')

    def rect(self, x: float, y: float, w: float, h: float, fill: str = "none",
             stroke: Optional[str] = None, sw: Optional[float] = None, rx: float = 0.0,
             opacity: Optional[float] = None) -> None:
        self.parts.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" '
                          f'rx="{rx:.2f}" {self._attrs(fill, stroke, sw, None, opacity)}/>')

    def polyline(self, pts: Sequence[Tuple[float, float]], stroke: str, sw: float = 1.3,
                 dash: Optional[str] = None, fill: str = "none") -> None:
        if len(pts) < 2:
            return
        p = " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
        self.parts.append(f'<polyline points="{p}" {self._attrs(fill, stroke, sw, dash, None)} '
                          f'stroke-linejoin="round" stroke-linecap="round"/>')

    def circle(self, cx: float, cy: float, r: float, fill: str = "none",
               stroke: Optional[str] = None, sw: Optional[float] = None,
               shape: str = "circle") -> None:
        if shape == "square":
            self.rect(cx - r, cy - r, 2 * r, 2 * r, fill=fill, stroke=stroke, sw=sw)
        elif shape == "triangle":
            self.parts.append(f'<polygon points="{cx:.2f},{cy - r:.2f} {cx + r:.2f},{cy + r:.2f} '
                              f'{cx - r:.2f},{cy + r:.2f}" {self._attrs(fill, stroke, sw, None, None)}/>')
        else:
            self.parts.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" '
                              f'{self._attrs(fill, stroke, sw, None, None)}/>')

    def to_svg(self) -> str:
        title = esc(self.title)
        head = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width_attr}" '
            f'viewBox="0 0 {self.w:.2f} {self.h:.2f}" role="img" aria-label="{title}" '
            f'preserveAspectRatio="xMidYMid meet">',
            f"<title>{title}</title>",
            "<desc>Editable vector battery charge-discharge and cycling-performance figure. "
            "Missing measurements are not interpolated or invented.</desc>",
            f'<rect x="0" y="0" width="{self.w:.2f}" height="{self.h:.2f}" fill="#ffffff"/>',
        ]
        return "\n".join(head + self.parts + ["</svg>"]) + "\n"


class Axes:
    def __init__(self, builder: Builder, rect: Tuple[float, float, float, float],
                 xr: Tuple[float, float], yr: Tuple[float, float],
                 xlabel: str, ylabel: str, xticks: Sequence[float], yticks: Sequence[float],
                 right_range: Optional[Tuple[float, float]] = None,
                 right_ticks: Optional[Sequence[float]] = None,
                 right_label: Optional[str] = None):
        self.b = builder
        self.x0, self.y0, self.x1, self.y1 = rect
        self.xr = xr
        self.yr = yr
        self.right_range = right_range
        self.right_ticks = right_ticks
        self.right_label = right_label
        self.xticks = list(xticks)
        self.yticks = list(yticks)
        self._frame(xlabel, ylabel)

    def sx(self, v: float) -> float:
        return self.x0 + (self.x1 - self.x0) * (v - self.xr[0]) / (self.xr[1] - self.xr[0] if self.xr[1] != self.xr[0] else 1)

    def sy(self, v: float) -> float:
        return self.y0 + (self.y1 - self.y0) * (v - self.yr[0]) / (self.yr[1] - self.yr[0] if self.yr[1] != self.yr[0] else 1)

    def sry(self, v: float) -> float:
        if not self.right_range:
            return self.y0
        lo, hi = self.right_range
        return self.y0 + (self.y1 - self.y0) * (v - lo) / (hi - lo if hi != lo else 1)

    def _frame(self, xlabel: str, ylabel: str) -> None:
        b = self.b
        fs = b.base
        for tv in self.yticks:
            yy = self.sy(tv)
            if self.y0 - 0.5 <= yy <= self.y1 + 0.5:
                b.line(self.x0, yy, self.x1, yy, stroke=GRID, sw=0.65)
                b.line(self.x0 - 3.2, yy, self.x0, yy, stroke=FRAME, sw=0.9)
                b.text(self.x0 - 5.5, yy + fs * 0.31, tick_label(tv), size=fs * 0.77, anchor="end", fill=MUTED)
        for tv in self.xticks:
            xx = self.sx(tv)
            if self.x0 - 0.5 <= xx <= self.x1 + 0.5:
                b.line(xx, self.y0, xx, self.y1, stroke=GRID, sw=0.65)
                b.line(xx, self.y1, xx, self.y1 + 3.2, stroke=FRAME, sw=0.9)
                b.text(xx, self.y1 + fs * 0.95, tick_label(tv), size=fs * 0.77, anchor="middle", fill=MUTED)
        if self.right_ticks is not None and self.right_range is not None:
            for tv in self.right_ticks:
                yy = self.sry(tv)
                if self.y0 - 0.5 <= yy <= self.y1 + 0.5:
                    b.line(self.x1, yy, self.x1 + 3.2, yy, stroke=FRAME, sw=0.9)
                    b.text(self.x1 + 5.5, yy + fs * 0.31, tick_label(tv), size=fs * 0.77, anchor="start", fill=MUTED)
        b.rect(self.x0, self.y0, self.x1 - self.x0, self.y1 - self.y0, fill="none", stroke=FRAME, sw=0.9)
        b.text((self.x0 + self.x1) / 2, self.y1 + fs * 1.85, xlabel, size=fs * 0.93, anchor="middle")
        b.text(self.x0 - fs * 3.15, (self.y0 + self.y1) / 2, ylabel, size=fs * 0.93, anchor="middle", rotate=-90)
        if self.right_label:
            b.text(self.x1 + fs * 3.2, (self.y0 + self.y1) / 2, self.right_label, size=fs * 0.93,
                   anchor="middle", rotate=90)


def _panel_frame(b: Builder, rect: Tuple[float, float, float, float], title: str, accent: str) -> None:
    x0, y0, x1, y1 = rect
    b.text(x0 + 2, y0 - b.base * 0.7, title, size=b.base * 1.02, weight="bold")
    b.line(x0 + 2, y0 - b.base * 0.42, x1 - 2, y0 - b.base * 0.42, stroke=accent, sw=1.2, opacity=0.75)


def _legend_box(b: Builder, x: float, y: float, entries: Sequence[Tuple[str, str, str]],
                width_chars: int) -> float:
    """entries: (label, color, dash). Returns the height used."""
    fs = b.base
    w = max(fs * 6.5, fs * 0.52 * width_chars + fs * 4.6)
    h = len(entries) * fs * 1.10 + fs * 0.55
    b.rect(x - w, y, w, h, fill="#ffffff", stroke="#d5d9de", sw=0.55, rx=2.5, opacity=0.94)
    for i, (label, color, dash) in enumerate(entries):
        yy = y + fs * 0.82 + i * fs * 1.10
        b.line(x - w + 5, yy - fs * 0.28, x - w + 5 + fs * 2.1, yy - fs * 0.28,
               stroke=color, sw=1.2, dash=dash or None)
        b.text(x - w + 5 + fs * 2.45, yy, label, size=fs * 0.69, fill=INK)
    return h


def _message(b: Builder, rect: Tuple[float, float, float, float], message: str) -> None:
    x0, y0, x1, y1 = rect
    b.rect(x0, y0, x1 - x0, y1 - y0, fill="#fafafa", stroke="#c9ced4", sw=0.6)
    lines = wrap(message, max(18, int((x1 - x0) / (b.base * 0.55))))
    total = len(lines) * b.base * 1.15
    yy = (y0 + y1) / 2 - total / 2 + b.base * 0.85
    for line in lines:
        b.text((x0 + x1) / 2, yy, line, size=b.base * 0.8, anchor="middle", fill=MUTED)
        yy += b.base * 1.15


def _model_series(model: Dict[str, Any]) -> Dict[str, Any]:
    cycles = model.get("cycles") or []
    basis = model.get("capacity_basis", "specific")
    key = "specific_capacity_for_config_mah_g" if basis == "specific" else "capacity_for_config_mah"
    cap_pts = [(c["cycle"], c.get(key)) for c in cycles if c.get(key) is not None]
    ce_pts = [(c["cycle"], c.get("coulombic_efficiency_percent")) for c in cycles
              if c.get("coulombic_efficiency_percent") is not None]
    ref_cycle = model.get("reference_cycle")
    ret_pts = [(c["cycle"], c.get("retention_percent")) for c in cycles
               if c.get("retention_percent") is not None]
    if ref_cycle is not None:
        ret_pts = [(cy, v) for cy, v in ret_pts if cy >= ref_cycle]
    return {"cap_pts": cap_pts, "ce_pts": ce_pts, "ret_pts": ret_pts, "capacity_key": key}


def _segments(points: Sequence[Tuple[int, float]], x_map, y_map) -> List[List[Tuple[float, float]]]:
    segs: List[List[Tuple[float, float]]] = []
    cur: List[Tuple[float, float]] = []
    last = None
    for cy, v in points:
        if v is None:
            if cur:
                segs.append(cur)
            cur = []
            last = None
            continue
        if last is not None and cy != last + 1:
            if cur:
                segs.append(cur)
            cur = []
        cur.append((x_map(cy), y_map(v)))
        last = cy
    if cur:
        segs.append(cur)
    return segs


def render(model: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    W = float(model.get("width_px", 760.0))
    H = float(model.get("height_px", 560.0))
    title = str(model.get("title") or "Battery charge-discharge and cycling performance")
    b = Builder(W, H, str(model.get("width_attr") or fnum(W)), title)
    fs = b.base
    wide = W >= 560
    synthetic = bool(model.get("synthetic"))
    status = str(model.get("status") or "")
    basis = "specific" if model.get("capacity_basis") == "specific" else "absolute"
    capacity_type = str(model.get("capacity_type") or "discharge")
    profile_series = list(model.get("profile_series") or [])
    cycles = list(model.get("cycles") or [])
    missing_cycles = list(model.get("missing_cycles") or [])
    incomplete_cycles = list(model.get("incomplete_cycles") or [])
    target_cycle = model.get("target_cycle")
    reference_cycle = model.get("reference_cycle")
    reference_value = model.get("reference_value")
    reference_reason = model.get("reference_reason")
    missing_report = model.get("missing_report") or {}
    mass = model.get("active_mass") or {}
    units = model.get("units") or {}
    series = _model_series(model)
    cap_pts = series["cap_pts"]
    ce_pts = series["ce_pts"]
    ret_pts = series["ret_pts"]
    cap_label = "Specific capacity (mAh g⁻¹)" if basis == "specific" else "Capacity (mAh)"
    cap_unit_short = "mAh g⁻¹" if basis == "specific" else "mAh"
    observed = sorted({c["cycle"] for c in cycles})
    x_lo = min(1, min(observed)) if observed else 1
    x_hi = max(observed + ([int(target_cycle)] if target_cycle is not None else []) + [x_lo + 1])
    x_range_cycle = (float(x_lo), float(max(x_hi, x_lo + 1)))

    # Title band
    b.text(W / 2, fs * 1.55, title, size=fs * 1.20, weight="bold", anchor="middle")
    subtitle_bits = [f"Data: {model.get('data_filename', 'input.csv')}",
                     f"{len(cycles)} cycles analysed", f"status: {status}"]
    if synthetic:
        subtitle_bits.insert(0, "SYNTHETIC EXAMPLE - invented data")
    b.text(W / 2, fs * 2.55, "  |  ".join(subtitle_bits), size=fs * 0.70, anchor="middle", fill=MUTED)
    outer = max(8.0, W * 0.018)
    gap = max(7.0, W * 0.015)
    top = fs * 4.0
    footer_h = fs * 1.7
    if wide:
        # 2 x 2 grid: profile, cycling, retention, summary
        area_h = H - top - footer_h - gap
        ph = (area_h - gap) / 2.0
        pw = (W - 2 * outer - gap) / 2.0
        cells = [
            (outer, top, outer + pw, top + ph),
            (outer + pw + gap, top, outer + 2 * pw + gap, top + ph),
            (outer, top + ph + gap, outer + pw, top + 2 * ph + gap),
            (outer + pw + gap, top + ph + gap, outer + 2 * pw + gap, top + 2 * ph + gap),
        ]
    else:
        gap = max(6.0, W * 0.02)
        area_h = H - top - footer_h - 3 * gap
        ph = area_h / 4.0
        cells = [(outer, top + i * (ph + gap), W - outer, top + i * (ph + gap) + ph) for i in range(4)]
    inner = []
    for i, cell in enumerate(cells):
        x0, y0, x1, y1 = cell
        right_reserve = fs * 3.4 if i == 1 else fs * 1.3
        inner.append((x0 + fs * 4.5, y0 + fs * 1.9, x1 - right_reserve, y1 - fs * 3.0))

    # --- (a) profiles: colour by branch, dash by cycle
    pa = cells[0]
    _panel_frame(b, pa, "(a) Charge-discharge profiles", CHARGE)
    profiles_rect = inner[0]
    all_profile_pts = [pt for s in profile_series for pt in s.get("points", [])]
    profile_series_manifest: List[Dict[str, Any]] = []
    if all_profile_pts:
        xmax = max(pt[0] for pt in all_profile_pts)
        vmin = min(pt[1] for pt in all_profile_pts)
        vmax = max(pt[1] for pt in all_profile_pts)
        xr = warm(0.0, xmax if xmax > 0 else 1.0, zero=True)
        yr = warm(vmin, vmax)
        ax = Axes(b, profiles_rect, xr, yr, cap_label, "Voltage (V)",
                  ticks(xr[0], xr[1]), ticks(yr[0], yr[1]))
        cycle_order = list(dict.fromkeys(s["cycle"] for s in profile_series))
        style_by_cycle = {cy: DASHES[i % len(DASHES)] for i, cy in enumerate(cycle_order)}
        for s in profile_series:
            pts = [(ax.sx(x), ax.sy(v)) for x, v in s.get("points", [])]
            if len(pts) < 2:
                continue
            color = CHARGE if s.get("branch") == "charge" else DISCHARGE
            b.polyline(pts, stroke=color, sw=1.25, dash=style_by_cycle.get(s["cycle"]) or None)
            profile_series_manifest.append({"cycle": s["cycle"], "branch": s.get("branch"),
                                            "color": color, "dash": style_by_cycle.get(s["cycle"], ""),
                                            "points": len(pts)})
        entries = [(f"Cycle {cy}", MUTED, style_by_cycle.get(cy, "")) for cy in cycle_order[:6]]
        entries += [("Charge", CHARGE, ""), ("Discharge", DISCHARGE, "")]
        _legend_box(b, profiles_rect[2] + fs * 0.15, profiles_rect[1] + fs * 0.25,
                    entries, max(len(e[0]) for e in entries))
    else:
        _message(b, profiles_rect, "No voltage profiles available from the supplied rows")
        profile_series_manifest = []

    # --- (b) cycling performance
    pb = cells[1]
    _panel_frame(b, pb, "(b) Cycling performance", CAPACITY)
    cycling_rect = inner[1]
    cyc_manifest: Dict[str, Any] = {"capacity_points": 0, "ce_points": 0}
    if cap_pts:
        xr = x_range_cycle
        ymax = max(v for _, v in cap_pts)
        yr = (0.0, ymax * 1.12 if ymax > 0 else 1.0)
        ce_hi = max([v for _, v in ce_pts] + [110.0]) if ce_pts else 110.0
        rrange = (0.0, ce_hi * 1.02)
        ax = Axes(b, cycling_rect, xr, yr, "Cycle number", cap_label,
                  ticks(xr[0], xr[1]), ticks(yr[0], yr[1]),
                  right_range=rrange if ce_pts else None,
                  right_ticks=ticks(rrange[0], rrange[1]) if ce_pts else None,
                  right_label="Coulombic efficiency (%)" if ce_pts else None)
        for mc in missing_cycles:
            if xr[0] <= mc <= xr[1]:
                xx = ax.sx(mc)
                b.line(xx, cycling_rect[1], xx, cycling_rect[3], stroke="#c7ccd1", sw=0.5, dash="1 3")
        for seg in _segments(cap_pts, ax.sx, ax.sy):
            if len(seg) >= 2:
                b.polyline(seg, stroke=CAPACITY, sw=1.5)
            for xx, yy in seg:
                b.circle(xx, yy, max(1.8, fs * 0.18), fill=CAPACITY)
        if ce_pts:
            for seg in _segments(ce_pts, ax.sx, ax.sry):
                if len(seg) >= 2:
                    b.polyline(seg, stroke=CE, sw=1.0, dash="4 3")
                for xx, yy in seg:
                    b.circle(xx, yy, max(1.5, fs * 0.16), fill="#ffffff", stroke=CE, sw=1.0, shape="square")
        if target_cycle is not None:
            tx = ax.sx(target_cycle)
            if cycling_rect[0] - 1 <= tx <= cycling_rect[2] + 1:
                b.line(tx, cycling_rect[1], tx, cycling_rect[3], stroke="#7a828a", sw=0.8, dash="3 3")
                at_reached = target_cycle in observed
                b.text(tx + 3, cycling_rect[1] + fs * 0.95,
                       f"target {target_cycle}" + ("" if at_reached else " (not reached)"),
                       size=fs * 0.66, fill=MUTED)
        entries = [(f"{capacity_type.capitalize()} capacity ({cap_unit_short})", CAPACITY, "")]
        if ce_pts:
            entries.append(("Coulombic efficiency (%)", CE, "4 3"))
        _legend_box(b, cycling_rect[2] - fs * 0.15, cycling_rect[1] + fs * 0.25,
                    entries, max(len(e[0]) for e in entries))
        cyc_manifest["capacity_points"] = len(cap_pts)
        cyc_manifest["ce_points"] = len(ce_pts)
        cyc_manifest["x_range"] = list(xr)
    else:
        _message(b, cycling_rect, "No cycle capacity values could be computed")

    # --- (c) retention
    pc = cells[2]
    _panel_frame(b, pc, "(c) Capacity retention", RETENTION)
    ret_rect = inner[2]
    ret_manifest: Dict[str, Any] = {"points": 0}
    if ret_pts:
        xr = x_range_cycle
        y_hi = max([v for _, v in ret_pts] + [110.0])
        yr = (0.0, y_hi * 1.02)
        ax = Axes(b, ret_rect, xr, yr, "Cycle number", "Capacity retention (%)",
                  ticks(xr[0], xr[1]), ticks(yr[0], yr[1]))
        b.line(ret_rect[0], ax.sy(100.0), ret_rect[2], ax.sy(100.0), stroke="#9aa1a8", sw=0.6, dash="2 3")
        for mc in missing_cycles:
            if xr[0] <= mc <= xr[1]:
                xx = ax.sx(mc)
                b.line(xx, ret_rect[1], xx, ret_rect[3], stroke="#c7ccd1", sw=0.5, dash="1 3")
        for seg in _segments(ret_pts, ax.sx, ax.sy):
            if len(seg) >= 2:
                b.polyline(seg, stroke=RETENTION, sw=1.5)
            for xx, yy in seg:
                b.circle(xx, yy, max(1.8, fs * 0.18), fill=RETENTION, shape="square")
        if reference_cycle is not None:
            b.text(ret_rect[0] + fs * 0.3, ret_rect[1] + fs * 0.95,
                   f"reference cycle {reference_cycle}", size=fs * 0.68, fill=MUTED)
        if target_cycle is not None:
            match = next((v for cy, v in ret_pts if cy == target_cycle), None)
            if match is not None:
                b.text(ret_rect[2] - fs * 0.2, ret_rect[1] + fs * 0.95,
                       f"{match:.1f}% at cycle {target_cycle}", size=fs * 0.68, anchor="end", fill=MUTED)
        ret_manifest["points"] = len(ret_pts)
        ret_manifest["x_range"] = list(xr)
    else:
        _message(b, ret_rect, "Retention unavailable: " + str(reference_reason or "no reference capacity"))

    # --- (d) key values card
    pd = cells[3]
    _panel_frame(b, pd, "(d) Key values", INK)
    card = inner[3]
    x0, y0, x1, y1 = card
    b.rect(x0, y0, x1 - x0, y1 - y0, fill="#f8f9fa", stroke="#d5d9de", sw=0.55, rx=2.5)
    specs = [
        ("Data", str(model.get("data_filename", "input.csv"))),
        ("Cycles", f"{len(cycles)}" + (f" (range {observed[0]}-{observed[-1]})" if observed else "")),
        ("Missing", ", ".join(map(str, missing_cycles)) or "none"),
        ("Incomplete", ", ".join(map(str, incomplete_cycles)) or "none"),
        ("Mass", f"{mass.get('value', 'n/a')} {mass.get('unit') or ''} = {mass.get('grams') or 'n/a'} g"),
        ("Capacity", f"{capacity_type}, {basis} ({cap_unit_short}); counter: {model.get('capacity_mode', 'n/a')}"),
        ("Retention", (f"cycle {reference_cycle} ({model.get('retention_branch', '')}), "
                       f"Q={reference_value if reference_value is not None else 'null'}")
         if reference_cycle is not None else "unavailable"),
        ("CE def", str(model.get("ce_definition") or "discharge/charge")),
        ("Target/profile", ", ".join(map(str, model.get('profile_cycles') or [])) or "none"),
        ("Width", str(model.get("width_attr") or fnum(W))),
        ("Status", status),
    ]
    if synthetic:
        specs.append(("Dataset", "SYNTHETIC EXAMPLE - invented data"))
    label_w = fs * 6.7
    value_x = x0 + label_w + fs * 0.35
    y = y0 + fs * 0.95
    for label, value in specs:
        b.text(x0 + fs * 0.45, y, label, size=fs * 0.64, fill=MUTED, weight="bold")
        for line in wrap(str(value), max(10, int((x1 - value_x - fs * 0.35) / (fs * 0.50)))):
            b.text(value_x, y, line, size=fs * 0.67)
            y += fs * 0.86
        y += fs * 0.18
        if y > y1 - fs * 0.35:
            break

    # footer
    b.line(outer, H - footer_h + fs * 0.25, W - outer, H - footer_h + fs * 0.25,
           stroke="#d5d9de", sw=0.6)
    footer = "Editable SVG vector output | missing records are not interpolated | read-back check: scripts/verify_figure.py"
    b.text(W / 2, H - footer_h * 0.35, footer, size=fs * 0.58, anchor="middle", fill=MUTED)

    svg = b.to_svg()
    labels = [
        "(a) Charge-discharge profiles", "(b) Cycling performance", "(c) Capacity retention", "(d) Key values",
    ]
    if cap_pts or ret_pts:
        labels += ["Cycle number"]
    if cap_pts or profile_series:
        labels += [cap_label]
    if profile_series:
        labels += ["Voltage (V)", "Charge", "Discharge"]
    if cap_pts:
        labels += ["Coulombic efficiency (%)"] if ce_pts else []
    if ret_pts:
        labels += ["Capacity retention (%)"]
    manifest = {
        "engine": "battery-figure-forge",
        "title": title,
        "width": b.width_attr,
        "viewBox": f"0 0 {W:.2f} {H:.2f}",
        "height_px": H,
        "panels": [
            {"id": "profiles", "label": "(a) Charge-discharge profiles"},
            {"id": "cycling", "label": "(b) Cycling performance"},
            {"id": "retention", "label": "(c) Capacity retention"},
            {"id": "summary", "label": "(d) Key values"},
        ],
        "profile_series": profile_series_manifest,
        "capacity_series_points": cyc_manifest.get("capacity_points", 0),
        "ce_series_points": cyc_manifest.get("ce_points", 0),
        "retention_series_points": ret_manifest.get("points", 0),
        "profile_cycles": list(dict.fromkeys(s["cycle"] for s in profile_series)),
        "missing_cycle_guides": missing_cycles,
        "incomplete_cycles": incomplete_cycles,
        "target_cycle": target_cycle,
        "reference_cycle": reference_cycle,
        "capacity_type": capacity_type,
        "capacity_basis": basis,
        "capacity_unit_label": cap_label,
        "ce_definition": model.get("ce_definition", "discharge/charge"),
        "expected_labels": labels,
        "text_elements": len(b.texts),
        "image_elements": 0,
        "synthetic": synthetic,
        "checks": {
            "has_profiles": bool(profile_series_manifest),
            "has_cycling_series": bool(cap_pts),
            "has_retention_series": bool(ret_pts),
            "has_four_panels": True,
            "capacity_label": cap_label,
            "width_attr": b.width_attr,
        },
    }
    manifest["checks"]["series_counts_consistent"] = (
        manifest["capacity_series_points"] == len(cap_pts)
        and manifest["ce_series_points"] == len(ce_pts)
        and manifest["retention_series_points"] == len(ret_pts)
    )
    return svg, manifest


def render_blocked(width_px: float, height_px: float, width_attr: str, title: str,
                   message: str) -> Tuple[str, Dict[str, Any]]:
    b = Builder(width_px, height_px, width_attr, title)
    b.text(b.w / 2, b.base * 2.2, title, size=b.base * 1.15, weight="bold", anchor="middle")
    lines = wrap("Could not build the measured figure: " + message,
                 max(30, int((b.w - 30) / (b.base * 0.55))))
    y = max(80.0, b.h * 0.35)
    for line in lines:
        b.text(b.w / 2, y, line, size=b.base * 0.82, anchor="middle", fill=MUTED)
        y += b.base * 1.2
    manifest = {
        "engine": "battery-figure-forge", "title": title, "width": b.width_attr,
        "viewBox": f"0 0 {b.w:.2f} {b.h:.2f}", "height_px": b.h,
        "panels": [], "profile_series": [], "capacity_series_points": 0,
        "ce_series_points": 0, "retention_series_points": 0, "profile_cycles": [],
        "missing_cycle_guides": [], "incomplete_cycles": [], "target_cycle": None,
        "reference_cycle": None, "capacity_type": "", "capacity_basis": "",
        "capacity_unit_label": "", "ce_definition": "", "expected_labels": [],
        "text_elements": len(b.texts), "image_elements": 0, "synthetic": False,
        "checks": {"blocked": True, "width_attr": b.width_attr},
    }
    return b.to_svg(), manifest
