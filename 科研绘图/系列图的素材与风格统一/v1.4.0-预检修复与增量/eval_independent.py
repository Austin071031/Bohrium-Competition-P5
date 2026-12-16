#!/usr/bin/env python3
"""Independent evaluator: scores an agent's output dir against the case source.

Deliberately does NOT read the skill's own consistency_report.json, so the skill
cannot mark its own homework. Reads the produced SVG/PNG files and the case
materials only.
"""
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

DIM_ORDER = ["objects_and_assets", "style_unified", "content_preserved", "delivery"]


def attrs(s):
    return dict(re.findall(r'([A-Za-z_:][-\w:.]*)\s*=\s*"([^"]*)"', s))


def css(attr_string):
    """Read declared values out of an inline style="..." attribute.

    matplotlib emits style="font-family: 'DejaVu Serif'" instead of a
    font-family attribute, so reading attributes alone reported "no font" for a
    figure that used exactly the declared one.
    """
    out = {}
    m = re.search(r'style\s*=\s*"([^"]*)"', attr_string, re.I)
    if not m:
        return out
    for decl in m.group(1).split(";"):
        if ":" not in decl:
            continue
        k, v = decl.split(":", 1)
        k, v = k.strip().lower(), v.strip().strip("'\"")
        if k in ("font-family", "font-size", "stroke-width", "fill", "stroke"):
            out[k] = v
    return out


def style_get(attr_string, key):
    """Attribute value, falling back to the same key inside style="..."."""
    d = attrs(attr_string)
    if d.get(key):
        return d[key]
    return css(attr_string).get(key)


def _num_matches(value, allowed, tol=0.01):
    """Compare a CSS length like '16px' or '9.0' against a set of numbers."""
    m = re.match(r"\s*(-?\d+(?:\.\d+)?)", str(value))
    if not m:
        return False
    v = float(m.group(1))
    return any(abs(v - a) <= tol for a in allowed)


def read_nodes(svg_path):
    raw = svg_path.read_text(encoding="utf-8", errors="replace")
    labels, fills, shapes = [], set(), []
    sizes, widths, fams = set(), set(), set()
    rendered: list[str] = []
    # A font/inherited style may be declared once on the root <svg> or a <g>.
    for m in re.finditer(r"<svg\b([^>]*)>", raw):
        a = m.group(1)
        for k, bucket in (("font-family", fams), ("font-size", sizes)):
            v = style_get(a, k)
            if v:
                bucket.add(v)
    for m in re.finditer(r"<g\b([^>]*)>", raw):
        a = m.group(1)
        for k, bucket in (("font-family", fams), ("font-size", sizes),
                          ("stroke-width", widths)):
            v = style_get(a, k)
            if v:
                bucket.add(v)
    # A node's authoritative label is its data-label (the source string); the
    # <text> children are only its rendering, possibly wrapped.
    for m in re.finditer(r"<(rect|circle|ellipse|polygon)\b([^>]*)>", raw):
        a = m.group(2)
        d = attrs(a)
        if not (d.get("data-node-id") or d.get("data-label")):
            continue
        if d.get("data-label"):
            labels.append(d["data-label"])
        for k in ("fill", "stroke"):
            v = style_get(a, k)
            if v:
                fills.add(v.upper())
        sw = style_get(a, "stroke-width")
        if sw:
            widths.add(sw)
        shapes.append((d.get("data-label", ""), m.group(1)))
    for m in re.finditer(r"<text\b([^>]*)>([^<]*)</text>", raw):
        a = m.group(1)
        d = attrs(a)
        txt = m.group(2).strip()
        for k, bucket in (("font-size", sizes), ("font-family", fams)):
            v = style_get(a, k)
            if v:
                bucket.add(v)
        # titles, legend keys and edge labels are not object labels
        if d.get("data-role") or d.get("data-edge-label"):
            continue
        # SVGs that carry no data-label expose their labels as rendered text
        if txt:
            rendered.append(txt)
    edges = len(re.findall(r"<line\b[^>]*data-edge=", raw))
    if not edges:
        edges = len(re.findall(r"<line\b", raw))
    if not edges:
        # matplotlib and hand-written SVG draw connectors as <path d="M..Q..">,
        # so counting only <line> scored a correct figure as having none.
        edges = count_path_connectors(raw)
    if not labels:
        labels = rendered
    return {"labels": [l for l in labels if l], "fills": fills, "sizes": sizes,
            "fams": fams, "shapes": shapes, "edges": edges, "widths": widths}


