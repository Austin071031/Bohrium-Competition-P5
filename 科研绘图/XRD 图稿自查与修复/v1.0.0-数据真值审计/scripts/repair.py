#!/usr/bin/env python3
"""Minimal text/attribute splicing with a before/after preservation proof.

Repairs are applied as exact byte-range splices, rightmost first, so every
byte outside a targeted range survives untouched. The preservation manifest
hashes curve geometry, transforms and all non-targeted content before and
after the repair and reports any violation. Curve point data is NEVER a
repair target: only <text> character content and declared style attributes
(stroke/fill) or gated stick x positions can change.
"""
from __future__ import annotations

import hashlib
import re

from svgread import SvgDoc


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def sha(s):
    return hashlib.sha256(str(s).encode("utf-8")).hexdigest()


def manifest(doc):
    """Element-keyed preservation manifest (spans shift, ordinals do not)."""
    man = {"curves": [], "texts": [], "lines": [], "rects": []}
    for i, c in enumerate(doc.curves):
        man["curves"].append({"key": c.get("id") or f"curve#{i}",
                              "geom": sha(c["geom_raw"]), "transform": sha(c["transform"]),
                              "stroke": c["stroke"], "points_n": len(c["points"])})
    for i, t in enumerate(doc.texts):
        man["texts"].append({"key": t.get("id") or f"text#{i}", "content": sha(t["content"]),
                             "x": t["x"], "y": t["y"], "transform": sha(t["transform"]),
                             "fill": t["fill"], "font_size": t["font_size"]})
    for i, ln in enumerate(doc.lines):
        man["lines"].append({"key": ln.get("id") or f"line#{i}",
                             "geom": sha((ln["x1"], ln["y1"], ln["x2"], ln["y2"])),
                             "stroke": ln["stroke"], "stroke_width": ln["stroke_width"]})
    for i, r in enumerate(doc.rects):
        man["rects"].append({"key": r.get("id") or f"rect#{i}",
                             "geom": sha((r["x"], r["y"], r["w"], r["h"])),
                             "fill": r["fill"], "stroke": r["stroke"]})
    return man


def apply_plan(text, plan):
    """Apply splices rightmost-first; return (new_text, applied list)."""
    applied = []
    for fix in sorted(plan, key=lambda f: f["span"][0], reverse=True):
        s, e = fix["span"]
        raw = text[s:e]
        if fix["type"] == "text":
            gt = raw.index(">") + 1
            lt = raw.rindex("</")
            new_raw = raw[:gt] + esc(fix["new_inner"]) + raw[lt:]
        elif fix["type"] == "attr":
            new_raw, n = re.subn(r'(\b%s\s*=\s*")[^"]*(")' % re.escape(fix["attr"]),
                                 lambda m: m.group(1) + fix["new"] + m.group(2),
                                 raw, count=1)
            if n == 0:
                applied.append(dict(fix, applied=False, reason="attribute not found"))
                continue
        elif fix["type"] == "attr_pair":
            new_raw = raw
            ok = True
            for attr, _old, new in fix["pairs"]:
                new_raw, n = re.subn(r'(\b%s\s*=\s*")[^"]*(")' % re.escape(attr),
                                     lambda m, new=new: m.group(1) + new + m.group(2),
                                     new_raw, count=1)
                ok = ok and n > 0
            if not ok:
                applied.append(dict(fix, applied=False, reason="attribute pair not found"))
                continue
        else:
            applied.append(dict(fix, applied=False, reason="unknown fix type"))
            continue
        text = text[:s] + new_raw + text[e:]
        applied.append(dict(fix, applied=True))
    return text, applied


def resolve_targets(doc_before, applied):
    """Map applied fixes to manifest keys via their original byte spans."""
    span_key = {}
    for kind, lst in (("curves", doc_before.curves), ("texts", doc_before.texts),
                      ("lines", doc_before.lines), ("rects", doc_before.rects)):
        for i, el in enumerate(lst):
            span_key[el["span"]] = el.get("id") or f"{kind[:-1] if kind != 'texts' else 'text'}#{i}"
    targeted = {}
    for f in applied:
        if not f.get("applied"):
            continue
        key = span_key.get(tuple(f["span"])) or f.get("element_id")
        tgt = targeted.setdefault(key, {"text": False, "attrs": set()})
        if f["type"] == "text":
            tgt["text"] = True
        elif f["type"] == "attr":
            tgt["attrs"].add(f["attr"])
        elif f["type"] == "attr_pair":
            tgt["attrs"].update(a for a, _, _ in f["pairs"])
    return targeted


def verify_preservation(before, after, applied, doc_before=None):
    """Diff the manifests; only targeted fields of targeted elements may change."""
    if doc_before is not None:
        targeted = resolve_targets(doc_before, applied)
    else:
        targeted = {}
        for f in applied:
            if not f.get("applied"):
                continue
            eid = f.get("element_id")
            tgt = targeted.setdefault(eid, {"text": False, "attrs": set()})
            if f["type"] == "text":
                tgt["text"] = True
            elif f["type"] == "attr":
                tgt["attrs"].add(f["attr"])
            elif f["type"] == "attr_pair":
                tgt["attrs"].update(a for a, _, _ in f["pairs"])
    violations = []
    checked = 0
    for kind in ("curves", "texts", "lines", "rects"):
        b_list, a_list = before[kind], after[kind]
        if len(b_list) != len(a_list):
            violations.append(f"{kind}: element count changed {len(b_list)} -> {len(a_list)}")
            continue
        for b, a in zip(b_list, a_list):
            checked += 1
            if b["key"] != a["key"]:
                violations.append(f"{kind}: element identity changed {b['key']} -> {a['key']}")
                continue
            tgt = targeted.get(b["key"], {"text": False, "attrs": set()})
            for field in b:
                if field == "key":
                    continue
                if b[field] == a[field]:
                    continue
                allowed = False
                if kind == "texts" and field == "content" and tgt["text"]:
                    allowed = True
                if kind == "curves" and field == "stroke" and "stroke" in tgt["attrs"]:
                    allowed = True
                if kind == "lines" and field == "stroke" and "stroke" in tgt["attrs"]:
                    allowed = True
                if kind == "lines" and field == "geom" and {"x1", "x2"} <= tgt["attrs"]:
                    allowed = True
                if kind == "rects" and field == "fill" and "fill" in tgt["attrs"]:
                    allowed = True
                if not allowed:
                    violations.append(f"{kind}:{b['key']}: field '{field}' changed without a targeted fix")
    curve_geom_ok = all(b["geom"] == a["geom"] and b["transform"] == a["transform"]
                        for b, a in zip(before["curves"], after["curves"]))
    return {"elements_checked": checked, "violations": violations,
            "curve_geometry_identical": curve_geom_ok,
            "targeted_elements": sorted(k for k in targeted if k)}
