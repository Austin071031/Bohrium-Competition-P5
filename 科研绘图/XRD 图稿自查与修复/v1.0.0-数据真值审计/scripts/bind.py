#!/usr/bin/env python3
"""Expectation-first binding and adjudication.

For every expectation slot compiled from data.json this module searches the
figure for the element that carries it (expected -> found), binds it with
geometry + content evidence, and adjudicates: ok / mismatch / missing /
ambiguous. Only 'mismatch' verdicts with an unambiguous binding produce a
repair plan; 'ambiguous' and 'missing' are reported, never guessed at.

Nothing here edits the SVG; it emits verdicts and a minimal repair plan.
"""
from __future__ import annotations

import re

from expect import norm_text, norm_hkl, norm_color, as_float

PDF_NUM_RE = re.compile(r"\d{2}-\d{3,4}-\d{4}")
HKL_RE = re.compile(r"^\(?\s*\d\s*\d\s*\d\s*\)?$")


def pearson(xs, ys):
    n = len(xs)
    if n < 3:
        return 0.0
    mx, my = sum(xs) / n, sum(ys) / n
    sx = sum((x - mx) ** 2 for x in xs) ** 0.5
    sy = sum((y - my) ** 2 for y in ys) ** 0.5
    if sx == 0 or sy == 0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def interp(pts, x):
    if x <= pts[0][0]:
        return pts[0][1]
    if x >= pts[-1][0]:
        return pts[-1][1]
    lo, hi = 0, len(pts) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if pts[mid][0] <= x:
            lo = mid
        else:
            hi = mid
    x0, y0 = pts[lo]
    x1, y1 = pts[hi]
    if x1 == x0:
        return y0
    return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def bind_curves(doc, model, panels):
    """Bind each data sample to the curve whose shape matches its pattern."""
    bindings = []
    used = set()
    for si, s in enumerate(model["samples"]):
        if not s["points"] or not panels:
            bindings.append({"sample": si, "curve": None, "panel": None, "corr": None})
            continue
        best = None
        for ci, c in enumerate(doc.curves):
            if ci in used or len(c["points"]) < 10:
                continue
            for pi, p in enumerate(panels):
                if not (p["x_min"] - 30 <= c["points"][0][0] and c["points"][-1][0] <= p["x_max"] + 30):
                    continue
                thetas = [doc.to_theta(p, x) for x, _ in c["points"]]
                if any(t is None for t in thetas):
                    continue
                data_y = [interp(s["points"], t) for t in thetas]
                curve_y = [-y for _, y in c["points"]]
                r = pearson(data_y, curve_y)
                if best is None or r > best["corr"]:
                    best = {"sample": si, "curve": ci, "panel": pi, "corr": r}
        if best and best["corr"] > 0.80:
            used.add(best["curve"])
            bindings.append(best)
        else:
            bindings.append({"sample": si, "curve": None, "panel": None,
                             "corr": best["corr"] if best else None})
    return bindings


def is_swatch_line(ln, doc):
    horiz = abs(ln["y1"] - ln["y2"]) < 1.5
    length = abs(ln["x2"] - ln["x1"])
    return (horiz and 8 <= length <= 70 and ln["stroke_width"] >= 2
            and ln["stroke"] not in ("none", "#000000", "black"))


def legend_rows(doc):
    rows = []
    for ln in doc.lines:
        if not is_swatch_line(ln, doc):
            continue
        txt = None
        for t in doc.texts:
            if (ln["x2"] - 4 <= t["x"] <= ln["x2"] + 110
                    and abs(t["y"] - (ln["y1"] + 4)) <= 12 and t["content"].strip()):
                if txt is None or t["x"] < txt["x"]:
                    txt = t
        if txt is not None:
            rows.append({"swatch": ln, "text": txt, "kind": "line"})
    for r in doc.rects:
        if r["w"] <= 70 and r["h"] <= 20 and r["fill"] not in ("none", "#ffffff", "white"):
            txt = None
            for t in doc.texts:
                if (r["x"] + r["w"] - 4 <= t["x"] <= r["x"] + r["w"] + 110
                        and abs(t["y"] - (r["y"] + r["h"] / 2 + 4)) <= 14 and t["content"].strip()):
                    if txt is None or t["x"] < txt["x"]:
                        txt = t
            if txt is not None:
                rows.append({"swatch": r, "text": txt, "kind": "rect"})
    return rows


