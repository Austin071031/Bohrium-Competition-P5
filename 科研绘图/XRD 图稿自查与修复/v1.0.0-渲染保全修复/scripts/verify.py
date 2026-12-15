#!/usr/bin/env python3
"""Role-wise verification of the inventoried figure against data.json.

Found -> expected direction: every classified element is checked against
the data record that governs its role. Confirmed differences become change
orders (with byte span + exact edit); uncertain cases become reported-only
entries. Curve point data is verified as a fidelity metric and NEVER edited.

The data reader is a breadth-first alias search: it finds the first node
matching each concept anywhere in the JSON tree, so renamed schemas work.
"""
from __future__ import annotations

import json
import re
from collections import deque
from pathlib import Path

PDF_NUM = re.compile(r"\d{2}-\d{3,4}-\d{4}")

SAMPLE_LIST = ["samples", "sample_list", "specimens", "curves", "patterns", "series"]
CARD_LIST = ["standard_cards", "cards", "pdf_cards", "reference_cards", "standards", "references"]
NAME = ["name", "sample", "sample_name", "label", "title", "id"]
COLOR = ["color", "colour", "line_color", "stroke", "curve_color"]
ANGLE = ["two_theta", "2theta", "2θ", "tth", "position", "angle", "x", "pos"]
HKL = ["hkl", "miller", "miller_index", "plane", "index"]
INTEN = ["intensity", "i", "rel_intensity", "relative_intensity", "height", "y", "value"]
PEAKS = ["peaks", "peak_list", "reflections", "labels"]
CARDNO = ["pdf_number", "pdf", "card", "card_number", "pdf_id", "pdf_card", "jcpds", "icdd", "number"]
LINES = ["lines", "peaks", "sticks", "reflections", "data"]
TICKS = ["x_ticks", "xticks", "ticks", "x_tick_values"]
XLABEL = ["x_label", "xlabel", "x_title"]
YLABEL = ["y_label", "ylabel", "y_title"]
CASEID = ["case_id", "caseid", "id", "task_id"]
CONTRACT = ["output_contract", "outputcontract", "contract"]


def norm(s):
    return re.sub(r"\s+", " ", str(s).strip().lower())


def norm_hkl(s):
    return re.sub(r"[()\[\]{}\s]", "", str(s).strip().lower())


def norm_color(s):
    s = str(s).strip().lower()
    m = re.fullmatch(r"#([0-9a-f]{3})", s)
    if m:
        return "#" + "".join(c * 2 for c in m.group(1))
    m = re.fullmatch(r"rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", s)
    if m:
        return "#%02x%02x%02x" % tuple(int(g) for g in m.groups())
    if re.fullmatch(r"#[0-9a-f]{6}", s):
        return s
    return {"red": "#ff0000", "blue": "#0000ff", "green": "#008000", "black": "#000000",
            "orange": "#ffa500", "gray": "#808080", "grey": "#808080", "white": "#ffffff",
            "yellow": "#ffff00", "purple": "#800080", "cyan": "#00ffff"}.get(s, s)


def fnum(v):
    try:
        return float(str(v).strip().rstrip("°"))
    except Exception:
        return None


def bfs_find(root, keys):
    """First (value, keypath) whose key matches, breadth-first."""
    q = deque([(root, [])])
    while q:
        node, path = q.popleft()
        if isinstance(node, dict):
            for k, v in node.items():
                if k.lower() in keys:
                    return v, path + [k]
            for k, v in node.items():
                if isinstance(v, (dict, list)):
                    q.append((v, path + [k]))
        elif isinstance(node, list):
            for i, v in enumerate(node):
                if isinstance(v, (dict, list)):
                    q.append((v, path + [i]))
    return None, None


def first_key(node, keys):
    for k in node:
        if k.lower() in keys:
            return node[k], k
    return None, None


def read_points(node):
    if isinstance(node, list) and node and isinstance(node[0], (list, tuple)):
        pts = [[fnum(p[0]), fnum(p[1])] for p in node]
        return pts if all(p[0] is not None and p[1] is not None for p in pts) else None
    if isinstance(node, dict):
        xk = next((k for k in node if k.lower() in {"x", "two_theta", "2theta", "tth", "angle", "position"}), None)
        yk = next((k for k in node if k.lower() in {"y", "intensity", "i", "counts"}), None)
        if xk and yk and isinstance(node[xk], list) and isinstance(node[yk], list):
            n = min(len(node[xk]), len(node[yk]))
            pts = [[fnum(node[xk][i]), fnum(node[yk][i])] for i in range(n)]
            return pts if all(p[0] is not None and p[1] is not None for p in pts) else None
        for alias in ("points", "pattern", "data", "curve", "xy", "profile"):
            if alias in node:
                got = read_points(node[alias])
                if got:
                    return got
    return None


