#!/usr/bin/env python3
"""Document inventory: every SVG element with its byte span and template role.

Document-first direction: before any comparison with data.json, the whole
figure is inventoried and each element is classified into a template role
(curve, axis, tick, legend, card stick, label family, ...). Panels are
discovered from long horizontal axis lines, so horizontally side-by-side
and vertically stacked (single-column) layouts both work. Roles come from
geometry + content heuristics; element ids are used when present but never
required. Stdlib only.
"""
from __future__ import annotations

import re
from pathlib import Path

ATTR = re.compile(r'([\w:-]+)\s*=\s*"([^"]*)"')
NUM = re.compile(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?")
ELEMS = [
    ("text", re.compile(r"<text\b[^>]*>.*?</text\s*>", re.S)),
    ("polyline", re.compile(r"<polyline\b[^>]*/?>", re.S)),
    ("path", re.compile(r"<path\b[^>]*/?>", re.S)),
    ("line", re.compile(r"<line\b[^>]*/?>", re.S)),
    ("rect", re.compile(r"<rect\b[^>]*/?>", re.S)),
]
PDF_NUM = re.compile(r"\d{2}-\d{3,4}-\d{4}")
HKL_SHAPE = re.compile(r"^\(?\s*\d\s*\d\s*\d\s*\)?$")


def f(v, d=0.0):
    try:
        return float(v)
    except Exception:
        return d


def parse_points(s):
    nums = [float(x) for x in NUM.findall(s or "")]
    return list(zip(nums[0::2], nums[1::2]))


def path_pts(d):
    pts, cx, cy = [], 0.0, 0.0
    for cmd, args in re.findall(r"([MLHVZmlhvz])\s*([^MLHVZmlhvz]*)", d or ""):
        ns = [float(x) for x in NUM.findall(args)]
        if cmd in "MmLl":
            for i in range(0, len(ns) - 1, 2):
                cx, cy = (ns[i], ns[i + 1]) if cmd.isupper() else (cx + ns[i], cy + ns[i + 1])
                pts.append((cx, cy))
        elif cmd in "Hh":
            for n in ns:
                cx = n if cmd == "H" else cx + n
                pts.append((cx, cy))
        elif cmd in "Vv":
            for n in ns:
                cy = n if cmd == "V" else cy + n
                pts.append((cx, cy))
    return pts


class Inventory:
    def __init__(self, text):
        self.text = text
        self.elements = []
        m = re.search(r"<svg\b[^>]*>", text)
        a = dict(ATTR.findall(m.group(0))) if m else {}
        self.width = f(a.get("width"), 500.0)
        self.height = f(a.get("height"), 720.0)
        for tag, rex in ELEMS:
            for mm in rex.finditer(text):
                raw = mm.group(0)
                at = dict(ATTR.findall(raw.split(">")[0] + ">"))
                el = {"tag": tag, "id": at.get("id"), "span": (mm.start(), mm.end()),
                      "raw": raw, "attrs": at, "role": "other"}
                if tag == "text":
                    body = raw[raw.index(">") + 1: raw.rindex("</")]
                    el["content"] = re.sub(r"<[^>]+>", "", body)
                    el["x"], el["y"] = f(at.get("x")), f(at.get("y"))
                    el["anchor"] = at.get("text-anchor", "start")
                    el["transform"] = at.get("transform", "")
                    el["font_size"] = f(at.get("font-size"), 12.0)
                    el["fill"] = at.get("fill", "#000000")
                elif tag in ("polyline", "path"):
                    el["points"] = parse_points(at.get("points")) if tag == "polyline" else path_pts(at.get("d"))
                    el["stroke"] = at.get("stroke", "none")
                    el["stroke_width"] = f(at.get("stroke-width"), 1.0)
                    el["geom_raw"] = at.get("points") if tag == "polyline" else at.get("d")
                elif tag == "line":
                    el["x1"], el["y1"] = f(at.get("x1")), f(at.get("y1"))
                    el["x2"], el["y2"] = f(at.get("x2")), f(at.get("y2"))
                    el["stroke"] = at.get("stroke", "none")
                    el["stroke_width"] = f(at.get("stroke-width"), 1.0)
                elif tag == "rect":
                    el["x"], el["y"] = f(at.get("x")), f(at.get("y"))
                    el["w"], el["h"] = f(at.get("width")), f(at.get("height"))
                    el["fill"] = at.get("fill", "none")
                    el["stroke"] = at.get("stroke", "none")
                self.elements.append(el)
        self.elements.sort(key=lambda e: e["span"][0])
        for i, el in enumerate(self.elements):
            el["ordinal"] = i
            el["key"] = el["id"] or f"{el['tag']}#{i}"
        self.panels = self._panels()
        self._classify()

    # ---------- panels ----------
    def _panels(self):
        axes = [e for e in self.elements if e["tag"] == "line"
                and abs(e["y1"] - e["y2"]) <= 0.6
                and abs(e["x2"] - e["x1"]) >= 80]
        axes.sort(key=lambda e: (e["y1"], e["x1"]))
        panels = []
        for ax in axes:
            panels.append({"axis": ax, "x1": min(ax["x1"], ax["x2"]),
                           "x2": max(ax["x1"], ax["x2"]), "y": ax["y1"],
                           "tick_texts": [], "curves": [], "sticks": []})
        return panels

    def panel_of(self, el):
        """Nearest panel by geometry (works for side-by-side and stacked)."""
        if not self.panels:
            return None
        if el["tag"] == "text":
            x, y = el["x"], el["y"]
        elif el["tag"] in ("polyline", "path"):
            pts = el["points"]
            if not pts:
                return None
            x = sum(p[0] for p in pts) / len(pts)
            y = sum(p[1] for p in pts) / len(pts)
        elif el["tag"] == "line":
            x, y = (el["x1"] + el["x2"]) / 2, (el["y1"] + el["y2"]) / 2
        else:
            x, y = el["x"] + el["w"] / 2, el["y"] + el["h"] / 2
        best, bd = None, None
        for p in self.panels:
            dx = max(p["x1"] - x, 0, x - p["x2"])
            dy = abs(y - p["y"])
            d = dx * 3 + dy
            if bd is None or d < bd:
                best, bd = p, d
        return best

    # ---------- roles ----------
    def _classify(self):
        els = self.elements
        # curves and sticks
        for el in els:
            if el["tag"] in ("polyline", "path") and len(el.get("points", [])) >= 20:
                el["role"] = "curve"
                p = self.panel_of(el)
                if p:
                    p["curves"].append(el)
            elif el["tag"] == "line":
                vert = abs(el["x1"] - el["x2"]) <= 0.6
                length = abs(el["y2"] - el["y1"])
                horiz = abs(el["y1"] - el["y2"]) <= 0.6
                hlen = abs(el["x2"] - el["x1"])
                p = self.panel_of(el)
                if vert and length >= 80 and p and abs(el["x1"] - p["x1"]) <= 1.5:
                    el["role"] = "axis_y"
                elif horiz and hlen >= 80:
                    el["role"] = "axis_x"
                elif vert and 15 < length < 260 and p and p["x1"] + 1 < el["x1"] < p["x2"]:
                    el["role"] = "card_stick"
                    p["sticks"].append(el)
                elif vert and length <= 8 and p and abs(el["y1"] - p["y"]) <= 2:
                    el["role"] = "tick_mark"
                elif horiz and 8 <= hlen <= 70 and el["stroke_width"] >= 2 \
                        and el["stroke"] not in ("none", "#000000", "black"):
                    el["role"] = "legend_swatch"
        # legend swatch rects
        for el in els:
            if el["tag"] == "rect" and el["w"] <= 70 and el["h"] <= 20 \
                    and el["fill"] not in ("none", "#ffffff", "white"):
                el["role"] = "legend_swatch"
        # texts
        axis_y_max = max((p["y"] for p in self.panels), default=self.height)
        for el in els:
            if el["tag"] != "text" or el["role"] != "other":
                continue
            c = el["content"].strip()
            p = self.panel_of(el)
            if "rotate" in el["transform"]:
                el["role"] = "axis_title_y"
            elif PDF_NUM.search(c) or re.search(r"pdf|jcpds|icdd", c, re.I):
                el["role"] = "card_label"
            elif re.fullmatch(r"\(?[a-zA-Z]\)?", c):
                el["role"] = "panel_title"
            elif p and self._is_num(c) and p["y"] < el["y"] <= p["y"] + 35 \
                    and p["x1"] - 15 <= el["x"] <= p["x2"] + 15:
                el["role"] = "tick_label"
                p["tick_texts"].append(el)
            elif el["y"] > axis_y_max + 35:
                el["role"] = "axis_title_x"
            else:
                sw = self._swatch_for(el)
                if sw is not None and not HKL_SHAPE.match(c) and not self._is_num(c):
                    el["role"] = "legend_text"
                    el["swatch"] = sw
                elif self._near_curve_end(el):
                    el["role"] = "sample_label"
                elif HKL_SHAPE.match(c) or (self._is_num(c) and self._above_curve(el)):
                    el["role"] = "peak_label"

    @staticmethod
    def _is_num(c):
        try:
            float(c.rstrip("°"))
            return True
        except Exception:
            return False

    def _swatch_for(self, t):
        for el in self.elements:
            if el["role"] != "legend_swatch":
                continue
            if el["tag"] == "line":
                x2, y = el["x2"], el["y1"] + 4
            else:
                x2, y = el["x"] + el["w"], el["y"] + el["h"] / 2 + 4
            if x2 - 6 <= t["x"] <= x2 + 110 and abs(t["y"] - y) <= 13:
                return el
        return None

    def _near_curve_end(self, t):
        for el in self.elements:
            if el["role"] != "curve":
                continue
            ex, ey = max(el["points"], key=lambda p: p[0])
            if ex - 150 <= t["x"] <= ex + 40 and abs(t["y"] - ey) <= 55:
                return True
        return False

    def _above_curve(self, t):
        for el in self.elements:
            if el["role"] != "curve":
                continue
            near = [p for p in el["points"] if abs(p[0] - t["x"]) <= 14]
            if near and t["y"] <= min(p[1] for p in near) + 6:
                return True
        return False

    # ---------- axis calibration ----------
    def calibrate(self):
        """Robust per-panel fit: a wrong tick label is an OUTLIER, not noise.

        Iteratively drop the worst-residual tick until the fit is tight
        (<=1 px) or too few ticks remain; dropped ticks are recorded as
        outliers for the tick verification to adjudicate.
        """
        out = []
        for p in self.panels:
            ticks = [(float(t["content"].rstrip("°")), t) for t in p["tick_texts"]
                     if self._is_num(t["content"].strip())]
            if len(ticks) < 2:
                p["map"] = None
                continue
            kept = list(ticks)
            outliers = []
            fit = self._fit(kept)
            while fit and fit["residual"] > 1.0 and len(kept) >= 4:
                worst = max(kept, key=lambda vt: abs(vt[1]["x"] - (fit["slope"] * vt[0] + fit["intercept"])))
                kept.remove(worst)
                outliers.append(worst[1])
                fit = self._fit(kept)
            if not fit:
                p["map"] = None
                continue
            fit["outliers"] = outliers
            fit["values"] = [v for v, _ in kept]
            fit["texts"] = [t for _, t in kept]
            p["map"] = fit
            out.append(p)
        return out

    @staticmethod
    def _fit(ticks):
        if len(ticks) < 2:
            return None
        xs = [t["x"] for _, t in ticks]
        vs = [v for v, _ in ticks]
        n = len(ticks)
        mv, mx = sum(vs) / n, sum(xs) / n
        den = sum((v - mv) ** 2 for v in vs)
        if den == 0:
            return None
        slope = sum((v - mv) * (x - mx) for v, x in zip(vs, xs)) / den
        inter = mx - slope * mv
        resid = max(abs(x - (slope * v + inter)) for v, x in zip(vs, xs))
        return {"slope": slope, "intercept": inter, "residual": resid}

    def to_px(self, p, theta):
        return p["map"]["slope"] * theta + p["map"]["intercept"]

    def to_theta(self, p, x):
        m = p["map"]
        if not m or m["slope"] == 0:
            return None
        return (x - m["intercept"]) / m["slope"]

    def by_role(self, role):
        return [e for e in self.elements if e["role"] == role]


def load(path):
    return Inventory(Path(path).read_text(encoding="utf-8"))