def count_path_connectors(raw):
    """Count path-based connectors, skipping boxes/backgrounds and arrowheads.

    A connector is an unfilled path whose bbox is long and thin. Arrowheads are
    tiny filled triangles sitting at a connector's end, so they are not edges
    themselves; the shaft already counts as one.
    """
    n = 0
    # Marker definitions in <defs> are reusable arrowheads, not drawn geometry.
    body = re.sub(r"<defs\b.*?</defs>", "", raw, flags=re.S | re.I)
    for m in re.finditer(r"<path\b([^>]*?)/?>", body):
        a = m.group(1)
        d = re.search(r'\sd="([^"]*)"', a)
        if not d:
            continue
        nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", d.group(1))]
        if len(nums) < 4:
            continue
        xs, ys = nums[0::2], nums[1::2]
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        if w < 8 and h < 8:          # arrowhead or dot
            continue
        if "z" in d.group(1).lower() and w > 40 and h > 40:
            continue                  # closed box or figure background
        if w >= 2 * h or h >= 2 * w or max(w, h) > 30:
            n += 1
    return n


def source_labels(case, input_dir):
    """Ground truth pulled straight from the case materials, not from the skill."""
    out = {}
    figs = case.get("figures") or case.get("figure_list") or []
    for f in figs:
        if not isinstance(f, dict):
            continue
        fid = f.get("figure_id") or f.get("id") or f.get("name")
        rel = f.get("path") or f.get("file")
        if not rel:
            continue
        p = input_dir / rel
        if not p.exists():
            p = input_dir / "materials" / rel
        if not p.exists():
            continue
        suf = p.suffix.lower()
        labels, edges = [], None
        # Sniff the content: the shipped fixture carries pathway XML under .txt,
        # because the platform's Skill text whitelist has no .kgml suffix.
        head = p.read_text(encoding="utf-8", errors="replace")[:4000]
        if suf in (".txt", ".md") and "<pathway" in head:
            suf = ".xml"
        if suf in (".kgml", ".xml"):
            try:
                root = ET.fromstring(p.read_text(encoding="utf-8", errors="replace"))
                blocks = [root] if root.tag == "pathway" else list(root.findall("pathway"))
                labels = []
                for blk in blocks:
                    for ent in blk.findall("entry"):
                        g = ent.find("graphics")
                        lab = (g.get("name") if g is not None else "") or ent.get("name") or ent.get("id")
                        labels.append(lab.strip())
                    edges = (edges or 0) + len(blk.findall("relation"))
            except Exception:
                continue
        elif suf == ".svg":
            raw = p.read_text(encoding="utf-8", errors="replace")
            labels = [t.strip() for t in re.findall(r">([^<>]+)</text>", raw) if t.strip()]
            edges = len(re.findall(r"<line\b", raw))
        elif suf == ".json":
            d = json.loads(p.read_text(encoding="utf-8"))
            for fig in (d.get("figures") or []):
                f_id = fig.get("figure_id")
                out[f_id] = {"labels": [n.get("label", n.get("id")) for n in fig.get("nodes", [])],
                             "edges": len(fig.get("edges") or fig.get("links") or [])}
            continue
        out[fid] = {"labels": labels, "edges": edges}
    return out


