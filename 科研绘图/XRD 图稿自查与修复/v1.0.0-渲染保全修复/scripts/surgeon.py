#!/usr/bin/env python3
"""Byte-range surgery with before/after preservation proofs.

Change orders are applied as exact byte splices, rightmost first. The
preservation proof re-inventories the repaired document and requires:
  * identical element count and order;
  * every non-targeted element byte-identical;
  * every targeted element changed ONLY in the field the order names
    (character content, or the named attribute(s)) — all other attributes,
    geometry strings and transforms byte-identical.
Curve points/d are never an editable field. A line-level diff is extracted
for reconciliation against the change orders.
"""
from __future__ import annotations

import difflib
import hashlib
import re

from inventory import Inventory


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else str(b).encode("utf-8")).hexdigest()


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def manifest(inv):
    return {"file_sha256": sha(inv.text),
            "elements": {e["key"]: sha(e["raw"]) for e in inv.elements},
            "curve_geometry": {e["key"]: sha(e["geom_raw"]) for e in inv.by_role("curve")},
            "element_count": len(inv.elements)}


def apply_orders(text, orders):
    applied = []
    # group by span so multiple edits on one element splice once (length-safe)
    groups = {}
    for o in orders:
        groups.setdefault(tuple(o["span"]), []).append(o)
    for span in sorted(groups, key=lambda s: s[0], reverse=True):
        s, e = span
        raw = text[s:e]
        group_ok = True
        for o in groups[span]:
            edit = o["edit"]
            ok, new_raw = True, raw
            if edit["kind"] == "text":
                gt, lt = raw.index(">") + 1, raw.rindex("</")
                new_raw = raw[:gt] + esc(edit["new_inner"]) + raw[lt:]
            elif edit["kind"] == "attr":
                new_raw, n = re.subn(r'(\b%s\s*=\s*")[^"]*(")' % re.escape(edit["attr"]),
                                     lambda m: m.group(1) + edit["new"] + m.group(2), raw, count=1)
                ok = n > 0
            elif edit["kind"] == "attr_pair":
                for attr, new in edit["pairs"]:
                    new_raw, n = re.subn(r'(\b%s\s*=\s*")[^"]*(")' % re.escape(attr),
                                         lambda m, new=new: m.group(1) + new + m.group(2), new_raw, count=1)
                    ok = ok and n > 0
            else:
                ok = False
            if ok:
                raw = new_raw
                applied.append(dict(o, applied=True))
            else:
                group_ok = False
                applied.append(dict(o, applied=False,
                                    reject_reason="edit target not found in element raw"))
        text = text[:s] + raw + text[e:]
    return text, applied


def _attrs_of(raw):
    head = raw.split(">")[0] + ">"
    return dict(re.findall(r'([\w:-]+)\s*=\s*"([^"]*)"', head))


def _content_of(raw):
    if not raw.startswith("<text"):
        return None
    return re.sub(r"<[^>]+>", "", raw[raw.index(">") + 1: raw.rindex("</")])


def preservation_proof(inv_before, text_after, applied):
    inv_after = Inventory(text_after)
    violations = []
    if len(inv_before.elements) != len(inv_after.elements):
        violations.append("element count changed")
        return {"violations": violations, "curve_geometry_identical": False,
                "elements_checked": 0, "targeted": []}
    targeted = {}
    for o in applied:
        if o.get("applied"):
            targeted.setdefault(o["element_key"], []).append(o)
    checked = 0
    for b, a in zip(inv_before.elements, inv_after.elements):
        checked += 1
        if b["key"] != a["key"]:
            violations.append(f"element identity/order changed: {b['key']} -> {a['key']}")
            continue
        if b["raw"] == a["raw"]:
            continue
        og = targeted.get(b["key"])
        if not og:
            violations.append(f"{b['key']}: bytes changed without a change order")
            continue
        ab, aa = _attrs_of(b["raw"]), _attrs_of(a["raw"])
        cb, ca = _content_of(b["raw"]), _content_of(a["raw"])
        want_text = any(o["edit"]["kind"] == "text" for o in og)
        want_attrs = set()
        for o in og:
            if o["edit"]["kind"] == "attr":
                want_attrs.add(o["edit"]["attr"])
            elif o["edit"]["kind"] == "attr_pair":
                want_attrs.update(p[0] for p in o["edit"]["pairs"])
        if want_text and cb == ca:
            violations.append(f"{b['key']}: text edit did not change content")
        if not want_text and cb != ca:
            violations.append(f"{b['key']}: content changed without a text order")
        diff = {k for k in set(ab) | set(aa) if ab.get(k) != aa.get(k)}
        if diff != want_attrs:
            violations.append(f"{b['key']}: attribute diff {sorted(diff)} != {sorted(want_attrs)}")
    curve_ok = all(sha(b["geom_raw"]) == sha(a["geom_raw"])
                   for b, a in zip(inv_before.by_role("curve"), inv_after.by_role("curve")))
    if not curve_ok:
        violations.append("curve geometry changed")
    return {"violations": violations, "curve_geometry_identical": curve_ok,
            "elements_checked": checked, "targeted": sorted(targeted)}


def diff_hunks(before_text, after_text):
    bl, al = before_text.splitlines(), after_text.splitlines()
    sm = difflib.SequenceMatcher(a=bl, b=al, autojunk=False)
    hunks = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        hunks.append({"op": tag, "before_lines": bl[i1:i2], "after_lines": al[j1:j2],
                      "before_range": [i1 + 1, i2], "after_range": [j1 + 1, j2]})
    return hunks
