#!/usr/bin/env python3
"""Local figure edit with a protected region and a version ledger.

One command: read case -> resolve base -> resolve mask -> patch text -> verify
-> append ledger -> write contract. Standard library only for the SVG path.

The design point that matters: the output is produced by string surgery on the
source text, so every byte outside the edited span is carried through by
construction. Verification then re-parses the output from zero and checks that
the edit landed and the protected area is untouched.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT_DEFAULT = Path("/app/output")
IN_DEFAULT = Path("/input")

TAG = re.compile(r"<(/?)([A-Za-z_][\w:.\-]*)((?:\"[^\"]*\"|'[^']*'|[^>\"'])*?)(/?)>", re.S)
ATTR = re.compile(r"([A-Za-z_:][-\w:.]*)\s*=\s*(\"([^\"]*)\"|'([^']*)')", re.S)
VOID = {"br", "hr", "img", "image", "path", "line", "rect", "circle", "ellipse",
        "polygon", "polyline", "use", "stop", "marker", "animate", "set"}

COLOR_NAMES = {
    "black": "#000000", "white": "#ffffff", "red": "#ff0000", "green": "#008000",
    "blue": "#0000ff", "yellow": "#ffff00", "orange": "#ffa500", "purple": "#800080",
    "gray": "#808080", "grey": "#808080", "lightgray": "#d3d3d3",
    "lightgrey": "#d3d3d3", "darkgray": "#a9a9a9", "brown": "#a52a2a",
    "pink": "#ffc0cb", "cyan": "#00ffff", "magenta": "#ff00ff", "navy": "#000080",
    "teal": "#008080", "gold": "#ffd700", "silver": "#c0c0c0", "none": "none",
}

COLOR_KEYS = {"color", "colour", "fill", "fill_color", "fillcolor", "background_color"}
STROKE_KEYS = {"stroke", "stroke_color", "strokecolor", "border_color", "outline",
               "edge_color"}
MATERIAL_KEYS = {"material", "texture", "pattern", "fill_pattern", "gradient"}
SHAPE_KEYS = {"shape", "geometry", "form", "outline_shape"}
ASSET_KEYS = {"asset", "asset_path", "image", "replace_with", "material_file",
              "texture_file", "icon", "sprite"}


def norm_color(v: str) -> str:
    s = str(v).strip().strip('"\'')
    low = s.lower()
    if low in COLOR_NAMES:
        return COLOR_NAMES[low]
    # keep the case the case gave us; only canonicalise for comparison
    if re.fullmatch(r"#[0-9a-fA-F]{3}", s):
        return "#" + "".join(c * 2 for c in s[1:])
    if re.fullmatch(r"#[0-9a-fA-F]{6}", s):
        return s
    m = re.fullmatch(r"rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", low)
    if m:
        return "#%02x%02x%02x" % tuple(int(g) for g in m.groups())
    return s


def sha(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def pick(d: dict, names, default=None):
    for n in names:
        for k in (n, n.replace("_", "")):
            if k in d and d[k] not in (None, ""):
                return d[k]
    return default


# --------------------------------------------------------------------------- #
# SVG text model: elements are spans of the source, never re-serialised.
# --------------------------------------------------------------------------- #
class El:
    __slots__ = ("tag", "raw_open", "attrs", "open_start", "open_end",
                 "span_start", "span_end", "depth", "parent", "children", "idx")

    def __init__(self, tag, raw_open, attrs, os_, oe, depth, parent):
        self.tag = tag
        self.raw_open = raw_open
        self.attrs = attrs
        self.open_start = os_
        self.open_end = oe
        self.span_start = os_
        self.span_end = oe
        self.depth = depth
        self.parent = parent
        self.children = []
        self.idx = -1

    @property
    def key(self):
        ident = self.attrs.get("id") or self.attrs.get("data-id")
        return f"{self.tag}#{ident}" if ident else None

    @property
    def label(self):
        return (self.attrs.get("data-label") or self.attrs.get("aria-label")
                or self.attrs.get("inkscape:label") or "")


def parse_attrs(blob: str) -> dict:
    out = {}
    for m in ATTR.finditer(blob):
        val = m.group(3) if m.group(3) is not None else m.group(4)
        out[m.group(1)] = val
    return out


def parse_svg(text: str):
    """Return (elements in document order, {name: El} for ids)."""
    els, stack, ids = [], [], {}
    for m in TAG.finditer(text):
        closing, name, blob, selfclose = m.group(1), m.group(2), m.group(3), m.group(4)
        name_l = name.lower()
        if closing:
            while stack:
                e = stack.pop()
                e.span_end = m.end()
                if e.tag == name:
                    break
            continue
        is_void = bool(selfclose) or name_l in VOID
        e = El(name, m.group(0), parse_attrs(blob), m.start(), m.end(),
               len(stack), stack[-1] if stack else None)
        if stack:
            stack[-1].children.append(e)
        e.idx = len(els)
        els.append(e)
        if e.attrs.get("id"):
            ids.setdefault(e.attrs["id"], e)
        if not is_void:
            stack.append(e)
    for e in stack:  # unclosed at EOF
        e.span_end = len(text)
    return els, ids


def text_of(text: str, el: El) -> str:
    if el.span_end <= el.open_end:
        return ""
    return re.sub(r"<[^>]*>", "", text[el.open_end:el.span_end]).strip()


def bbox_of(attrs: dict) -> tuple:
    tag_hint = 0.0
    def f(k, d=0.0):
        try:
            return float(str(attrs.get(k, d)))
        except ValueError:
            return d
    x, y = f("x"), f("y")
    w, h = f("width"), f("height")
    if w or h:
        return x, y, w, h
    if "cx" in attrs:
        rx, ry = f("r"), f("r") or f("ry")
        rx = f("rx") or rx
        return f("cx") - rx, f("cy") - ry, 2 * rx, 2 * ry
    return None


# --------------------------------------------------------------------------- #
# Case reading
# --------------------------------------------------------------------------- #
def load_case(indir: Path) -> dict:
    p = indir / "case.json"
    if not p.exists():
        for cand in indir.glob("*.json"):
            p = cand
            break
    if not p.exists():
        raise SystemExit("blocked: no case.json under %s" % indir)
    data = json.loads(p.read_text(encoding="utf-8"))
    data.setdefault("_case_path", str(p))
    return data


def figure_of(case: dict):
    """The base figure file, plus its declared figure id."""
    figs = pick(case, ["figures", "figure", "figure_list", "figs"], None)
    if isinstance(figs, list) and figs:
        f0 = figs[0]
        if isinstance(f0, dict):
            return pick(f0, ["path", "file", "src"], None), pick(f0, ["figure_id", "id", "name"], "figure")
        return f0, "figure"
    if isinstance(figs, str):
        return figs, "figure"
    for k in ("figure_path", "image", "src", "path", "input_figure", "base_figure"):
        if case.get(k):
            return case[k], "figure"
    return None, "figure"


def rounds_of(case: dict) -> list:
    raw = pick(case, ["rounds", "round_list", "steps", "iterations", "edits", "round"], None)
    if isinstance(raw, dict):
        raw = [raw]
    if isinstance(raw, list) and raw and isinstance(raw[0], dict):
        return raw
    return [case]


def norm_round(r: dict, case: dict, i: int) -> dict:
    base = pick(r, ["base", "base_version", "from", "from_version", "based_on",
                    "parent", "source_version", "input_version"], None)
    if base is None:
        base = pick(case, ["base", "base_version", "initial_version"], None)
    target = pick(r, ["object", "objects", "target", "targets", "id", "object_id",
                      "node", "element", "elements", "name", "label"], None)
    region = pick(r, ["region", "area", "bbox", "roi", "rectangle"], None)
    change = pick(r, ["change", "changes", "set", "properties", "attrs", "to",
                      "attribute", "modifications"], None)
    if change is None:
        change = {}
        for k, v in r.items():
            kl = k.lower()
            if kl in COLOR_KEYS | STROKE_KEYS | MATERIAL_KEYS | SHAPE_KEYS | ASSET_KEYS:
                change[k] = v
    if isinstance(change, str):
        change = {pick(r, ["attribute", "attr", "property"], "fill"): change}
    if isinstance(change, list):
        change = change[0] if change and isinstance(change[0], dict) else {}
    if isinstance(target, list) and len(target) == 1:
        target = target[0]
    protect = pick(r, ["protected", "protect", "keep", "untouched", "must_not_change",
                       "frozen", "keep_unchanged", "protected_regions"], [])
    if protect is None:
        protect = []
    if isinstance(protect, (str, dict)):
        protect = [protect]
    return {"round": pick(r, ["round", "round_id", "index", "id"], i + 1),
            "base": base, "target": target, "region": region,
            "change": change if isinstance(change, dict) else {},
            "protected": protect,
            "note": pick(r, ["note", "notes", "description", "reason"], "")}


# --------------------------------------------------------------------------- #
# Mask resolution
# --------------------------------------------------------------------------- #
def as_region(v):
    if isinstance(v, dict):
        if "x" in v and ("w" in v or "width" in v):
            w = v.get("w", v.get("width"))
            h = v.get("h", v.get("height"))
            try:
                return (float(v["x"]), float(v.get("y", 0)), float(w), float(h))
            except (TypeError, ValueError):
                return None
        pts = v.get("points") or v.get("polygon")
        if isinstance(pts, list) and len(pts) >= 3:
            xs = [float(p[0]) for p in pts]
            ys = [float(p[1]) for p in pts]
            return (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))
    if isinstance(v, (list, tuple)) and len(v) == 4 and all(
            isinstance(n, (int, float)) for n in v):
        return tuple(float(n) for n in v)
    return None


def intersects(a, b) -> bool:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return not (ax + aw <= bx or bx + bw <= ax or ay + ah <= by or by + bh <= ay)


def resolve_mask(entries, els, ids, text) -> tuple:
    """Return (set of element indices, list of unresolved names)."""
    hits, missing = set(), []
    for entry in entries:
        if entry is None:
            continue
        if isinstance(entry, dict):
            reg = as_region(entry)
            name = pick(entry, ["id", "object", "target", "name", "label"], None)
            if reg:
                for e in els:
                    bb = bbox_of(e.attrs)
                    if bb and intersects(bb, reg):
                        hits.add(e.idx)
            elif name:
                r = match_element(name, els, ids, text)
                if r is None:
                    missing.append(str(name))
                else:
                    hits.add(r.idx)
            continue
        s = str(entry)
        low = s.lower()
        if low in ("background", "canvas", "bg", "背景"):
            vb = None
            for e in els:
                if e.tag.lower() == "svg":
                    vb = bbox_of(e.attrs)
                    break
            for e in els:
                bb = bbox_of(e.attrs)
                if not bb or e.tag.lower() == "svg":
                    continue
                if vb and abs(bb[2] - vb[2]) < 1e-6 and abs(bb[3] - vb[3]) < 1e-6:
                    hits.add(e.idx)
                    break
            continue
        if low in ("all", "everything", "其余"):
            hits.update(e.idx for e in els if bbox_of(e.attrs))
            continue
        if low.startswith("except:"):
            keep = set()
            for nm in s.split(":", 1)[1].split(","):
                r = match_element(nm.strip(), els, ids, text)
                if r is not None:
                    keep.add(r.idx)
            hits.update(e.idx for e in els
                        if bbox_of(e.attrs) and e.idx not in keep)
            continue
        r = match_element(s, els, ids, text)
        if r is None:
            missing.append(s)
        else:
            hits.add(r.idx)
    return hits, missing


def match_element(name, els, ids, text):
    s = str(name).strip()
    if s in ids:
        return ids[s]
    cands = []
    for i, e in enumerate(els):
        vals = [e.attrs.get("id"), e.attrs.get("data-id"), e.attrs.get("data-label"),
                e.attrs.get("aria-label")]
        if any(v and v.strip().lower() == s.lower() for v in vals):
            cands.append(e)
            continue
        if e.tag.lower() == "text" and text_of(text, e).lower() == s.lower():
            cands.append(owner_of(els, i))
    uniq = [c for c in cands if c is not None]
    uniq = [c for i, c in enumerate(uniq) if c not in uniq[:i]]
    if len(uniq) == 1:
        return uniq[0]
    if len(uniq) > 1:
        pool = [c for c in uniq if c.tag.lower() not in ("text", "svg", "g", "defs")]
        if len(pool) == 1:
            return pool[0]
        if pool:
            outer = min(pool, key=lambda c: c.depth)
            if sum(1 for c in pool if c.depth == outer.depth) == 1:
                return outer
    return None


SHAPES = {"rect", "circle", "ellipse", "polygon", "polyline", "path", "image", "use"}


def owner_of(els, i):
    """The graphical element a text label belongs to: nearest preceding shape."""
    for j in range(i - 1, -1, -1):
        e = els[j]
        if e.tag.lower() in SHAPES:
            return e
        if e.tag.lower() in ("svg", "defs"):
            break
    return None


# --------------------------------------------------------------------------- #
# Editing
# --------------------------------------------------------------------------- #
def set_attrs_in_open(raw_open: str, updates: dict, removals=()) -> str:
    """Rewrite only the named attributes of one opening tag, keeping the rest."""
    head = re.match(r"<([A-Za-z_][\w:.\-]*)", raw_open)
    body_start = head.end() if head else 0
    tail = "/>" if raw_open.rstrip().endswith("/>") else ">"
    body_end = raw_open.rstrip().rfind(tail)
    body = raw_open[body_start:body_end]
    for k in removals:
        body = re.sub(r"\s+%s\s*=\s*(\"[^\"]*\"|'[^']*')" % re.escape(k), "", body)
    for k, v in updates.items():
        pat = re.compile(r"(\s+%s\s*=\s*)(\"[^\"]*\"|'[^']*')" % re.escape(k))
        m = pat.search(body)
        q = m.group(2)[0] if m else '"'          # keep the quote style already used
        val = '%s%s%s' % (q, escape(v).replace(q, "&quot;" if q == '"' else "&apos;"), q)
        if m:
            body = pat.sub(lambda _m: _m.group(1) + val, body, count=1)
        else:
            body = body.rstrip() + " " + k + "=" + val
    return raw_open[:body_start] + body + raw_open[body_end:]


def escape(v) -> str:
    return (str(v).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def shape_replace(el: El, shape: str, style_attrs: dict, inner: str = "") -> str:
    bb = bbox_of(el.attrs)
    if not bb:
        return ""
    x, y, w, h = bb
    cx, cy = x + w / 2.0, y + h / 2.0
    keep = dict(style_attrs)
    ident = el.attrs.get("id")
    if ident:
        keep["id"] = ident
    base = " ".join('%s="%s"' % (k, escape(v)) for k, v in keep.items())
    s = shape.strip().lower()
    open_tag = ""

    def wrap(tag, extra=""):
        if inner.strip():
            return "<%s %s %s>%s</%s>" % (tag, extra, base, inner, tag)
        return "<%s %s %s/>" % (tag, extra, base)

    if s in ("circle", "dot", "round"):
        r = min(w, h) / 2.0
        open_tag = wrap("circle", 'cx="%g" cy="%g" r="%g"' % (cx, cy, r))
    elif s in ("ellipse", "oval"):
        open_tag = wrap("ellipse", 'cx="%g" cy="%g" rx="%g" ry="%g"'
                        % (cx, cy, w / 2.0, h / 2.0))
    elif s in ("diamond", "rhombus"):
        pts = "%g,%g %g,%g %g,%g %g,%g" % (cx, y, x + w, cy, cx, y + h, x, cy)
        open_tag = wrap("polygon", 'points="%s"' % pts)
    elif s in ("triangle",):
        pts = "%g,%g %g,%g %g,%g" % (cx, y, x + w, y + h, x, y + h)
        open_tag = wrap("polygon", 'points="%s"' % pts)
    elif s in ("hexagon",):
        pts = "%g,%g %g,%g %g,%g %g,%g %g,%g %g,%g" % (
            x, cy, x + w * 0.25, y, x + w * 0.75, y, x + w, cy,
            x + w * 0.75, y + h, x + w * 0.25, y + h)
        open_tag = wrap("polygon", 'points="%s"' % pts)
    elif s in ("rounded", "rounded_rect", "roundrect", "capsule"):
        r = min(w, h) * 0.25
        open_tag = wrap("rect", 'x="%g" y="%g" width="%g" height="%g" rx="%g" ry="%g"'
                        % (x, y, w, h, r, r))
    elif s in ("rect", "rectangle", "square", "box"):
        open_tag = wrap("rect", 'x="%g" y="%g" width="%g" height="%g"' % (x, y, w, h))
    return open_tag


def asset_markup(path: Path, el: El) -> str:
    bb = bbox_of(el.attrs)
    x, y, w, h = bb if bb else (0.0, 0.0, 60.0, 60.0)
    data = path.read_bytes()
    if path.suffix.lower() in (".svg",) or data[:5] == b"<?xml" or b"<svg" in data[:400]:
        inner = data.decode("utf-8", "replace")
        m = re.search(r"<svg([^>]*)>(.*)</svg>", inner, re.S)
        if m:
            head, body = m.group(1), m.group(2)
            vb = re.search(r'viewBox\s*=\s*"([^"]+)"', head)
            sw = sh = None
            if vb:
                nums = [float(n) for n in re.split(r"[\s,]+", vb.group(1).strip()) if n]
                if len(nums) == 4:
                    sw, sh = nums[2], nums[3]
            sx = w / sw if sw else 1.0
            sy = h / sh if sh else 1.0
            return ('<g transform="translate(%g,%g) scale(%g,%g)">%s</g>'
                    % (x, y, sx, sy, body))
    mime = "image/png" if path.suffix.lower() in (".png",) else "image/jpeg"
    b64 = base64.b64encode(data).decode("ascii")
    return ('<image x="%g" y="%g" width="%g" height="%g" preserveAspectRatio="xMidYMid meet" '
            'xlink:href="data:%s;base64,%s"/>' % (x, y, w, h, mime, b64))


def sibling_style(els, target: El, tag: str) -> dict:
    """Sample the stroke/line conventions used by the target's own neighbours."""
    sample = {}
    for e in els:
        if e is target or e.tag != tag or e.depth != target.depth:
            continue
        for k in ("stroke", "stroke-width", "stroke-linejoin", "font-family",
                  "font-size", "opacity", "fill-opacity"):
            if k in e.attrs and k not in sample:
                sample[k] = e.attrs[k]
        if len(sample) >= 4:
            break
    return sample