def read_peaks(node):
    out = []
    if not isinstance(node, list):
        return out
    for i, pk in enumerate(node):
        if not isinstance(pk, dict):
            continue
        ang = next((fnum(pk[k]) for k in pk if k.lower() in ANGLE and fnum(pk[k]) is not None), None)
        if ang is None:
            continue
        hkl = next((str(pk[k]) for k in pk if k.lower() in HKL and isinstance(pk[k], (str, int))), None)
        inten = next((fnum(pk[k]) for k in pk if k.lower() in INTEN and fnum(pk[k]) is not None), None)
        out.append({"two_theta": ang, "hkl": hkl, "intensity": inten, "idx": i})
    return out


def read_data(pkg_dir):
    p = Path(pkg_dir) / "data.json"
    if not p.is_file():
        return None, "data.json missing"
    try:
        root = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        return None, f"data.json unparseable: {exc}"
    model = {"samples": [], "cards": [], "ticks": None, "x_label": None, "y_label": None,
             "case_id": None, "output_contract": None, "warnings": []}
    cid, _ = first_key(root, CASEID) if isinstance(root, dict) else (None, None)
    model["case_id"] = str(cid) if cid is not None else Path(pkg_dir).name
    if cid is None:
        model["warnings"].append("no case id in data.json; used package directory name")
    oc, _ = first_key(root, CONTRACT) if isinstance(root, dict) else (None, None)
    model["output_contract"] = oc

    slist, spath = bfs_find(root, SAMPLE_LIST)
    if isinstance(slist, list):
        for i, s in enumerate(slist):
            if not isinstance(s, dict):
                continue
            name, nk = first_key(s, NAME)
            if name is None:
                continue
            color, _ = first_key(s, COLOR)
            pts = read_points(s)
            pk_node, _ = first_key(s, PEAKS)
            model["samples"].append({
                "name": str(name), "color": norm_color(color) if color else None,
                "points": pts, "peaks": read_peaks(pk_node) if pk_node else [],
                "ref": f"sample[{i}] ({'/'.join(map(str, spath + [i]))})"})
    clist, cpath = bfs_find(root, CARD_LIST)
    if isinstance(clist, list):
        for i, c in enumerate(clist):
            if not isinstance(c, dict):
                continue
            num, nk = first_key(c, CARDNO)
            if num is None:
                continue
            phase, _ = first_key(c, ["phase", "material", "name", "compound"])
            ln_node, _ = first_key(c, LINES)
            model["cards"].append({"pdf_number": str(num), "phase": str(phase) if phase else None,
                                   "lines": read_peaks(ln_node) if ln_node else [],
                                   "ref": f"card[{i}] ({'/'.join(map(str, cpath + [i]))})",
                                   "number_key": nk})
    tk, _ = bfs_find(root, TICKS)
    if isinstance(tk, list):
        vals = [fnum(v) for v in tk]
        if vals and all(v is not None for v in vals):
            model["ticks"] = vals
    xl, _ = bfs_find(root, XLABEL)
    yl, _ = bfs_find(root, YLABEL)
    model["x_label"] = str(xl) if isinstance(xl, str) else None
    model["y_label"] = str(yl) if isinstance(yl, str) else None
    if not model["samples"]:
        model["warnings"].append("no sample records recognised in data.json")
    return model, None


def resample(pts, n=200):
    if not pts or len(pts) < 2:
        return [], []
    x0, x1 = pts[0][0], pts[-1][0]
    if x1 <= x0:
        return [], []
    xs, ys, j = [], [], 0
    for i in range(n):
        x = x0 + (x1 - x0) * i / (n - 1)
        while j < len(pts) - 2 and pts[j + 1][0] < x:
            j += 1
        xa, ya = pts[j]
        xb, yb = pts[j + 1]
        y = ya if xb == xa else ya + (yb - ya) * (x - xa) / (xb - xa)
        xs.append(x)
        ys.append(y)
    return xs, ys