def main(output_dir, case_dir):
    output_dir = Path(output_dir); case_dir = Path(case_dir)
    case = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    truth = source_labels(case, case_dir)
    case_list = {}
    for f in (case.get("figures") or case.get("figure_list") or []):
        if isinstance(f, dict):
            case_list[f.get("figure_id") or f.get("id") or f.get("name")] = f
    result_path = output_dir / "result.json"
    res = json.loads(result_path.read_text(encoding="utf-8")) if result_path.exists() else {}
    svgs = sorted(output_dir.glob("*.svg"))
    pngs = sorted(output_dir.glob("*.png"))
    got = {p.stem: read_nodes(p) for p in svgs}

    dims = {d: {"score": 0.0, "points": [], "max": 0} for d in DIM_ORDER}

    def pt(dim, name, ok, detail=""):
        dims[dim]["max"] += 1
        dims[dim]["score"] += 1 if ok else 0
        dims[dim]["points"].append({"point": name, "ok": bool(ok), "detail": detail})

    # ---- 1. objects and assets ----
    all_truth_labels = []
    for fid, t in truth.items():
        all_truth_labels += [l for l in t["labels"]]
    drawn = []
    for name, g in got.items():
        drawn += g["labels"]
    missing_figs = [fid for fid in truth if fid not in got and
                    not any(fid in k for k in got)]
    pt("objects_and_assets", "every_declared_figure_rendered", not missing_figs, missing_figs)
    for fid, t in truth.items():
        key = fid if fid in got else next((k for k in got if fid in k), None)
        if not key:
            pt("objects_and_assets", f"objects_present::{fid}", False, "no file")
            continue
        want = set(l.strip() for l in t["labels"])
        have = set(l.strip() for l in got[key]["labels"])
        inter = len(want & have)
        ratio = inter / len(want) if want else 1.0
        pt("objects_and_assets", f"object_labels_covered::{fid}", ratio >= 0.95,
           f"{inter}/{len(want)}")
        if t["edges"]:
            # abs(...) <= max(2, ...) once let "0 vs 2" pass: losing every
            # relation is not a rounding error, so require >=95% kept.
            pt("objects_and_assets", f"relation_count_kept::{fid}",
               got[key]["edges"] >= t["edges"] * 0.95,
               f"{got[key]['edges']} vs {t['edges']}")

    declared_assets = case.get("assets") or []
    if declared_assets:
        names = {a.get("name", "").lower() for a in declared_assets if isinstance(a, dict)}
        style_file = output_dir / "style.json"
        amap_file = output_dir / "asset_map.json"
        pt("objects_and_assets", "asset_mapping_file_present",
           amap_file.exists() and amap_file.stat().st_size > 40, str(amap_file.name))
        if amap_file.exists():
            try:
                amap = json.loads(amap_file.read_text(encoding="utf-8"))
                usage = amap.get("asset_usage") or []
                acct = {u.get("asset_id") for u in usage if u.get("status")}
                wanted = {a.get("asset_id") for a in declared_assets if isinstance(a, dict)}
                pt("objects_and_assets", "every_declared_asset_accounted_for",
                   wanted and wanted <= acct,
                   f"{sorted(wanted - acct)} unaccounted of {sorted(wanted)}")
                # A file that reports a summary contradicting its own table is a
                # defect the platform will read: neither number can be trusted.
                unused_ids = {u.get("asset_id") for u in usage
                              if u.get("status") == "declared_not_used"}
                claimed = (amap.get("counts") or {}).get("assets_unused")
                pt("objects_and_assets", "asset_counts_consistent_with_usage",
                   claimed == len(unused_ids),
                   f"counts says {claimed}, usage implies {len(unused_ids)}")
            except Exception as exc:
                pt("objects_and_assets", "asset_mapping_file_parses", False, str(exc))
        pt("objects_and_assets", "style_file_present", style_file.exists(), str(style_file.name))

    # ---- 2. style unified ----
    if len(got) >= 1:
        fams = set().union(*[g["fams"] for g in got.values()]) if got else set()
        fams.discard("")
        pt("style_unified", "single_font_family", len(fams) == 1, sorted(fams))
        sizes = set().union(*[g["sizes"] for g in got.values()])
        sizes.discard("")
        # A series can be internal consistent and still violate the case's own
        # declared values; check the declaration, not just the self-consistency.
        rules = case.get("style_rules") or case.get("style") or {}
        want_font = ((rules.get("font") or {}).get("family") or "").strip()
        if want_font:
            fam_ok = all(want_font in f for f in fams) if fams else False
            pt("style_unified", "font_family_matches_case", fam_ok,
               {"declared": want_font, "produced": sorted(fams)})
        want_scale = (rules.get("font") or {}).get("size_scale") or {}
        if want_scale:
            allowed = {float(v) for v in want_scale.values()}
            # Units are presentation: "16px" and "16.0" are the same size.
            off = sorted(s for s in sizes
                         if not _num_matches(s, allowed))
            pt("style_unified", "font_sizes_match_case", not off, {"off": off,
                                                                  "declared": sorted(allowed)})
        want_stroke = rules.get("stroke") or {}
        declared_w = {float(want_stroke[k]) for k in ("node_width", "edge_width")
                      if want_stroke.get(k) is not None}
        if declared_w:
            allw = set().union(*[g["widths"] for g in got.values()])
            allw.discard("")
            off_w = sorted(w for w in allw if not _num_matches(w, declared_w))
            pt("style_unified", "stroke_weights_match_case", not off_w,
               {"off": off_w, "declared": sorted(declared_w)})
        want_canvas = rules.get("canvas") or {}
        if want_canvas.get("width") and want_canvas.get("height"):
            canvases = set()
            for p in svgs:
                m = re.search(r'viewBox\s*=\s*"([^"]+)"',
                              p.read_text(encoding="utf-8", errors="replace"))
                if m:
                    parts = m.group(1).split()
                    canvases.add((round(float(parts[2]), 1), round(float(parts[3]), 1)))
            want = (round(float(want_canvas["width"]), 1), round(float(want_canvas["height"]), 1))
            pt("style_unified", "canvas_matches_case", canvases == {want},
               {"declared": want, "produced": sorted(canvases)})
        pt("style_unified", "font_size_scale_bounded", len(sizes) <= 5, sorted(sizes))
        allw = set().union(*[g["widths"] for g in got.values()])
        allw.discard("")
        pt("style_unified", "stroke_weights_bounded", len(allw) <= 4, sorted(allw))
        # palette: same label -> same fill in every figure
        by_label = {}
        for name, g in got.items():
            raw = (output_dir / f"{name}.svg").read_text(encoding="utf-8", errors="replace")
            for m in re.finditer(r"<(rect|circle|ellipse|polygon)\b([^>]*)>", raw):
                d = attrs(m.group(2))
                lab = d.get("data-label")
                if lab:
                    by_label.setdefault(lab, set()).add(d.get("fill", "").upper())
        conflicts = {k: sorted(v) for k, v in by_label.items() if len(v) > 1}
        pt("style_unified", "same_object_same_fill_across_figures", not conflicts,
           list(conflicts.items())[:3])
        # cross-figure color sets stay close
        sets = [g["fills"] for g in got.values() if g["fills"]]
        if len(sets) > 1:
            union = set().union(*sets)
            jac = min(len(s) / len(union) for s in sets)
            pt("style_unified", "palette_shared_across_figures", jac >= 0.8, round(jac, 2))
        canvases = set()
        for p in svgs:
            m = re.search(r'viewBox\s*=\s*"([^"]+)"', p.read_text(encoding="utf-8", errors="replace"))
            if m:
                canvases.add(m.group(1))
        pt("style_unified", "one_canvas_for_series", len(canvases) == 1, sorted(canvases))
        style_file = output_dir / "style.json"
        pt("style_unified", "style_config_exists", style_file.exists() and
           style_file.stat().st_size > 100, str(style_file.name))
    else:
        pt("style_unified", "figures_rendered_at_all", False, "no svg")

    # ---- 3. content preserved ----
    for fid, t in truth.items():
        key = fid if fid in got else next((k for k in got if fid in k), None)
        if not key:
            pt("content_preserved", f"label_multiset::{fid}", False, "no file")
            continue
        want = sorted(l.strip() for l in t["labels"])
        have = sorted(l.strip() for l in got[key]["labels"])
        keep = len(set(want) & set(have)) / len(set(want)) if want else 1.0
        pt("content_preserved", f"labels_verbatim::{fid}", keep >= 0.98, round(keep, 3))
        # A caption/title the agent added is not an object; compare object labels only.
        caption = str((case_list.get(fid) or {}).get("title", "")).strip()
        invented = [l for l in have if l not in set(want) and len(l) > 3 and l != caption]
        pt("content_preserved", f"no_invented_labels::{fid}", not invented, invented[:4])
    if res:
        pt("content_preserved", "no_fabricated_claims",
           not any("fabricat" in json.dumps(res, ensure_ascii=False).lower() for _ in [0]),
           "result.json free of fabricated figures")

    # ---- 4. delivery ----
    pt("delivery", "result_json_present", result_path.exists(), str(result_path))
    pt("delivery", "result_has_case_id",
       isinstance(res.get("case_id"), str) and bool(res.get("case_id")),
       res.get("case_id"))
    contract = case.get("output_contract") or {}
    if contract:
        def flatten(o, p=""):
            if isinstance(o, dict):
                for k, v in o.items():
                    yield from flatten(v, f"{p}.{k}" if p else k)
            elif isinstance(o, list):
                yield p, o
            else:
                yield p, o
        need = [k for k, v in flatten(contract)]
        body = json.dumps(res, ensure_ascii=False)
        missing = []
        for k in need:
            leaf = k.split(".")[-1]
            if leaf and leaf not in body:
                missing.append(k)
        pt("delivery", "output_contract_fields_present", not missing, missing)
    pt("delivery", "svg_wellformed", all(_ok_svg(p) for p in svgs) and bool(svgs), len(svgs))
    want_png = any("png" in json.dumps(contract).lower() for _ in [0]) or True
    pt("delivery", "raster_preview_present", bool(pngs), len(pngs))
    pt("delivery", "figures_named_after_case_ids",
       all(any(fid in p.stem for fid in truth) for p in svgs) if truth and svgs else False,
       [p.stem for p in svgs])

    total = sum(d["score"] for d in dims.values())
    possible = sum(d["max"] for d in dims.values())
    report = {"dimensions": {k: {"passed": v["score"], "of": v["max"],
                                 "pct": round(100 * v["score"] / v["max"], 1) if v["max"] else 0.0,
                                 "points": v["points"]} for k, v in dims.items()},
              "total_passed": total, "total_possible": possible,
              "pct": round(100 * total / possible, 1) if possible else 0.0}
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return report


def _ok_svg(p):
    try:
        ET.fromstring(p.read_text(encoding="utf-8", errors="replace"))
        return True
    except Exception:
        return False


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