def swatch_color(row):
    sw = row["swatch"]
    return norm_color(sw["stroke"] if row["kind"] == "line" else sw["fill"])


def adjudicate(doc, model, panels):
    """Return (verdicts, repair_plan, coverage). Verdicts cite data pointers."""
    verdicts, plan = [], []
    bindings = bind_curves(doc, model, panels)
    curve_by_sample = {b["sample"]: b for b in bindings}
    legend = legend_rows(doc)
    legend_text_spans = {r["text"]["span"] for r in legend}
    tick_text_spans = {t["span"] for p in panels for t in p["texts"]}

    def V(kind, slot, element, found, expected, verdict, evidence, fix=None):
        verdicts.append({"kind": kind, "slot": slot, "element": element,
                         "found": found, "expected": expected, "verdict": verdict,
                         "evidence": evidence, "fix": fix})
        if verdict == "mismatch" and fix:
            plan.append(fix)

    def elem_ref(t):
        return {"id": t.get("id"), "tag": "text", "span": t["span"],
                "x": t.get("x"), "y": t.get("y"), "content": t.get("content")}

    # ---- 1. sample name labels near curve ends ----
    for si, s in enumerate(model["samples"]):
        b = curve_by_sample.get(si) or {}
        ci, pi = b.get("curve"), b.get("panel")
        slot = f"sample-name:{s['name']}"
        ev = {"data_pointer": s["name_pointer"] or s["pointer"],
              "binding": "curve-end proximity" if ci is not None else "content search"}
        target = None
        if ci is not None:
            c = doc.curves[ci]
            ex, ey = doc.curve_end(c)
            cands = [t for t in doc.texts
                     if t["span"] not in legend_text_spans and t["span"] not in tick_text_spans
                     and ex - 25 <= t["x"] <= ex + 140 and abs(t["y"] - ey) <= 50
                     and t["content"].strip() and not t["transform"]]
            if cands:
                target = min(cands, key=lambda t: (abs(t["x"] - ex) + abs(t["y"] - ey)))
                ev["curve_corr"] = round(b.get("corr") or 0, 4)
        if target is None:
            cands = [t for t in doc.texts if norm_text(t["content"]) == norm_text(s["name"])
                     and t["span"] not in legend_text_spans]
            target = cands[0] if cands else None
        if target is None:
            V("sample_name", slot, None, None, s["name"], "missing", ev)
            continue
        if norm_text(target["content"]) == norm_text(s["name"]):
            V("sample_name", slot, elem_ref(target), target["content"], s["name"], "ok", ev)
        else:
            looks_like_other = any(norm_text(target["content"]) == norm_text(o["name"])
                                   for o in model["samples"] if o is not s)
            ev["note"] = "label reads another sample's name (swap)" if looks_like_other else "label differs from data.json name"
            V("sample_name", slot, elem_ref(target), target["content"], s["name"], "mismatch", ev,
              {"type": "text", "span": target["span"], "new_inner": s["name"],
               "element_id": target.get("id"), "category": "sample_name"})

    # ---- 2. peak labels (global nearest-pair assignment, unique per sample) ----
    for si, s in enumerate(model["samples"]):
        b = curve_by_sample.get(si) or {}
        ci, pi = b.get("curve"), b.get("panel")
        if ci is None or pi is None:
            for pk in s["peaks"]:
                if pk["hkl"]:
                    V("peak_label", f"peak:{s['name']}:{pk['two_theta']}", None, None,
                      pk["hkl"], "ambiguous", {"data_pointer": pk["pointer"],
                                               "binding": "curve not bound; cannot locate peak"})
            continue
        c, p = doc.curves[ci], panels[pi]
        labelled = [pk for pk in s["peaks"] if pk["hkl"]]
        pairs = []
        for pk in labelled:
            xp = doc.to_px(p, pk["two_theta"])
            apex = doc.curve_apex_near(c, xp, tol=12.0)
            for t in doc.texts:
                if (t["span"] in legend_text_spans or t["span"] in tick_text_spans
                        or t["transform"] or not t["content"].strip()):
                    continue
                if not (HKL_RE.match(t["content"].strip()) or as_float(t["content"]) is not None):
                    continue
                dx = abs(t["x"] - xp)
                if dx > 14:
                    continue
                if apex is not None and not (apex[1] - 70 <= t["y"] <= apex[1] + 6):
                    continue
                pairs.append((dx, pk, t, xp, apex))
        pairs.sort(key=lambda pr: pr[0])
        used_pk, used_t, assigned = set(), set(), {}
        for dx, pk, t, xp, apex in pairs:
            if id(pk) in used_pk or t["span"] in used_t:
                continue
            used_pk.add(id(pk))
            used_t.add(t["span"])
            assigned[id(pk)] = (t, xp, apex)
        for pk in labelled:
            slot = f"peak:{s['name']}:{pk['two_theta']}"
            ev = {"data_pointer": pk["pointer"], "binding": "peak-apex proximity (nearest-pair)",
                  "expected_x_px": round(doc.to_px(p, pk["two_theta"]), 2)}
            if id(pk) not in assigned:
                if pk["label_required"]:
                    V("peak_label", slot, None, None, pk["hkl"], "missing", ev)
                continue
            target, xp, apex = assigned[id(pk)]
            found = target["content"].strip()
            ok = (norm_hkl(found) == norm_hkl(pk["hkl"]))
            fv = as_float(found)
            if not ok and fv is not None:
                ok = abs(fv - pk["two_theta"]) <= 0.15
            if ok:
                V("peak_label", slot, elem_ref(target), found, pk["hkl"], "ok", ev)
            else:
                V("peak_label", slot, elem_ref(target), found, pk["hkl"], "mismatch", ev,
                  {"type": "text", "span": target["span"], "new_inner": pk["hkl"],
                   "element_id": target.get("id"), "category": "peak_label"})

    # ---- 3. legend rows: text and swatch colour ----
    for ri, row in enumerate(legend):
        t = row["text"]
        name_match = next((si for si, s in enumerate(model["samples"])
                           if norm_text(s["name"]) == norm_text(t["content"])), None)
        color = swatch_color(row)
        slot = f"legend:{t['content'].strip()}"
        ev = {"binding": "swatch-adjacent text"}
        if name_match is None:
            V("legend_text", slot, elem_ref(t), t["content"], None, "ambiguous",
              dict(ev, note="legend text matches no sample name in data.json"))
            continue
        s = model["samples"][name_match]
        ev["data_pointer"] = s["name_pointer"] or s["pointer"]
        V("legend_text", slot, elem_ref(t), t["content"], s["name"], "ok", ev)
        b = curve_by_sample.get(name_match) or {}
        curve_color = norm_color(doc.curves[b["curve"]]["stroke"]) if b.get("curve") is not None else None
        expected_color = s["color"] or curve_color
        evc = {"data_pointer": s["pointer"], "binding": "legend row of bound sample",
               "curve_stroke": curve_color, "declared_color": s["color"]}
        if expected_color is None:
            V("legend_color", slot, {"id": row["swatch"].get("id"), "tag": row["kind"]},
              color, None, "ambiguous", dict(evc, note="no colour ground truth available"))
            continue
        sw_el = {"id": row["swatch"].get("id"), "tag": row["kind"],
                 "span": row["swatch"]["span"],
                 "x": row["swatch"].get("x1", row["swatch"].get("x")),
                 "y": row["swatch"].get("y1", row["swatch"].get("y"))}
        if color == expected_color:
            V("legend_color", slot, sw_el, color, expected_color, "ok", evc)
        else:
            attr = "stroke" if row["kind"] == "line" else "fill"
            V("legend_color", slot, sw_el, color, expected_color, "mismatch", evc,
              {"type": "attr", "span": row["swatch"]["span"], "attr": attr,
               "old": row["swatch"]["attrs"].get(attr), "new": expected_color,
               "element_id": row["swatch"].get("id"), "category": "legend_color"})
        # curve stroke vs declared colour (attribute-only; points never touched)
        if s["color"] and curve_color and curve_color != s["color"]:
            c = doc.curves[b["curve"]]
            evd = {"data_pointer": s["pointer"], "binding": "sample colour declared in data.json",
                   "note": "stroke attribute only; curve points are never modified"}
            V("curve_color", f"curve-color:{s['name']}",
              {"id": c.get("id"), "tag": c["kind"], "span": c["span"]},
              curve_color, s["color"], "mismatch", evd,
              {"type": "attr", "span": c["span"], "attr": "stroke",
               "old": c["attrs"].get("stroke"), "new": s["color"],
               "element_id": c.get("id"), "category": "curve_color"})

    # ---- 4. PDF card labels ----
    card_texts = [t for t in doc.texts
                  if PDF_NUM_RE.search(t["content"]) or
                  re.search(r"pdf|jcpds|icdd", t["content"], re.I)]
    used_ct = set()
    for card in model["cards"]:
        slot = f"card:{card['pdf_number']}"
        ev = {"data_pointer": card["number_pointer"] or card["pointer"], "binding": "PDF-number text"}
        target = None
        for t in card_texts:
            if t["span"] in used_ct:
                continue
            m = PDF_NUM_RE.search(t["content"])
            if m and m.group(0) == card["pdf_number"]:
                target = t
                break
        if target is None:
            for t in card_texts:
                if t["span"] in used_ct:
                    continue
                m = PDF_NUM_RE.search(t["content"])
                if m:
                    same_len = len(m.group(0)) == len(card["pdf_number"])
                    close = sum(a == b for a, b in zip(m.group(0), card["pdf_number"])) >= len(card["pdf_number"]) - 3
                    if same_len and close:
                        target = t
                        break
        if target is None and card_texts:
            target = next((t for t in card_texts if t["span"] not in used_ct), None)
        if target is None:
            V("pdf_card_number", slot, None, None, card["pdf_number"], "missing", ev)
            continue
        used_ct.add(target["span"])
        m = PDF_NUM_RE.search(target["content"])
        found_num = m.group(0) if m else None
        if found_num == card["pdf_number"]:
            V("pdf_card_number", slot, elem_ref(target), found_num, card["pdf_number"], "ok", ev)
        else:
            new_content = target["content"]
            if m:
                new_content = target["content"][:m.start()] + card["pdf_number"] + target["content"][m.end():]
            else:
                new_content = f"PDF#{card['pdf_number']}" + (f" ({card['phase']})" if card["phase"] else "")
            V("pdf_card_number", slot, elem_ref(target), found_num, card["pdf_number"], "mismatch", ev,
              {"type": "text", "span": target["span"], "new_inner": new_content,
               "element_id": target.get("id"), "category": "pdf_card_number"})
        if card["phase"]:
            pm = re.search(r"\(([^)]*)\)", target["content"])
            if pm and norm_text(pm.group(1)) != norm_text(card["phase"]):
                new_content = target["content"][:pm.start(1)] + card["phase"] + target["content"][pm.end(1):]
                V("card_phase", slot + ":phase", elem_ref(target), pm.group(1), card["phase"], "mismatch",
                  dict(ev, data_pointer=card["pointer"]),
                  {"type": "text", "span": target["span"], "new_inner": new_content,
                   "element_id": target.get("id"), "category": "card_phase"})

    # ---- 5. card stick positions (high-confidence gate) ----
    if len(panels) >= 2 and model["cards"]:
        pb = panels[-1]
        sticks = [ln for ln in doc.lines
                  if abs(ln["x1"] - ln["x2"]) < 0.6 and ln["y1"] - ln["y2"] > 15
                  and pb["x_min"] - 10 <= ln["x1"] <= pb["x_max"] + 10]
        for card in model["cards"]:
            for ln_i, ln in enumerate(card["lines"]):
                xp = doc.to_px(pb, ln["two_theta"])
                near = [s for s in sticks if abs(s["x1"] - xp) <= 25]
                if not near:
                    continue
                st = min(near, key=lambda s: abs(s["x1"] - xp))
                dev = abs((doc.to_theta(pb, st["x1"]) or 0) - ln["two_theta"])
                ev = {"data_pointer": ln["pointer"], "binding": "panel-b stick proximity",
                      "calibration_residual_px": round(pb["residual"], 3)}
                slot = f"stick:{card['pdf_number']}:{ln['two_theta']}"
                if dev <= 0.3:
                    V("stick_position", slot, {"id": st.get("id"), "tag": "line"},
                      round(doc.to_theta(pb, st["x1"]) or 0, 3), ln["two_theta"], "ok", ev)
                elif pb["residual"] < 0.5 and dev > 0.5:
                    V("stick_position", slot, {"id": st.get("id"), "tag": "line", "span": st["span"]},
                      round(doc.to_theta(pb, st["x1"]) or 0, 3), ln["two_theta"], "mismatch", ev,
                      {"type": "attr_pair", "span": st["span"],
                       "pairs": [("x1", st["attrs"].get("x1"), f"{xp:.2f}"),
                                 ("x2", st["attrs"].get("x2"), f"{xp:.2f}")],
                       "element_id": st.get("id"), "category": "stick_position"})
                else:
                    V("stick_position", slot, {"id": st.get("id"), "tag": "line"},
                      round(doc.to_theta(pb, st["x1"]) or 0, 3), ln["two_theta"], "ambiguous",
                      dict(ev, note="deviation within calibration uncertainty; reported only"))

    # ---- 6. axis ticks (robust-calibration outliers included) ----
    exp_ticks = model["axes"].get("x_ticks")
    if exp_ticks:
        for p in panels:
            found_vals = p["values"]
            suspects = list(zip(p["texts"], found_vals))
            for t in p.get("outliers", []):
                suspects.append((t, as_float(t["content"])))
            for t, v in suspects:
                if v is not None and any(abs(v - e) <= 0.01 for e in exp_ticks):
                    continue
                xp = t["x"]
                near_exp = [e for e in exp_ticks if abs(doc.to_px(p, e) - xp) <= 12
                            and not any(abs(f - e) <= 0.01 for f in found_vals)]
                ev = {"data_pointer": model["pointers"].get("x_ticks"), "binding": "tick position pairing"}
                if near_exp:
                    e = min(near_exp, key=lambda e: abs(doc.to_px(p, e) - xp))
                    V("axis_tick", f"tick:{v}", elem_ref(t), t["content"], str(e), "mismatch", ev,
                      {"type": "text", "span": t["span"], "new_inner": str(e),
                       "element_id": t.get("id"), "category": "axis_tick"})
                else:
                    V("axis_tick", f"tick:{v}", elem_ref(t), t["content"], None, "ambiguous",
                      dict(ev, note="tick value not declared; no positional pairing; reported only"))

    # ---- 7. axis titles ----
    xl = model["axes"].get("x_label")
    if xl:
        ymax = max((t["y"] for t in doc.texts if not t["transform"]), default=0)
        cands = [t for t in doc.texts if not t["transform"] and t["y"] >= ymax - 6
                 and t["span"] not in tick_text_spans and t["content"].strip()]
        if cands:
            t = max(cands, key=lambda t: t["y"])
            ev = {"data_pointer": model["pointers"].get("x_label"), "binding": "bottom-centre title"}
            if norm_text(t["content"]) == norm_text(xl):
                V("axis_title", "x-label", elem_ref(t), t["content"], xl, "ok", ev)
            else:
                V("axis_title", "x-label", elem_ref(t), t["content"], xl, "mismatch", ev,
                  {"type": "text", "span": t["span"], "new_inner": xl,
                   "element_id": t.get("id"), "category": "axis_title"})
    yl = model["axes"].get("y_label")
    if yl:
        cands = [t for t in doc.texts if "rotate" in t["transform"] and t["content"].strip()]
        if cands:
            t = cands[0]
            ev = {"data_pointer": model["pointers"].get("y_label"), "binding": "rotated y title"}
            if norm_text(t["content"]) == norm_text(yl):
                V("axis_title", "y-label", elem_ref(t), t["content"], yl, "ok", ev)
            else:
                V("axis_title", "y-label", elem_ref(t), t["content"], yl, "mismatch", ev,
                  {"type": "text", "span": t["span"], "new_inner": yl,
                   "element_id": t.get("id"), "category": "axis_title"})

    coverage = {
        "samples_declared": len(model["samples"]),
        "curves_bound": sum(1 for b in bindings if b["curve"] is not None),
        "cards_declared": len(model["cards"]),
        "legend_rows_found": len(legend),
        "verdicts": {k: sum(1 for v in verdicts if v["verdict"] == k)
                     for k in ("ok", "mismatch", "missing", "ambiguous")},
    }
    return verdicts, plan, coverage, bindings