def corr(xs, ys):
    n = len(xs)
    if n < 10:
        return 0.0
    mx, my = sum(xs) / n, sum(ys) / n
    sx = sum((x - mx) ** 2 for x in xs) ** 0.5
    sy = sum((y - my) ** 2 for y in ys) ** 0.5
    if sx == 0 or sy == 0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def bind_curves(inv, model):
    """curve <-> sample by resampled pattern correlation in theta space."""
    binds = {}
    used = set()
    for si, s in enumerate(model["samples"]):
        if not s["points"]:
            continue
        best = None
        for c in inv.by_role("curve"):
            if c["key"] in used or len(c["points"]) < 20:
                continue
            p = inv.panel_of(c)
            if not p or not p.get("map"):
                continue
            cx = [x for x, _ in c["points"]]
            t0 = inv.to_theta(p, min(cx))
            t1 = inv.to_theta(p, max(cx))
            if t0 is None or t1 is None or t1 <= t0:
                continue
            data_pts = [pt for pt in s["points"] if t0 <= pt[0] <= t1]
            curve_pts = [(inv.to_theta(p, x), -y) for x, y in c["points"]]
            curve_pts = [(t, y) for t, y in curve_pts if t is not None and t0 <= t <= t1]
            if len(data_pts) < 20 or len(curve_pts) < 20:
                continue
            _, dy = resample(data_pts)
            _, cy = resample(curve_pts)
            m = min(len(dy), len(cy))
            r = corr(dy[:m], cy[:m])
            if best is None or r > best[1]:
                best = (c, r, p)
        if best and best[1] > 0.80:
            used.add(best[0]["key"])
            binds[si] = {"curve": best[0], "r": best[1], "panel": best[2]}
    return binds