def apply_edits(text: str, els, ids, rnd, indir: Path, log: list) -> tuple:
    base_text = text
    """Return (new_text, changed_spans, unresolved)."""
    spans, unresolved = [], []
    target_names = rnd["target"]
    if isinstance(target_names, (str, int, float)):
        target_names = [target_names]
    targets = []
    for nm in target_names or []:
        e = match_element(nm, els, ids, text)
        if e is None:
            unresolved.append("target:%s" % nm)
        else:
            targets.append(e)
    if rnd.get("region") and not targets:
        reg = as_region(rnd["region"])
        if reg:
            inside = [e for e in els if bbox_of(e.attrs) and
                      intersects(bbox_of(e.attrs), reg) and e.tag.lower() not in ("svg", "g", "defs")]
            targets = sorted(inside, key=lambda e: -e.depth)[:1]

    change = dict(rnd["change"])
    attr_updates, removals, shape, asset = {}, [], None, None
    for k, v in change.items():
        kl = k.lower()
        if kl in ASSET_KEYS:
            asset = v
        elif kl in SHAPE_KEYS:
            shape = v
        elif kl in MATERIAL_KEYS:
            attr_updates["fill"] = "url(#%s)" % str(v).lstrip("#")
            attr_updates.setdefault("data-material", str(v))
        elif kl in STROKE_KEYS:
            attr_updates["stroke"] = v if str(v).lower() == "none" else norm_color(v)
        elif kl in COLOR_KEYS:
            attr_updates["fill"] = norm_color(v)
        elif kl in ("opacity", "fill_opacity", "fillopacity"):
            attr_updates["fill-opacity" if "fill" in kl else "opacity"] = str(v)
        elif kl in ("stroke_width", "strokewidth", "border_width", "linewidth"):
            attr_updates["stroke-width"] = str(v)
        elif kl in ("text", "label"):
            attr_updates["data-label"] = str(v)
        elif kl in ("remove", "unset", "delete"):
            removals = [str(x) for x in (v if isinstance(v, list) else [v])]
        else:
            attr_updates[k] = str(v)

    for e in targets:
        if shape:
            keep = {k: e.attrs[k] for k in ("fill", "stroke", "stroke-width", "opacity",
                                            "fill-opacity", "class")
                    if k in e.attrs}
            keep.update({k: v for k, v in attr_updates.items() if not k.startswith("data-")})
            for k in removals:
                keep.pop(k, None)
            inner = ""
            if base_text is not None and e.children:
                inner = base_text[e.open_end:e.span_end]
            new = shape_replace(e, shape, keep, inner)
            if not new:
                unresolved.append("shape:%s" % shape)
                continue
            spans.append((e.span_start, e.span_end, new))
            log.append(dict(object=e.attrs.get("id") or e.label or e.tag,
                            attribute="shape", old=e.tag, new=str(shape),
                            basis="case instruction", region="target", verified=False))
            continue
        if asset:
            ap = Path(str(asset))
            if not ap.is_absolute():
                ap = (indir / ap)
            if not ap.exists():
                alt = list(indir.rglob(Path(str(asset)).name))
                ap = alt[0] if alt else ap
            if not ap.exists():
                unresolved.append("asset:%s" % asset)
                continue
            new = asset_markup(ap, e)
            spans.append((e.span_start, e.span_end, new))
            log.append(dict(object=e.attrs.get("id") or e.label or e.tag,
                            attribute="asset", old=e.tag, new=str(ap.name),
                            basis="case instruction", region="target", verified=False))
            continue
        if not attr_updates and not removals:
            unresolved.append("change:empty")
            continue
        upd = dict(attr_updates)
        for k in list(upd):
            if k == "stroke-width" and "stroke-width" not in e.attrs:
                samp = sibling_style(els, e, e.tag)
                if "stroke" not in e.attrs and "stroke" in samp:
                    upd.setdefault("stroke", samp["stroke"])
            if k == "stroke" and "stroke-width" not in e.attrs:
                samp = sibling_style(els, e, e.tag)
                if "stroke-width" in samp:
                    upd.setdefault("stroke-width", samp["stroke-width"])
        new_open = set_attrs_in_open(e.raw_open, upd, removals)
        spans.append((e.open_start, e.open_end, new_open))
        for k, v in upd.items():
            log.append(dict(object=e.attrs.get("id") or e.label or e.tag,
                            attribute=k, old=e.attrs.get(k), new=v,
                            basis="case instruction", region="target", verified=False))
    return apply_spans(text, spans), spans, unresolved