def verify(inv, model):
    """Return (orders, reported, metrics). Orders are the only edit plan."""
    orders, reported = [], []
    binds = bind_curves(inv, model)
    metrics = {"curves_bound": len(binds), "samples": len(model["samples"]),
               "curve_fidelity": []}
    panels_ok = [p for p in inv.panels if p.get("map")]

    def order(el, category, found, expected, edit, ref, note=None):
        o = {"order_id": f"C{len(orders) + 1:02d}", "element_key": el["key"],
             "element_id": el["id"], "tag": el["tag"], "role": el["role"],
             "span": list(el["span"]), "category": category,
             "found": found, "expected": expected, "data_ref": ref, "edit": edit}
        if note:
            o["note"] = note
        orders.append(o)

    def report(el, category, found, expected, why, ref=None):
        reported.append({"element_key": el["key"] if el else None,
                         "element_id": el["id"] if el else None,
                         "category": category, "found": found, "expected": expected,
                         "status": why, "data_ref": ref})

    # curve fidelity metric (read-only proof; never an edit)
    for si, b in binds.items():
        s, c, p = model["samples"][si], b["curve"], b["panel"]
        cx = [x for x, _ in c["points"]]
        t0, t1 = inv.to_theta(p, min(cx)), inv.to_theta(p, max(cx))
        data_pts = [pt for pt in s["points"] if t0 <= pt[0] <= t1]
        curve_pts = [(inv.to_theta(p, x), -y) for x, y in c["points"]]
        curve_pts = [(t, y) for t, y in curve_pts if t is not None and t0 <= t <= t1]
        if len(data_pts) < 20 or len(curve_pts) < 20:
            continue
        _, dy = resample(data_pts)
        _, cy = resample(curve_pts)
        m = min(len(dy), len(cy))
        dy, cy = dy[:m], cy[:m]
        md, mc = sum(dy) / m, sum(cy) / m
        den = sum((v - md) ** 2 for v in dy)
        a = sum((v - md) * (w - mc) for v, w in zip(dy, cy)) / den if den else 0.0
        bb = mc - a * md
        resid = max(abs(w - (a * v + bb)) for v, w in zip(dy, cy)) if a else None
        metrics["curve_fidelity"].append({
            "sample": s["name"], "curve": c["key"], "pearson_r": round(b["r"], 5),
            "affine_max_residual_px": round(resid, 3) if resid is not None else None,
            "points_editable": False})

    # sample name labels
    for si, s in enumerate(model["samples"]):
        b = binds.get(si)
        if not b:
            report(None, "sample_name", None, s["name"], "curve not bound; cannot locate label", s["ref"])
            continue
        c = b["curve"]
        ex, ey = max(c["points"], key=lambda pt: pt[0])
        cands = [t for t in inv.by_role("sample_label")
                 if ex - 150 <= t["x"] <= ex + 40 and abs(t["y"] - ey) <= 55]
        if not cands:
            report(None, "sample_name", None, s["name"], "missing", s["ref"])
            continue
        t = min(cands, key=lambda t: abs(t["x"] - ex) + abs(t["y"] - ey))
        if norm(t["content"]) == norm(s["name"]):
            continue
        order(t, "sample_name", t["content"], s["name"],
              {"kind": "text", "new_inner": s["name"]}, s["ref"],
              note="label reads another sample's name" if any(
                  norm(t["content"]) == norm(o["name"]) for o in model["samples"] if o is not s) else None)

    # peak labels (nearest expected peak, y-anchored to the sample's own curve,
    # globally unique assignment so stacked-panel samples never steal labels)
    global_assigned = set()
    for si, s in enumerate(model["samples"]):
        b = binds.get(si)
        if not b:
            continue
        c, p = b["curve"], b["panel"]
        if not p.get("map"):
            continue
        peaks = [pk for pk in s["peaks"] if pk["hkl"] or pk["intensity"] is not None]
        pairs = []
        for t in inv.by_role("peak_label"):
            if inv.panel_of(t) is not p or t["key"] in global_assigned:
                continue
            for pk in peaks:
                xp = inv.to_px(p, pk["two_theta"])
                dx = abs(t["x"] - xp)
                if dx > 14:
                    continue
                apex_pts = [pt for pt in c["points"] if abs(pt[0] - xp) <= 12]
                if apex_pts:
                    apex_y = min(y for _, y in apex_pts)
                    if not (apex_y - 70 <= t["y"] <= apex_y + 6):
                        continue
                pairs.append((dx, t, pk))
        pairs.sort(key=lambda pr: pr[0])
        used_t, used_pk, assign = set(), set(), {}
        for dx, t, pk in pairs:
            if t["key"] in used_t or pk["idx"] in used_pk:
                continue
            used_t.add(t["key"])
            used_pk.add(pk["idx"])
            assign[t["key"]] = pk
            global_assigned.add(t["key"])
        for t in inv.by_role("peak_label"):
            if inv.panel_of(t) is not p or t["key"] not in assign:
                continue
            pk = assign[t["key"]]
            found = t["content"].strip()
            fv = fnum(found)
            if pk["hkl"] and norm_hkl(found) == norm_hkl(pk["hkl"]):
                continue
            if fv is not None and abs(fv - pk["two_theta"]) <= 0.15:
                continue
            if fv is not None:
                dec = len(found.split(".")[1]) if "." in found else 0
                expected = f"{pk['two_theta']:.{dec}f}"
            else:
                expected = pk["hkl"] or f"{pk['two_theta']:.1f}"
            order(t, "peak_label", found, expected,
                  {"kind": "text", "new_inner": expected},
                  f"{s['ref']} peaks[{pk['idx']}]")

    # legend rows: text anchors identity, swatch colour checked against it
    for t in inv.by_role("legend_text"):
        si = next((i for i, s in enumerate(model["samples"]) if norm(s["name"]) == norm(t["content"])), None)
        if si is None:
            report(t, "legend_text", t["content"], None, "ambiguous: matches no sample name")
            continue
        s = model["samples"][si]
        sw = t.get("swatch")
        if sw is None:
            report(t, "legend_color", None, s["color"], "ambiguous: no swatch found")
            continue
        b = binds.get(si)
        curve_color = norm_color(b["curve"]["stroke"]) if b else None
        expected = s["color"] or curve_color
        if expected is None:
            report(sw, "legend_color", sw.get("stroke") or sw.get("fill"), None,
                   "ambiguous: no colour ground truth", s["ref"])
            continue
        found = norm_color(sw["stroke"] if sw["tag"] == "line" else sw["fill"])
        if found == expected:
            continue
        attr = "stroke" if sw["tag"] == "line" else "fill"
        order(sw, "legend_color", found, expected,
              {"kind": "attr", "attr": attr, "new": expected}, s["ref"])

    # curve stroke vs declared colour (attribute only)
    for si, s in enumerate(model["samples"]):
        b = binds.get(si)
        if not b or not s["color"]:
            continue
        c = b["curve"]
        if norm_color(c["stroke"]) != s["color"]:
            order(c, "curve_color", norm_color(c["stroke"]), s["color"],
                  {"kind": "attr", "attr": "stroke", "new": s["color"]}, s["ref"],
                  note="stroke attribute only; points never modified")

    # card labels
    card_texts = inv.by_role("card_label")
    used = set()
    for card in model["cards"]:
        target = None
        for t in card_texts:
            if t["key"] in used:
                continue
            m = PDF_NUM.search(t["content"])
            if m and m.group(0) == card["pdf_number"]:
                target = t
                break
        if target is None:
            for t in card_texts:
                if t["key"] in used:
                    continue
                m = PDF_NUM.search(t["content"])
                if m and len(m.group(0)) == len(card["pdf_number"]) and \
                        sum(a == b for a, b in zip(m.group(0), card["pdf_number"])) >= len(card["pdf_number"]) - 3:
                    target = t
                    break
        if target is None:
            target = next((t for t in card_texts if t["key"] not in used), None)
        if target is None:
            report(None, "pdf_card_number", None, card["pdf_number"], "missing", card["ref"])
            continue
        used.add(target["key"])
        m = PDF_NUM.search(target["content"])
        found = m.group(0) if m else None
        if found != card["pdf_number"]:
            new = (target["content"][:m.start()] + card["pdf_number"] + target["content"][m.end():]) if m \
                else f"PDF#{card['pdf_number']}" + (f" ({card['phase']})" if card["phase"] else "")
            order(target, "pdf_card_number", found, card["pdf_number"],
                  {"kind": "text", "new_inner": new}, card["ref"])
        if card["phase"]:
            pm = re.search(r"\(([^)]*)\)", target["content"])
            if pm and norm(pm.group(1)) != norm(card["phase"]):
                new = target["content"][:pm.start(1)] + card["phase"] + target["content"][pm.end(1):]
                order(target, "card_phase", pm.group(1), card["phase"],
                      {"kind": "text", "new_inner": new}, card["ref"])

    # card stick positions (gated)
    for p in panels_ok:
        for card in model["cards"]:
            for ln in card["lines"]:
                xp = inv.to_px(p, ln["two_theta"])
                near = [s for s in p["sticks"] if abs(s["x1"] - xp) <= 25]
                if not near:
                    continue
                st = min(near, key=lambda s: abs(s["x1"] - xp))
                dev = abs((inv.to_theta(p, st["x1"]) or 0) - ln["two_theta"])
                if dev <= 0.3:
                    continue
                if p["map"]["residual"] < 0.5 and dev > 0.5:
                    order(st, "stick_position", round(inv.to_theta(p, st["x1"]) or 0, 3), ln["two_theta"],
                          {"kind": "attr_pair", "pairs": [["x1", f"{xp:.2f}"], ["x2", f"{xp:.2f}"]]},
                          f"{card['ref']} line {ln['two_theta']}")
                else:
                    report(st, "stick_position", round(inv.to_theta(p, st["x1"]) or 0, 3), ln["two_theta"],
                           "ambiguous: within calibration uncertainty", card["ref"])

    # axis ticks (robust-calibration outliers are prime suspects)
    if model["ticks"]:
        for p in panels_ok:
            found_vals = p["map"]["values"]
            suspects = list(zip(p["map"]["texts"], found_vals))
            for t in p["map"].get("outliers", []):
                suspects.append((t, fnum(t["content"])))
            for t, v in suspects:
                if v is not None and any(abs(v - e) <= 0.01 for e in model["ticks"]):
                    continue
                near = [e for e in model["ticks"]
                        if abs(inv.to_px(p, e) - t["x"]) <= 12
                        and not any(abs(f - e) <= 0.01 for f in found_vals)]
                if near:
                    e = min(near, key=lambda e: abs(inv.to_px(p, e) - t["x"]))
                    es = str(int(e)) if float(e).is_integer() else str(e)
                    order(t, "axis_tick", t["content"], es,
                          {"kind": "text", "new_inner": es}, "axes.x_ticks")
                else:
                    report(t, "axis_tick", t["content"], None, "ambiguous: no positional pairing", "axes.x_ticks")

    # axis titles
    if model["x_label"]:
        ts = inv.by_role("axis_title_x")
        if ts:
            t = ts[0]
            if norm(t["content"]) != norm(model["x_label"]):
                order(t, "axis_title", t["content"], model["x_label"],
                      {"kind": "text", "new_inner": model["x_label"]}, "axes.x_label")
    if model["y_label"]:
        ts = inv.by_role("axis_title_y")
        if ts:
            t = ts[0]
            if norm(t["content"]) != norm(model["y_label"]):
                order(t, "axis_title", t["content"], model["y_label"],
                      {"kind": "text", "new_inner": model["y_label"]}, "axes.y_label")

    metrics["orders"] = len(orders)
    metrics["reported_only"] = len(reported)
    return orders, reported, metrics