def apply_spans(text: str, spans) -> str:
    out = text
    for s, e, new in sorted(spans, key=lambda t: -t[0]):
        out = out[:s] + new + out[e:]
    return out


# --------------------------------------------------------------------------- #
# Verification: independent re-parse of base and output
# --------------------------------------------------------------------------- #
def verify(base_text: str, out_text: str, rnd: dict, protected_idx, log) -> dict:
    b_els, b_ids = parse_svg(base_text)
    o_els, o_ids = parse_svg(out_text)
    checks = {}

    def canvas(els):
        for e in els:
            if e.tag.lower() == "svg":
                return (e.attrs.get("width"), e.attrs.get("height"),
                        e.attrs.get("viewBox"))
        return None

    checks["canvas_unchanged"] = canvas(b_els) == canvas(o_els)
    checks["element_count_unchanged"] = len(b_els) == len(o_els)

    def sig(e):
        return e.key or f"{e.tag}@{e.idx}"

    target_names = rnd["target"] if isinstance(rnd["target"], list) else [rnd["target"]]
    t_idx = set()
    for nm in target_names:
        e = match_element(nm, b_els, b_ids, base_text)
        if e is not None:
            t_idx.add(e.idx)
    if rnd.get("region") and not t_idx:
        reg = as_region(rnd["region"])
        if reg:
            inside = [e for e in b_els if bbox_of(e.attrs) and
                      intersects(bbox_of(e.attrs), reg) and
                      e.tag.lower() not in ("svg", "g", "defs")]
            if inside:
                t_idx.add(sorted(inside, key=lambda e: -e.depth)[0].idx)

    changed = []
    if checks["element_count_unchanged"]:
        for i, (a, b) in enumerate(zip(b_els, o_els)):
            if a.raw_open != b.raw_open:
                changed.append(i)
            elif not a.children and base_text[a.open_start:a.span_end] != out_text[b.open_start:b.span_end]:
                changed.append(i)

    # a declared shape swap legitimately changes the target's tag; everything
    # else must keep both its tag and its exact source text.
    structural_ok = True
    if checks["element_count_unchanged"]:
        for i, (a, b) in enumerate(zip(b_els, o_els)):
            if i in t_idx:
                continue
            if a.tag != b.tag or a.raw_open != b.raw_open:
                structural_ok = False
                break
    checks["element_set_unchanged"] = structural_ok
    checks["only_targets_changed"] = set(changed) <= t_idx
    checks["target_changed"] = bool(t_idx) and bool(changed)

    prot_viol = sorted(set(changed) & set(protected_idx))
    checks["protected_untouched"] = not prot_viol
    checks["target_not_protected"] = not (t_idx & set(protected_idx))

    # text nodes must not move
    b_txt = [text_of(base_text, e) for e in b_els if e.tag.lower() == "text"]
    o_txt = [text_of(out_text, e) for e in o_els if e.tag.lower() == "text"]
    checks["text_unchanged"] = b_txt == o_txt

    # requested attributes actually present on the target
    want = {}
    for k, v in (rnd["change"] or {}).items():
        kl = k.lower()
        if kl in COLOR_KEYS:
            want["fill"] = norm_color(v)
        elif kl in STROKE_KEYS:
            want["stroke"] = "none" if str(v).lower() == "none" else norm_color(v)
        elif kl in MATERIAL_KEYS:
            want["fill"] = "url(#%s)" % str(v).lstrip("#")
    landed = True
    for i in t_idx:
        if i >= len(o_els):
            landed = False
            continue
        for k, v in want.items():
            if str(o_els[i].attrs.get(k, "")).lower() != str(v).lower():
                landed = False
    checks["requested_attributes_landed"] = landed if want else True

    return {"checks": checks, "changed_elements": [sig(o_els[i]) for i in changed],
            "protected_violations": [sig(o_els[i]) for i in prot_viol],
            "target_elements": [sig(b_els[i]) for i in sorted(t_idx)],
            "passed": all(checks.values())}


# --------------------------------------------------------------------------- #
# Comparison figure (text output, no raster needed)
# --------------------------------------------------------------------------- #
def comparison_svg(base_text: str, out_text: str, title: str) -> str:
    def inner(t):
        m = re.search(r"<svg([^>]*)>(.*)</svg>", t, re.S)
        if not m:
            return None, 0, 0
        head, body = m.group(1), m.group(2)
        vb = re.search(r'viewBox\s*=\s*"([^"]+)"', head)
        if vb:
            nums = [float(n) for n in re.split(r"[\s,]+", vb.group(1).strip()) if n]
            if len(nums) == 4:
                return body, nums[2], nums[3]
        w = re.search(r'width\s*=\s*"([\d.]+)', head)
        h = re.search(r'height\s*=\s*"([\d.]+)', head)
        return body, float(w.group(1)) if w else 800.0, float(h.group(1)) if h else 600.0

    b_body, bw, bh = inner(base_text)
    o_body, ow, oh = inner(out_text)
    if b_body is None or o_body is None:
        return ""
    w = max(bw, ow)
    gap = 40.0
    total_w = w * 2 + gap * 3
    total_h = max(bh, oh) + 80
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<svg xmlns="http://www.w3.org/2000/svg" '
             'xmlns:xlink="http://www.w3.org/1999/xlink" width="%g" height="%g" '
             'viewBox="0 0 %g %g">' % (total_w, total_h, total_w, total_h),
             '<rect width="100%" height="100%" fill="#FFFFFF"/>',
             '<text x="%g" y="26" font-family="DejaVu Sans" font-size="16" '
             'text-anchor="middle">BEFORE</text>' % (gap + bw / 2),
             '<text x="%g" y="26" font-family="DejaVu Sans" font-size="16" '
             'text-anchor="middle">AFTER</text>' % (gap * 2 + bw + ow / 2),
             '<text x="%g" y="%g" font-family="DejaVu Sans" font-size="11" '
             'fill="#666666" text-anchor="middle">%s</text>'
             % (total_w / 2, total_h - 12, escape(title)),
             '<g transform="translate(%g,50)">%s</g>' % (gap, b_body),
             '<g transform="translate(%g,50)">%s</g>' % (gap * 2 + bw, o_body),
             '</svg>']
    return "".join(parts)


# --------------------------------------------------------------------------- #
# Ledger
# --------------------------------------------------------------------------- #
def load_ledger(path: Path) -> dict:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {"schema": "version-ledger/v1", "versions": []}


def contract_file(contract: dict, keys, default):
    """Filename from a string or from {type, value}. Never a directory."""
    raw = None
    for k in keys:
        if k in contract and contract[k] not in (None, ""):
            raw = contract[k]
            break
    if isinstance(raw, dict):
        raw = raw.get("value") or raw.get("path") or raw.get("file")
    if not isinstance(raw, str) or not raw.strip():
        return default
    name = Path(raw.strip()).name
    return name or default


def resolve_base(ref, indir: Path, work: Path, ledger: dict, fig_path: Path):
    """Return (path, version_id, reason-if-blocked)."""
    versions = ledger.get("versions", [])
    if ref is None:
        if versions:
            last = versions[-1]
            return work / last["output_file"], last["version"], None
        if fig_path and fig_path.exists():
            return fig_path, "v0", None
        return None, None, "blocked: no base declared and no prior version"
    s = str(ref).strip()
    for v in versions:
        if s in (v["version"], v.get("round"), str(v.get("round"))):
            p = work / v["output_file"]
            if p.exists():
                return p, v["version"], None
            return None, None, "blocked: ledger names %s but %s is missing" % (s, p)
    cand = []
    for p in list(indir.rglob("*")) + list(work.glob("*")):
        if p.is_file() and p.suffix.lower() in (".svg", ".png", ".jpg", ".jpeg"):
            if p.stem.lower() == s.lower() or p.name.lower() == s.lower():
                cand.append(p)
    if len(cand) == 1:
        return cand[0], s, None
    if len(cand) > 1:
        return None, None, ("blocked: base %r is ambiguous: %s"
                            % (s, ", ".join(str(c) for c in cand)))
    if fig_path and fig_path.exists() and s.lower() in ("v0", "initial", "original",
                                                        "base", "0", "round0"):
        return fig_path, "v0", None
    return None, None, "blocked: base %r not found (candidates: %s)" % (
        s, ", ".join(str(c.name) for c in cand) or "none")


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=str(IN_DEFAULT))
    ap.add_argument("--output", default=str(OUT_DEFAULT))
    ap.add_argument("--work", default=None)
    ap.add_argument("--no-compare", action="store_true")
    args = ap.parse_args()

    indir = Path(args.input)
    outdir = Path(args.output)
    work = Path(args.work) if args.work else indir / "_work"
    outdir.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)

    case = load_case(indir)
    case_id = pick(case, ["case_id", "caseId", "id"], "unknown")
    contract = pick(case, ["output_contract", "outputContract"], {}) or {}
    fig_rel, fig_id = figure_of(case)
    fig_path = None
    if fig_rel:
        p = Path(str(fig_rel))
        fig_path = p if p.is_absolute() else (indir / p)
        if not fig_path.exists():
            alt = list(indir.rglob(Path(str(fig_rel)).name))
            fig_path = alt[0] if alt else fig_path

    ledger_path = work / "version_ledger.json"
    ledger = load_ledger(ledger_path)
    rounds = rounds_of(case)

    exceptions, uncertainty, round_reports, edit_log = [], [], [], []
    out_text = None
    base_text = None
    status = "success"
    version = None
    produced = None

    done = {str(v.get("round")) for v in ledger.get("versions", [])}
    pending = [r for r in rounds if str(norm_round(r, case, 0)["round"]) not in done] or rounds[-1:]

    for i, raw in enumerate(pending):
        rnd = norm_round(raw, case, i)
        base_path, base_ver, why = resolve_base(rnd["base"], indir, work, ledger, fig_path)
        if base_path is None or not base_path.exists():
            status = "blocked"
            exceptions.append(why or "blocked: base unresolved")
            rasters = sorted(
                p.name for p in indir.rglob("*")
                if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg"))
            if rasters:
                exceptions.append("raster_candidates_not_selected:%s" % ",".join(rasters))
            if (indir / "versions.json").is_file():
                exceptions.append("versions_json_present")
            break
        if base_path.suffix.lower() != ".svg":
            status = "partial"
            exceptions.append("raster_base_unsupported_for_text_patch:%s" % base_path.name)
            break
        base_text = base_path.read_text(encoding="utf-8", errors="replace")
        els, ids = parse_svg(base_text)

        prot_idx, missing = resolve_mask(rnd["protected"], els, ids, base_text)
        if missing:
            uncertainty.append("protected_not_found:%s" % ",".join(missing))
        tnames = rnd["target"] if isinstance(rnd["target"], list) else [rnd["target"]]
        if not any(n is not None for n in tnames) and not rnd.get("region"):
            status = "blocked"
            exceptions.append("blocked: round %s declares no target" % rnd["round"])
            break
        rlog = []
        new_text, spans, unresolved = apply_edits(base_text, els, ids, rnd, indir, rlog)
        if unresolved:
            exceptions.extend(unresolved)
            status = "partial"
            break
        t_idx = set()
        for nm in tnames:
            e = match_element(nm, els, ids, base_text)
            if e is not None:
                t_idx.add(e.idx)
        if t_idx & prot_idx:
            status = "blocked"
            exceptions.append("blocked: target is inside the protected set")
            break

        vr = verify(base_text, new_text, rnd, prot_idx, rlog)
        for entry in rlog:
            entry["verified"] = bool(vr["passed"])
            edit_log.append(dict(entry, round=rnd["round"]))
        if not vr["passed"]:
            status = "partial"
            exceptions.append("verify_failed:%s" % ",".join(
                k for k, v in vr["checks"].items() if not v))

        version = "v%s" % (len(ledger["versions"]) + 1)
        produced = work / ("%s.svg" % version)
        produced.write_text(new_text, encoding="utf-8")
        ledger["versions"].append({
            "version": version,
            "round": rnd["round"],
            "parent": base_ver,
            "base_file": base_path.name,
            "base_sha256": sha(base_path),
            "edits": [{"object": e["object"], "attribute": e["attribute"],
                       "old": e["old"], "new": e["new"]} for e in rlog],
            "protected": sorted(str(x) for x in (rnd["protected"] or [])),
            "protected_elements": sorted(
                (els[i].key or els[i].tag) for i in prot_idx if i < len(els)),
            "changed_spans": len(spans),
            "output_file": produced.name,
            "output_sha256": sha(produced),
            "confirmed": bool(vr["passed"]),
        })
        round_reports.append({"round": rnd["round"], "base": base_ver,
                              "version": version, "verified": vr["passed"],
                              "changed": vr["changed_elements"],
                              "protected": len(prot_idx)})
        out_text = new_text
        break  # one round per call; the ledger carries which rounds remain

    if out_text is None:
        out_text = base_text or ""

    fig_name = contract_file(contract, ("figure", "figure_file"), "edited.svg")
    if fig_name.lower().endswith(".svg"):
        (outdir / fig_name).write_text(out_text, encoding="utf-8")
    elif not (outdir / fig_name).is_file():
        uncertainty.append("figure_not_written:%s" % fig_name)

    cmp_name = contract_file(contract, ("comparison", "comparison_file"), "comparison.svg")
    cmp_ok = False
    if base_text and out_text and not args.no_compare:
        rid = norm_round(rounds[0], case, 0)["round"] if len(rounds) == 1 else \
            norm_round(pending[0], case, 0)["round"]
        if not isinstance(rid, (int, float, str)):
            rid = len(ledger["versions"])
        cv = comparison_svg(base_text, out_text, "round %s -> %s" % (rid, version))
        if cv and cmp_name.lower().endswith(".svg"):
            (outdir / cmp_name).write_text(cv, encoding="utf-8")
            cmp_ok = True
        elif cv:
            uncertainty.append("comparison_not_written:%s" % cmp_name)

    (outdir / "edit_log.json").write_text(json.dumps({
        "case_id": case_id,
        "edits": edit_log,
        "count": len(edit_log),
        "verified": all(e.get("verified") for e in edit_log) if edit_log else False,
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    ledger_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    (outdir / "version_ledger.json").write_text(
        json.dumps(ledger, ensure_ascii=False, indent=1), encoding="utf-8")

    prefilled = {}
    for k, v in contract.items():
        if k in ("case_id", "caseId"):
            prefilled[k] = case_id
        elif isinstance(v, dict):
            val = v.get("value") or v.get("path") or v.get("file")
            prefilled[k] = val if isinstance(val, str) and val else None
            if prefilled[k] is None:
                uncertainty.append("contract_field_without_value:%s" % k)
        elif str(v) == "" or v is None:
            prefilled[k] = None
            uncertainty.append("contract_field_without_value:%s" % k)
        else:
            prefilled[k] = v
    prefilled.setdefault("case_id", case_id)
    for k, name in (("figure", fig_name), ("edit_log", "edit_log.json"),
                    ("version_ledger", "version_ledger.json")):
        prefilled.setdefault(k, name)
    if cmp_ok:
        prefilled.setdefault("comparison", cmp_name)

    result = {
        "case_id": case_id,
        "status": status,
        "version": version,
        "artifacts": {
            "figure": fig_name if (outdir / fig_name).is_file() else None,
            "edit_log": "edit_log.json",
            "version_ledger": "version_ledger.json",
            "comparison": cmp_name if cmp_ok else None,
        },
        "output_contract": prefilled,
        "rounds": round_reports,
        "edit_count": len(edit_log),
        "exceptions": exceptions,
        "uncertainty": uncertainty,
        "limits": [
            "text-group and bilingual typesetting are out of scope by the task boundary",
            "raster base: no vectorisation, no text recovery",
        ],
    }
    vp = indir / "versions.json"
    if vp.is_file():
        try:
            result["versions"] = json.loads(vp.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            result["uncertainty"].append("versions_json_unreadable")
    (outdir / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"status": status, "version": version,
                      "edits": len(edit_log), "exceptions": exceptions},
                     ensure_ascii=False))
    return 0 if status in ("success", "partial") else 2


if __name__ == "__main__":
    sys.exit(main())

