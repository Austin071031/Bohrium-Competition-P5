#!/usr/bin/env python3
"""Series-figure asset reuse and style unification.

Reads /input/case.json + task.md, parses the provided figure materials into one
scene-graph model, derives a single style-token set (palette, type scale, stroke
weights, shapes, arrow ends), renders every figure from that one token set as an
editable SVG (and a PNG preview when a raster backend exists), then re-reads the
produced SVGs and diffs them against the scene graph so the report states what
was actually preserved. Writes /app/output/result.json, style.json and
asset_map.json so a later added or replaced figure can reuse the same rules.

Standard library only. Optional raster backends: cairosvg, matplotlib.
Nothing is invented: absent materials, unrendered glyphs and missing backends are
reported in result.json instead of being papered over.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import shutil
import subprocess
import sys
import traceback
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

PIPELINE = "1.4.0"
DEFAULT_INPUT = Path("/input")
DEFAULT_OUTPUT = Path("/app/output")
DEFAULT_WORK = Path("/app/work")

FIGURE_EXT = {".svg", ".kgml", ".xml", ".json", ".csv", ".tsv", ".txt", ".md", ".gml", ".dot"}
SKIP_NAMES = {"case.json", "task.md", "style.json", "asset_map.json", "assets_map.json",
              "result.json", "readme.md", "submission.md", "changelog.md", "skill.md"}

RUN_LOG: list[dict] = []


def log(event: str, **kw) -> None:
    RUN_LOG.append({"event": event, **kw})


# --------------------------------------------------------------------------- #
# tolerant input access
# --------------------------------------------------------------------------- #
def pick(obj, *keys, default=None):
    """First present alias wins. Case schemas vary per test case."""
    if not isinstance(obj, dict):
        return default
    for k in keys:
        if k in obj and obj[k] not in (None, "", [], {}):
            return obj[k]
    return default


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except Exception as exc:  # noqa: BLE001
        log("unreadable_json", path=str(path), error=str(exc))
        return None


def case_id_of(case: dict, task_text: str, input_dir: Path) -> str:
    val = pick(case, "case_id", "caseId", "task_id", "id", "example_id")
    if isinstance(val, str) and val.strip():
        return val.strip()
    m = re.search(r"case[_ -]?id\s*[:=]\s*`?([A-Za-z0-9._-]+)", task_text, re.I)
    if m:
        return m.group(1)
    # a directory name is only used when it looks like an identifier
    if re.fullmatch(r"(case|val|test)[-_][A-Za-z0-9._-]{2,}", input_dir.name):
        return input_dir.name
    return "unknown"


# --------------------------------------------------------------------------- #
# scene graph
# --------------------------------------------------------------------------- #
ROLE_SYNONYMS = [
    ("gene", "gene"), ("protein", "protein"), ("enzyme", "enzyme"), ("compound", "compound"),
    ("metabolite", "compound"), ("drug", "compound"), ("cell", "cell"), ("tissue", "tissue"),
    ("organ", "organ"), ("device", "device"), ("process", "process"), ("step", "process"),
    ("input", "input"), ("output", "output"), ("data", "input"), ("result", "output"),
    ("group", "group"), ("map", "process"), ("pathway", "process"), ("ortholog", "gene"),
]

SHAPE_FOR_ROLE = {
    "gene": "rect", "protein": "roundrect", "enzyme": "roundrect", "compound": "circle",
    "cell": "ellipse", "tissue": "ellipse", "organ": "ellipse", "device": "rect",
    "process": "roundrect", "input": "parallelogram", "output": "parallelogram",
    "group": "rect", "object": "roundrect",
}


def role_of(raw: str) -> str:
    low = (raw or "").strip().lower()
    for key, role in ROLE_SYNONYMS:
        if key in low:
            return role
    return "object"


def new_scene(fid: str, title: str = "") -> dict:
    return {"figure_id": fid, "title": title, "nodes": [], "edges": [],
            "canvas": None, "source_kind": None, "source_path": None, "notes": []}


def node(nid: str, label: str, role: str, x=None, y=None, w=None, h=None, shape=None, extra=None):
    return {"id": str(nid), "label": str(label), "role": role, "x": x, "y": y,
            "w": w, "h": h, "shape": shape or SHAPE_FOR_ROLE.get(role, "roundrect"),
            "extra": extra or {}}


def edge(src, dst, label="", kind="activation", extra=None):
    return {"source": str(src), "target": str(dst), "label": str(label or ""),
            "kind": kind if kind in ("activation", "inhibition", "plain") else "plain",
            "extra": extra or {}}


# ---- KGML / pathway XML ---------------------------------------------------- #
def parse_kgml(path: Path) -> list[dict]:
    try:
        root = ET.fromstring(path.read_text(encoding="utf-8", errors="replace"))
    except Exception as exc:  # noqa: BLE001
        log("kgml_parse_failed", path=str(path), error=str(exc))
        return []
    scenes: dict[str, dict] = {}
    entries_by_id: dict[str, tuple[str, dict]] = {}

    # A KGML file may bundle several pathways (group / compound maps).
    blocks = [root] if root.tag == "pathway" else list(root.findall("pathway"))
    for blk in blocks:
        pid = blk.get("number") or blk.get("name") or "pathway"
        fid = f"fig_{re.sub(r'[^A-Za-z0-9]+', '_', str(pid)).strip('_')}"
        sc = scenes.setdefault(fid, new_scene(fid, blk.get("title") or ""))
        sc["source_kind"] = "kgml"
        sc["source_path"] = str(path)
        for ent in blk.findall("entry"):
            eid = ent.get("id")
            etype = ent.get("type") or "gene"
            g = ent.find("graphics")
            label = (g.get("name") if g is not None and g.get("name") else "") or ent.get("name") or eid
            if label.strip().lower() in ("undefined", "null", "none", ""):
                # A KEGG group entry prints no name of its own. Drawing any
                # stand-in text would be inventing a label, so the box stays a
                # container with no text; data-label carries the empty source.
                label = ""
            # KEGG truncates long label lists with "..."; keep the visible text.
            label = label.strip()
            role = role_of(etype)
            x = y = w = h = None
            if g is not None:
                try:
                    x = float(g.get("x")); y = float(g.get("y"))
                    w = float(g.get("width")); h = float(g.get("height"))
                except (TypeError, ValueError):
                    pass
            shape = None
            if g is not None and (g.get("type") or "") in ("circle", "rectangle", "roundrectangle"):
                shape = {"circle": "circle", "rectangle": "rect",
                         "roundrectangle": "roundrect"}[g.get("type")]
            n = node(eid, label, role, x, y, w, h, shape,
                     {"kgml_type": etype, "source_name": ent.get("name"),
                      "source_bgcolor": g.get("bgcolor") if g is not None else None})
            sc["nodes"].append(n)
            entries_by_id[eid] = (fid, n)
        for rel in blk.findall("relation"):
            a, b = rel.get("entry1"), rel.get("entry2")
            subtype = rel.find("subtype")
            kind = "activation"
            lab = ""
            if subtype is not None:
                sname = (subtype.get("name") or "").lower()
                lab = subtype.get("value") or sname
                kind = "inhibition" if sname in ("inhibition", "repression") else "activation"
            sc["edges"].append(edge(a, b, lab, kind,
                                    {"source_type": rel.get("type", "")}))

    # Reaction blocks link compounds to enzymes; only keep endpoints we have.
    all_nodes = {n["id"] for sc in scenes.values() for n in sc["nodes"]}
    for rxn in root.iter("reaction"):
        products = [p.text for p in rxn.findall("product") if p.text]
        substrates = [s.text for s in rxn.findall("substrate") if s.text]
        for s in substrates:
            for p in products:
                if s in all_nodes and p in all_nodes:
                    for sc in scenes.values():
                        ids = {n["id"] for n in sc["nodes"]}
                        if s in ids and p in ids:
                            sc["edges"].append(edge(s, p, "", "plain", {"from": "reaction"}))
    return [sc for sc in scenes.values() if sc["nodes"]]


# ---- SVG ------------------------------------------------------------------- #
TEXT_EL = re.compile(r"<(text|tspan)\b([^>]*)>(.*?)</\1>", re.S | re.I)
SHAPE_EL = re.compile(r"<(rect|circle|ellipse|polygon|path)\b([^>]*?)/?>", re.S | re.I)
ATTR = re.compile(r'([A-Za-z_:][-\w:.]*)\s*=\s*"([^"]*)"')


def attrs(s: str) -> dict:
    return {k: v for k, v in ATTR.findall(s)}


def strip_tags(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s).strip()


def parse_svg(path: Path) -> list[dict]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    sc = new_scene(sanitize_id(path.stem), "")
    sc["source_kind"] = "svg"
    sc["source_path"] = str(path)
    m = re.search(r'viewBox\s*=\s*"([^"]+)"', raw, re.I)
    if m:
        parts = [float(v) for v in re.split(r"[,\s]+", m.group(1).strip()) if v]
        if len(parts) == 4:
            sc["canvas"] = {"width": parts[2], "height": parts[3]}
    else:
        w = re.search(r'\bwidth\s*=\s*"([\d.]+)', raw, re.I)
        h = re.search(r'\bheight\s*=\s*"([\d.]+)', raw, re.I)
        if w and h:
            sc["canvas"] = {"width": float(w.group(1)), "height": float(h.group(1))}

    shapes = []
    cw_src = (sc.get("canvas") or {}).get("width")
    ch_src = (sc.get("canvas") or {}).get("height")
    for tag, a in SHAPE_EL.findall(raw):
        d = attrs(a)
        try:
            if tag.lower() == "rect":
                rw, rh = float(d.get("width", 0)), float(d.get("height", 0))
                # A rect that covers (almost) the whole canvas is the background
                # plate, not an object: drawing it as a node created a phantom box
                # behind the figure and broke node counts.
                if cw_src and ch_src and rw >= 0.9 * cw_src and rh >= 0.9 * ch_src:
                    continue
                # SVG rect x/y is the top-left corner; the scene model stores centres
                # (circle/ellipse already give cx/cy). Mixing the two offset every box
                # by half its size and pushed edge boxes outside the canvas.
                shapes.append(("rect", float(d.get("x", 0)) + rw / 2,
                               float(d.get("y", 0)) + rh / 2, rw, rh, d.get("fill")))
            elif tag.lower() == "circle":
                r = float(d.get("r", 0)) * 2
                shapes.append(("circle", float(d.get("cx", 0)), float(d.get("cy", 0)), r, r,
                               d.get("fill")))
            elif tag.lower() == "ellipse":
                shapes.append(("ellipse", float(d.get("cx", 0)), float(d.get("cy", 0)),
                               float(d.get("rx", 0)) * 2, float(d.get("ry", 0)) * 2,
                               d.get("fill")))
        except (TypeError, ValueError):
            continue
    texts = []
    for tag, a, body in TEXT_EL.findall(raw):
        d = attrs(a)
        txt = strip_tags(body)
        if not txt:
            continue
        try:
            texts.append((float(d.get("x", 0)), float(d.get("y", 0)), txt))
        except (TypeError, ValueError):
            continue

    used = set()
    for i, (kind, cx, cy, w, h, fill) in enumerate(shapes):
        best, bestd = None, 1e18
        for j, (tx, ty, t) in enumerate(texts):
            if j in used:
                continue
            d = (tx - cx) ** 2 + (ty - cy) ** 2
            if d < bestd:
                best, bestd = j, d
        label = ""
        if best is not None and bestd < max(w, h, 60) ** 2:
            label = texts[best][2]
            used.add(best)
        sc["nodes"].append(node(f"n{i+1}", label, "object", cx, cy, w, h, kind,
                                {"source_fill": fill}))
    for tx, ty, t in texts:
        if t not in {n["label"] for n in sc["nodes"]}:
            sc["nodes"].append(node(f"t{len(sc['nodes'])+1}", t, "object", tx, ty, None, None, "text"))
    # lines/paths carrying a marker become edges (approximate, reported as such)
    sc["source_edges"] = len(re.findall(r"<line\b", raw, re.I))
    for mt in re.finditer(r"<(line|path)\b([^>]*?)(?:/>|>(.*?)</\1>)", raw, re.S | re.I):
        tag, a, body = mt.group(1), mt.group(2) or "", mt.group(3) or ""
        d = attrs(a)
        kind = "activation" if "marker-end" in d else "plain"
        if tag.lower() == "line":
            try:
                x1, y1 = float(d["x1"]), float(d["y1"])
                x2, y2 = float(d["x2"]), float(d["y2"])
            except (KeyError, ValueError):
                continue
            sc["edges"].append({"source": f"@{x1:.0f},{y1:.0f}", "target": f"@{x2:.0f},{y2:.0f}",
                                "label": "", "kind": kind, "extra": {"from": "svg_line"}})
    if not sc["nodes"]:
        return []
    sc["notes"].append("svg input parsed approximately: labels paired to nearest shape")
    # A source SVG line has no ids, but it does have endpoints. Dropping them
    # would silently delete a relation the figure shows (and then pass 0 == 0),
    # so each endpoint is snapped to the nearest object instead.
    kept = []
    for e in sc["edges"]:
        if not (e["source"].startswith("@") and e["target"].startswith("@")):
            kept.append(e)
            continue
        src = _nearest_node(sc["nodes"], e["source"])
        dst = _nearest_node(sc["nodes"], e["target"])
        if src and dst and src["id"] != dst["id"]:
            kept.append({**e, "source": src["id"], "target": dst["id"],
                         "extra": {**e.get("extra", {}), "endpoints_snapped": True}})
        else:
            sc["unresolved_lines"] = sc.get("unresolved_lines", 0) + 1
    sc["edges"] = kept
    return [sc]


def _nearest_node(nodes: list[dict], token: str) -> dict | None:
    """Snap an '@x,y' endpoint to the closest object that has real geometry.

    Nodes carry centre coordinates, so the endpoint is compared straight against
    (x, y)."""
    try:
        tx, ty = (float(v) for v in token.lstrip("@").split(","))
    except ValueError:
        return None
    best, best_d = None, float("inf")
    for n in nodes:
        if n.get("x") is None or n.get("y") is None:
            continue
        cx = n["x"]
        cy = n["y"]
        d = math.hypot(cx - tx, cy - ty)
        if d < best_d:
            best, best_d = n, d
    return best


# ---- JSON node-link -------------------------------------------------------- #
def parse_nodelink(path: Path) -> list[dict]:
    data = load_json(path)
    if data is None:
        return []
    figs = pick(data, "figures", "figure_list", "figs", "panels")
    out = []
    if isinstance(figs, list) and figs and isinstance(figs[0], dict) and (
            "nodes" in figs[0] or "objects" in figs[0]):
        for i, f in enumerate(figs):
            fid = sanitize_id(str(pick(f, "figure_id", "id", "name", default=f"figure_{i+1:02d}")))
            out.append(_scene_from_nodelink(f, fid, path, pick(f, "title", "caption", default="")))
        return [s for s in out if s["nodes"]]
    fid = sanitize_id(path.stem)
    sc = _scene_from_nodelink(data, fid, path, pick(data, "title", "caption", default=""))
    return [sc] if sc["nodes"] else []


def _scene_from_nodelink(data: dict, fid: str, path: Path, title: str) -> dict:
    sc = new_scene(fid, title or "")
    sc["source_kind"] = "json-nodelink"
    sc["source_path"] = str(path)
    nodes = pick(data, "nodes", "objects", "entities", "elements", default=[]) or []
    edges = pick(data, "edges", "links", "relations", "connections", default=[]) or []
    for i, n in enumerate(nodes):
        if isinstance(n, str):
            sc["nodes"].append(node(f"n{i+1}", n, role_of(n)))
            continue
        nid = str(pick(n, "id", "node_id", "key", default=f"n{i+1}"))
        label = str(pick(n, "label", "name", "text", "title", "value", default=nid))
        role = role_of(str(pick(n, "type", "role", "kind", "category", "class", default="")))
        w = pick(n, "w", "width", "size"); h = pick(n, "h", "height", default=w)
        sc["nodes"].append(node(nid, label, role, _num(pick(n, "x", "cx", "pos_x")),
                                _num(pick(n, "y", "cy", "pos_y")), _num(w), _num(h),
                                pick(n, "shape", "form"), {"raw": n}))
    for i, e in enumerate(edges):
        if isinstance(e, (list, tuple)) and len(e) >= 2:
            sc["edges"].append(edge(e[0], e[1], e[2] if len(e) > 2 else ""))
            continue
        if not isinstance(e, dict):
            continue
        s = pick(e, "source", "from", "src", "start", "parent")
        t = pick(e, "target", "to", "dst", "end", "child")
        if s is None or t is None:
            continue
        kind = str(pick(e, "kind", "type", "effect", default=""))
        sc["edges"].append(edge(s, t, pick(e, "label", "name", "value", default=""),
                                "inhibition" if "inhibit" in kind.lower() else
                                ("activation" if kind else "plain"),
                                {"raw": e}))
    return sc


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# ---- CSV / TSV ------------------------------------------------------------- #
def parse_table(path: Path) -> list[dict]:
    rows = []
    delim = "\t" if path.suffix.lower() == ".tsv" else ","
    try:
        with path.open(encoding="utf-8", errors="replace", newline="") as fh:
            reader = csv.DictReader(fh, delimiter=delim)
            for r in reader:
                rows.append(r)
    except Exception as exc:  # noqa: BLE001
        log("table_parse_failed", path=str(path), error=str(exc))
        return []
    if not rows:
        return []
    cols = list(rows[0].keys())
    label_col = next((c for c in cols if re.search(r"label|name|node|object|item|term", c, re.I)), cols[0])
    role_col = next((c for c in cols if re.search(r"type|role|kind|category|class|group", c, re.I)), None)
    parent_col = next((c for c in cols if re.search(r"parent|source|from|src|belongs", c, re.I)), None)
    sc = new_scene(sanitize_id(path.stem), "")
    sc["source_kind"] = "table"
    sc["source_path"] = str(path)
    for i, r in enumerate(rows):
        label = str(r.get(label_col) or f"row{i+1}").strip()
        if not label:
            continue
        nid = f"n{i+1}"
        sc["nodes"].append(node(nid, label,
                                role_of(str(r.get(role_col) or "")) if role_col else "object"))
        if parent_col and r.get(parent_col):
            sc["edges"].append(edge(str(r[parent_col]), nid, "", "plain", {"from": "table_parent"}))
    # re-key edges onto node ids by label match (parent column may hold a label)
    by_label = {n["label"]: n["id"] for n in sc["nodes"]}
    for e in sc["edges"]:
        e["source"] = by_label.get(e["source"], e["source"])
    return [sc]


# ---- text / dot-ish -------------------------------------------------------- #
EDGE_LINE = re.compile(r"^\s*([^\->|:]{1,80}?)\s*(?:->|-->|→|=>|\|)\s*([^;\n]{1,80}?)\s*(?:\[([^\]]*)\])?\s*$")


def parse_text_graph(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8", errors="replace")
    sc = new_scene(sanitize_id(path.stem), "")
    sc["source_kind"] = "text"
    sc["source_path"] = str(path)
    seen: dict[str, str] = {}

    def get(label: str) -> str:
        label = label.strip().strip('"').strip("'")
        if label not in seen:
            nid = f"n{len(seen)+1}"
            seen[label] = nid
            sc["nodes"].append(node(nid, label, role_of(label)))
        return seen[label]

    hits = 0
    for line in text.splitlines():
        if len(line) > 400 or line.lstrip().startswith("#"):
            continue
        m = EDGE_LINE.match(line)
        if not m:
            continue
        a, b, lab = m.group(1), m.group(2), (m.group(3) or "")
        if not a.strip() or not b.strip():
            continue
        kind = "inhibition" if re.search(r"inhibit|repress|抑制", lab, re.I) else (
            "activation" if lab else "plain")
        sc["edges"].append(edge(get(a), get(b), lab, kind, {"from": "text_line"}))
        hits += 1
    if hits < 2:
        return []
    return [sc]


def parse_any(path: Path) -> list[dict]:
    suf = path.suffix.lower()
    if suf in (".kgml", ".xml", ".gml"):
        return parse_kgml(path) or parse_nodelink(path)
    if suf == ".svg":
        return parse_svg(path)
    if suf == ".json":
        return parse_nodelink(path)
    if suf in (".csv", ".tsv"):
        return parse_table(path)
    if suf in (".txt", ".md", ".dot"):
        # sniff first: a pathway XML or SVG renamed to .txt must not fall through
        # to the text-edge parser and lose its nodes.
        head = path.read_text(encoding="utf-8", errors="replace")[:4000]
        if "<pathway" in head or "<entry " in head:
            return parse_kgml(path) or parse_nodelink(path)
        if "<svg" in head:
            return parse_svg(path)
        return parse_text_graph(path)
    if suf == "":
        # no extension at all: try content, cheapest kinds first
        head = path.read_text(encoding="utf-8", errors="replace")[:4000]
        if "<svg" in head:
            return parse_svg(path)
        if "<pathway" in head or "<entry " in head:
            return parse_kgml(path)
        if head.lstrip().startswith(("{", "[")):
            return parse_nodelink(path)
    return []


def sanitize_id(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9._-]+", "_", str(s)).strip("._-")
    return s or "figure"


def find_input_file(input_dir: Path, names: tuple[str, ...]) -> Path | None:
    """Shallowest file with one of `names` anywhere under the input tree.

    Real cases ship confirmed config inside a subfolder (inputs/series/style.json),
    not at the input root; looking only at the root would miss it and re-derive a
    different token set, breaking the reuse the case asks for."""
    hits = []
    for root, dirs, files in os.walk(input_dir):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in
                   ("__pycache__", "node_modules", "output", "figures_rendered")]
        for f in files:
            if f.lower() in names:
                p = Path(root) / f
                hits.append((len(p.relative_to(input_dir).parts), str(p).lower(), p))
    if not hits:
        return None
    hits.sort()
    return hits[0][2]


def declared_assets(case: dict, input_dir: Path | None = None) -> list:
    """Declared asset vocabulary, from the case or a shipped asset map.

    A confirmed assets_map.json in the input is the series' existing mapping: read
    it when the case itself declares no assets, so a new or replaced figure keeps
    the bindings already agreed for the series."""
    declared = pick(case, "assets", "asset_library", "icons", "materials", default=[]) or []
    if not declared and input_dir is not None:
        am_path = find_input_file(input_dir, ("assets_map.json", "asset_map.json"))
        if am_path is not None:
            am = load_json(am_path) or {}
            declared = pick(am, "asset_library", "assets", "icons", default=[]) or []
            if not declared and isinstance(am.get("objects"), dict):
                # the skill's own asset_map shape: object -> asset (or asset list)
                for label, rec in am["objects"].items():
                    aid = rec.get("asset") if isinstance(rec, dict) else rec
                    if isinstance(aid, str) and aid:
                        declared.append({"asset_id": aid, "name": label})
            if not declared:
                declared = [{"asset_id": str(v), "name": k}
                            for k, v in am.items() if isinstance(v, str)]
    # An icon table may be keyed by name -> file path rather than a list.
    if isinstance(declared, dict):
        declared = [{"asset_id": k, "name": k, "path": v} if isinstance(v, str)
                    else {"asset_id": k, "name": k, **(v if isinstance(v, dict) else {})}
                    for k, v in declared.items()]
    return declared if isinstance(declared, list) else []


def object_asset_map(input_dir: Path | None) -> dict[str, str]:
    """Object label -> asset id from a shipped assets_map.json, if it has one.

    The series' confirmed map says which object carries which icon; honouring it
    keeps a new/replaced figure on the agreed binding instead of leaving the
    asset declared-but-unused."""
    if input_dir is None:
        return {}
    am_path = find_input_file(input_dir, ("assets_map.json", "asset_map.json"))
    if am_path is None:
        return {}
    am = load_json(am_path) or {}
    out: dict[str, str] = {}
    objs = am.get("objects")
    if isinstance(objs, dict):
        for label, rec in objs.items():
            aid = rec.get("asset") if isinstance(rec, dict) else rec
            if isinstance(aid, str) and aid.strip():
                out[label.strip().lower()] = sanitize_id(aid)
    elif isinstance(objs, list):
        for rec in objs:
            if not isinstance(rec, dict):
                continue
            label = pick(rec, "object_label", "label", "name", "object")
            aid = pick(rec, "asset", "asset_id", "icon")
            if isinstance(label, str) and isinstance(aid, str) and aid.strip():
                out[label.strip().lower()] = sanitize_id(aid)
    for k, v in am.items():
        if isinstance(v, str) and k not in ("style_id",):
            out.setdefault(k.strip().lower(), sanitize_id(v))
    return out


def bind_assets(case: dict, input_dir: Path | None = None) -> dict:
    """Map an object's role (or label) and an edge's kind to a declared asset id.

    A case declares its icon vocabulary as {"name": "<role or edge kind>"}; the name
    is the key an object of that role uses. Both the name and the id are accepted so
    a case that keys by id still binds. External icon files are not inlined; the
    declared asset is drawn as a small marker instead."""
    declared = declared_assets(case, input_dir)
    index: dict[str, dict] = {}
    for i, a in enumerate(declared if isinstance(declared, list) else []):
        if isinstance(a, str):
            aid, name, kind = sanitize_id(a), a, "named"
        elif isinstance(a, dict):
            aid = sanitize_id(str(pick(a, "asset_id", "id", "name", default=f"asset_{i+1}")))
            name = str(pick(a, "name", "label", "title", default=aid))
            kind = str(pick(a, "kind", "type", default="named"))
        else:
            continue
        rec = {"asset_id": aid, "name": name, "kind": kind}
        index.setdefault(name.strip().lower(), rec)
        index.setdefault(aid.lower(), rec)
    # A shipped asset map binds specific objects, not just roles: apply it last so
    # the confirmed label->asset relation wins over a role-level guess.
    by_id = {rec["asset_id"]: rec for rec in index.values()}
    for label, aid in object_asset_map(input_dir).items():
        if label not in index:
            index[label] = by_id.get(aid, {"asset_id": aid, "name": label, "kind": "named"})
    return index


def scope_scene(sc: dict, declared: dict) -> dict:
    """Mark the objects the case named as required, without deleting the rest.

    A figure-level `objects` list says which objects must be present, not that
    the rest of the material may be dropped: dropping them would be content loss
    (and invisible to a self-check that compares the scene to its own render).
    Named objects are tagged `in_scope` and drawn with an emphasis stroke; the
    check `content.declared_objects_present` still fails if one is missing."""
    want = pick(declared, "objects", "object_ids", "required_objects", "include",
                "keep_objects", "focus_objects", default=None)
    if not isinstance(want, list) or not want or not all(isinstance(w, str) for w in want):
        return sc
    keys = {w.strip().lower() for w in want if w.strip()}
    if not keys:
        return sc
    matched = 0
    for n in sc["nodes"]:
        label = n["label"].strip().lower()
        parts = {p.strip() for p in label.split(",")}
        if n["id"].strip().lower() in keys or label in keys or parts & keys:
            n["in_scope"] = True
            matched += 1
    sc["object_scope"] = {"declared": len(keys), "matched": matched}
    if not matched:
        sc["notes"].append("declared object list matched no object; kept the full material")
    return sc


# --------------------------------------------------------------------------- #
# figure discovery
# --------------------------------------------------------------------------- #
def figure_candidates(cand: list[Path], declared: list[dict], input_dir: Path,
                      case: dict | None = None) -> list[Path]:
    """Pick the files that are figure artwork, not assets or reference data.

    A series folder ships icon SVGs (sample_tube.svg, incubator.svg), an
    assets_map.json and a terms.csv next to the real figures. Treating those as
    artwork produced phantom panels and extra output files, so an asset/config
    file is excluded: a declared asset path, a file named as a declared asset, a
    JSON that is a mapping rather than a graph, or a table with no graph column."""
    asset_names: set[str] = set()
    asset_paths: set[str] = set()
    for a in declared_assets(case or {}, input_dir):
        if isinstance(a, str):
            asset_names.add(a.strip().lower())
            continue
        if not isinstance(a, dict):
            continue
        for k in ("asset_id", "id", "name", "label", "title"):
            v = a.get(k)
            if isinstance(v, str) and v.strip():
                asset_names.add(v.strip().lower())
        for k in ("path", "file", "src"):
            v = a.get(k)
            if isinstance(v, str) and v.strip():
                asset_paths.add(v.strip().lstrip("./").lower())
    out = []
    for p in cand:
        rel = str(p.relative_to(input_dir)).replace("\\", "/").lower()
        if rel in asset_paths or p.name.lower() in asset_paths:
            continue
        if p.stem.lower() in asset_names:
            continue
        suf = p.suffix.lower()
        if suf == ".json":
            # a config/mapping JSON (assets_map, style, glossary) is not a graph
            d = load_json(p)
            if isinstance(d, dict) and not any(
                    k in d for k in ("nodes", "objects", "entities", "edges", "links",
                                     "figures", "figure_list", "figs", "panels")):
                continue
        if suf in (".csv", ".tsv"):
            # a glossary (term, definition) is reference data, not a figure; a
            # node table carries a role/type column or a parent/source relation.
            try:
                with p.open(encoding="utf-8", errors="replace", newline="") as fh:
                    hdr = [c.strip().lower() for c in next(csv.reader(
                        fh, delimiter="\t" if suf == ".tsv" else ","), [])]
            except Exception:  # noqa: BLE001
                hdr = []
            if not any(re.search(r"parent|source|from|src|belongs|type|role|kind|category|class|group",
                                 h, re.I) for h in hdr):
                continue
        out.append(p)
    return out


def collect_figures(case: dict, input_dir: Path, task_text: str) -> tuple[list[dict], list[dict]]:
    """Return (scenes, declared) where declared mirrors the case's figure list."""
    declared = pick(case, "figures", "figure_list", "figs", "panels", "targets", default=[]) or []
    declared = [d for d in declared if isinstance(d, dict)] if isinstance(declared, list) else []
    scenes: list[dict] = []

    # 1) files explicitly named by the case
    parsed_cache: dict[str, list[dict]] = {}
    for i, d in enumerate(declared):
        rel = pick(d, "path", "file", "source_file", "input", "svg", "xml")
        fid = sanitize_id(str(pick(d, "figure_id", "id", "name", "slug", default=f"figure_{i+1:02d}")))
        if not rel:
            continue
        p = (input_dir / str(rel))
        if not p.exists():
            p2 = input_dir / "materials" / str(rel)
            p = p2 if p2.exists() else p
        if not p.exists():
            log("declared_figure_missing", figure=fid, path=str(rel))
            continue
        key = str(p)
        if key not in parsed_cache:
            parsed_cache[key] = parse_any(p)
        found = parsed_cache[key]
        # one declaration may name one figure inside a multi-figure file
        chosen = [sc for sc in found if sc["figure_id"] == fid] or found
        if len(declared) > 1 and len(chosen) == len(found) and len(found) > 1:
            chosen = [found[i]] if i < len(found) else []
        elif len(chosen) > 1 and len(declared) == 1:
            chosen = chosen
        for k, sc in enumerate(chosen):
            # Each declaration owns its own scene object; sharing one object would
            # make two declared figures collapse into a single output file.
            sc = json.loads(json.dumps(sc))
            if len(chosen) > 1:
                sc["figure_id"] = sanitize_id(f"{fid}_{sc['figure_id']}")
            else:
                sc["figure_id"] = fid
            sc["title"] = str(pick(d, "title", "caption", default="")) or sc["title"]
            sc["declared"] = d
            scenes.append(scope_scene(sc, d))

    # 2) otherwise sweep the input tree
    if not scenes:
        cand = []
        for root, dirs, files in os.walk(input_dir):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in
                       ("__pycache__", "node_modules", "output", "figures_rendered")]
            for f in files:
                p = Path(root) / f
                if p.suffix.lower() not in FIGURE_EXT:
                    continue
                if p.name.lower() in SKIP_NAMES:
                    continue
                if p.stat().st_size > 2_000_000:
                    continue
                cand.append(p)
        cand.sort(key=lambda p: str(p).lower())
        scene_files = figure_candidates(cand, declared, input_dir, case)
        for p in scene_files:
            for sc in parse_any(p):
                sc["figure_id"] = sanitize_id(sc["figure_id"])
                scenes.append(sc)

    # 3) de-duplicate ids, keep order
    seen: dict[str, int] = {}
    for sc in scenes:
        base = sc["figure_id"]
        if base in seen:
            seen[base] += 1
            sc["figure_id"] = f"{base}_{seen[base]}"
        else:
            seen[base] = 1
    return scenes, declared


# --------------------------------------------------------------------------- #
# style tokens
# --------------------------------------------------------------------------- #
DEFAULT_STYLE = {
    "style_id": "series-unified-v1",
    "canvas": {"width": 960, "height": 640, "margin": 32, "background": "#FFFFFF"},
    "font": {"family": "DejaVu Sans, Helvetica, Arial, sans-serif",
             "size_scale": {"title": 18, "node": 11, "node_dense": 9, "node_tiny": 7.5,
                            "edge": 9, "legend": 9},
             "weight": {"title": "600", "node": "400", "edge": "400"}},
    "stroke": {"node_width": 1.2, "edge_width": 1.2, "inhibition_width": 1.4,
               "outline": "#1F2933"},
    "shape": {"corner_radius": 6, "node_pad": {"x": 10, "y": 6},
              "min_node": {"w": 46, "h": 22}},
    "palette": {
        "gene": {"fill": "#DCEBF7", "stroke": "#2F6FA8"},
        "protein": {"fill": "#E4F0DA", "stroke": "#4E8A3E"},
        "enzyme": {"fill": "#E4F0DA", "stroke": "#4E8A3E"},
        "compound": {"fill": "#FBE7D2", "stroke": "#B8722B"},
        "cell": {"fill": "#F2E1EE", "stroke": "#8B4A78"},
        "tissue": {"fill": "#F2E1EE", "stroke": "#8B4A78"},
        "organ": {"fill": "#F2E1EE", "stroke": "#8B4A78"},
        "device": {"fill": "#E3E7EC", "stroke": "#4A5568"},
        "process": {"fill": "#EDEAF7", "stroke": "#5A4B9B"},
        "input": {"fill": "#E8F4F3", "stroke": "#2E7D77"},
        "output": {"fill": "#E8F4F3", "stroke": "#2E7D77"},
        "group": {"fill": "#F4F4F2", "stroke": "#6B6B63"},
        "object": {"fill": "#EEF1F4", "stroke": "#39434D"},
    },
    "edge": {"color": "#4A5568", "label_color": "#39434D", "arrow_size": 7},
}


def deep_merge(base: dict, over: dict) -> dict:
    out = json.loads(json.dumps(base))
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        elif v not in (None, ""):
            out[k] = v
    return out


def parse_style_hints(case: dict, task_text: str) -> dict:
    """Only explicit, quotable style facts from the case materials.

    The case's structured style block always wins over prose: a free-text hint
    like "use a serif font" must not overwrite the exact family the case named,
    or the figure disagrees with the specification it was handed."""
    hint: dict = {}
    declared = pick(case, "style", "theme", "style_rules", "design_tokens", "visual_style",
                    "reference_style", default=None)
    if isinstance(declared, dict):
        hint = _style_from_dict(declared)
    elif isinstance(declared, str) and declared.strip():
        hint = _style_from_text(declared)
    hint = deep_merge(_style_from_text(task_text), hint)
    hexes = sorted(set(re.findall(r"#[0-9A-Fa-f]{6}\b", task_text)))
    if hexes:
        hint.setdefault("_quoted_colors", hexes)
    fam = re.search(r"(?:字体|font(?: family)?)\s*[:：=]\s*([A-Za-z][A-Za-z0-9 ,._-]{2,40})",
                    task_text, re.I)
    if fam:
        hint.setdefault("font", {}).setdefault("family", fam.group(1).strip(" ,.;"))
    return hint


def _style_from_dict(d: dict) -> dict:
    out: dict = {}
    for key in ("palette", "colors", "colours"):
        v = d.get(key)
        if isinstance(v, dict):
            pal = {}
            for role, spec in v.items():
                # A role name the case invented ("reagent", "vessel") is a first-class
                # palette key, not an alias to collapse into "object": collapsing
                # overwrote entries and lost the confirmed colour. Known synonyms
                # still map to their canonical role.
                r = role
                low = str(role).strip().lower()
                if low not in SHAPE_FOR_ROLE and low not in DEFAULT_STYLE["palette"]:
                    for key, canon in ROLE_SYNONYMS:
                        if low == key:
                            r = canon
                            break
                    else:
                        r = low or "object"
                else:
                    r = low
                if isinstance(spec, str):
                    pal[r] = {"fill": spec, "stroke": DEFAULT_STYLE["stroke"]["outline"]}
                elif isinstance(spec, dict):
                    pal[r] = {"fill": spec.get("fill") or spec.get("background") or "#EEF1F4",
                              "stroke": spec.get("stroke") or spec.get("border")
                              or DEFAULT_STYLE["stroke"]["outline"]}
            if pal:
                out["palette"] = pal
    for key in ("font", "fonts", "typography"):
        v = d.get(key)
        if isinstance(v, dict):
            f = {}
            for k in ("family", "font_family"):
                if isinstance(v.get(k), str):
                    f["family"] = v[k]
            for k in ("size", "sizes", "size_scale"):
                if isinstance(v.get(k), dict):
                    f["size_scale"] = {kk: float(vv) for kk, vv in v[k].items() if _num(vv)}
            if f:
                out["font"] = f
    for key in ("canvas", "size", "canvas_size"):
        v = d.get(key)
        if isinstance(v, dict):
            c = {}
            for k in ("width", "height"):
                if _num(v.get(k)):
                    c[k] = _num(v[k])
            if c:
                out["canvas"] = c
    # A declared stroke table is a rule, not a hint: honour it or the figure
    # silently disagrees with the case's own numbers.
    v = d.get("stroke") or d.get("line") or d.get("lines")
    if isinstance(v, dict):
        st = {}
        for k, alias in (("node_width", ("node_width", "node", "shape_width")),
                         ("edge_width", ("edge_width", "edge", "link_width")),
                         ("inhibition_width", ("inhibition_width", "inhibition"))):
            for a in alias:
                if _num(v.get(a)):
                    st[k] = _num(v[a])
                    break
        for k in ("outline", "color", "node_stroke"):
            if isinstance(v.get(k), str):
                st["outline" if k != "color" else "edge_color"] = v[k]
        if st:
            out["stroke"] = st
    return out


def _style_from_text(text: str) -> dict:
    out: dict = {}
    if not text:
        return out
    m = re.search(r"(?:字[号体][大尺]?小?|font[- ]?size)\s*[:：=]?\s*(\d{1,2})\s*(?:pt|px)?", text, re.I)
    if m:
        s = float(m.group(1))
        out["font"] = {"size_scale": {"node": s, "title": round(s * 1.6, 1),
                                      "edge": max(7.0, round(s * 0.82, 1)),
                                      "legend": max(7.0, round(s * 0.82, 1))}}
    if re.search(r"无衬线|sans[- ]?serif", text, re.I):
        out.setdefault("font", {})["family"] = "DejaVu Sans, Helvetica, Arial, sans-serif"
    if re.search(r"衬线|serif", text, re.I) and "sans" not in text.lower():
        out.setdefault("font", {})["family"] = "DejaVu Serif, Times New Roman, serif"
    return out


def build_tokens(case: dict, task_text: str, existing: dict | None) -> tuple[dict, str]:
    if existing:
        # Accept a confirmed style.json in any of the shapes a case ships
        # (palette/colors, font/typography, stroke/line); normalize before merging
        # so a real input file is not silently ignored for using a different key.
        existing = deep_merge(existing, _style_from_dict(existing))
        base = deep_merge(DEFAULT_STYLE, existing)
        base["_quoted_colors"] = existing.get("_quoted_colors", [])
        # A reused token set already carries the series' confirmed canvas. That is a
        # declared rule, so the dense auto-scale must not rewrite it — otherwise the
        # new figure in an extend run silently grows and the series canvas stops
        # matching what was already confirmed.
        if isinstance(existing.get("canvas"), dict) and existing["canvas"].get("width") \
                and existing["canvas"].get("height"):
            base["_canvas_declared"] = True
            base["_canvas_declared_size"] = {"width": float(existing["canvas"]["width"]),
                                             "height": float(existing["canvas"]["height"])}
        return base, f"reused:{existing.get('style_id', 'existing')}"
    hint = parse_style_hints(case, task_text)
    quoted = hint.pop("_quoted_colors", []) or []
    explicit_roles = set(hint.get("palette", {}).keys())
    tokens = deep_merge(DEFAULT_STYLE, hint)

    # A case that names its sizes names all of them; keep its ladder closed so the
    # figure cannot show a size the case never allowed.
    declared_sizes = (hint.get("font") or {}).get("size_scale") or {}
    if declared_sizes:
        tokens["font"]["size_scale"] = {k: float(v) for k, v in declared_sizes.items()}
        tokens["font"]["_tiers_from_case"] = sorted(set(declared_sizes))
    if (hint.get("canvas") or {}).get("width") and (hint.get("canvas") or {}).get("height"):
        tokens["_canvas_declared"] = True
        tokens["_canvas_declared_size"] = {"width": float(hint["canvas"]["width"]),
                                           "height": float(hint["canvas"]["height"])}
    # A case that names node and edge width but not inhibition still means one
    # width family; inheriting the edge width beats inventing a third number.
    if (hint.get("stroke") or {}).get("edge_width") and \
            "inhibition_width" not in (hint.get("stroke") or {}):
        tokens["stroke"]["inhibition_width"] = float(hint["stroke"]["edge_width"])

    # A quoted palette fills only the roles the case did not name explicitly; an
    # explicit role→color table always wins, otherwise the same role would shift
    # color between runs.
    if quoted:
        roles = [r for r in tokens["palette"].keys() if r not in explicit_roles]
        if roles:
            for i, hexv in enumerate(quoted):
                role = roles[i % len(roles)]
                tokens["palette"][role] = {"fill": hexv, "stroke": shade(hexv, -0.35)}
        tokens["_quoted_colors"] = quoted
        tokens["_quoted_unused"] = quoted[len(roles):] if len(quoted) > len(roles) else []
    tokens["style_id"] = sanitize_id(f"series-{pick(case, 'case_id', 'id', default='case')}-v1")
    return tokens, "derived:case+task"


def shade(hexv: str, factor: float) -> str:
    try:
        h = hexv.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except (ValueError, IndexError):
        return DEFAULT_STYLE["stroke"]["outline"]
    def f(c):
        v = c + (255 - c) * factor if factor > 0 else c * (1 + factor)
        return max(0, min(255, int(round(v))))
    return "#%02X%02X%02X" % (f(r), f(g), f(b))


# --------------------------------------------------------------------------- #
# layout
# --------------------------------------------------------------------------- #
def text_width(s: str, size: float) -> float:
    w = 0.0
    for ch in s:
        w += size * (1.0 if ord(ch) > 0x2E80 else 0.56)
    return w


def display_text(label: str, max_w: float = 0.0, size: float = 0.0, max_lines: int = 2) -> str:
    """KEGG packs every alias into one entry name ("RASGRF1, CDC25, ..., ras-GRF1").
    Show the whole string when it fits in max_lines; otherwise show the leading
    symbol, which is what KEGG's own map draws. The full string always stays on
    data-label and <title>, so nothing is lost from the data."""
    text = str(label or "")
    if not max_w or not size:
        return text.split(",")[0].strip() or text
    if len(wrap(text, max_w, size)) <= max_lines:
        return text
    return text.split(",")[0].strip() or text


def wrap(label: str, max_w: float, size: float, max_lines: int = 0) -> list[str]:
    """Wrap to the box width. Never truncates: a long name shrinks instead of
    losing characters, because a cut label is a content change."""
    if not label:
        return []
    if text_width(label, size) <= max_w:
        return [label]
    lines, cur = [], ""
    for ch in label:
        if text_width(cur + ch, size) > max_w and cur:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def fit_label(label: str, max_w: float, base: float, max_h: float,
              tiers: list[float] | None = None) -> tuple[list[str], float]:
    """Fit a label without losing characters. Size snaps to a declared tier, so a
    dense series still shows one type scale instead of arbitrary font sizes."""
    ladder = tiers or [base]
    for size in ladder:
        lines = wrap(label, max_w, size)
        if len(lines) * (size + 3) <= max_h and all(text_width(l, size) <= max_w for l in lines):
            return lines, size
    size = min(ladder)
    return wrap(label, max_w, size), size


def overlap_pairs(nodes: list[dict]) -> list[tuple[int, int]]:
    out = []
    for i in range(len(nodes)):
        a = nodes[i]
        for j in range(i + 1, len(nodes)):
            b = nodes[j]
            dx = abs(a["x"] - b["x"])
            dy = abs(a["y"] - b["y"])
            if dx < (a["w"] + b["w"]) / 2 - 0.5 and dy < (a["h"] + b["h"]) / 2 - 0.5:
                out.append((i, j))
    return out


def relax_overlaps(sc: dict, tokens: dict, rounds: int = 60) -> int:
    """Deterministic separation pass: keep the source's relative placement, but
    stop boxes from sitting on each other. Bounded rounds, stable order, no RNG."""
    nodes = sc["nodes"]
    if len(nodes) < 2:
        return 0
    cw = float(sc["canvas"]["width"]); ch = float(sc["canvas"]["height"])
    m = float(tokens["canvas"]["margin"])
    before = len(overlap_pairs(nodes))
    for _ in range(rounds):
        pairs = overlap_pairs(nodes)
        if not pairs:
            break
        moved = False
        for i, j in pairs:
            a, b = nodes[i], nodes[j]
            dx = b["x"] - a["x"]; dy = b["y"] - a["y"]
            need_x = (a["w"] + b["w"]) / 2 - abs(dx) + 1.0
            need_y = (a["h"] + b["h"]) / 2 - abs(dy) + 1.0
            if need_x <= 0 or need_y <= 0:
                continue
            # push along the axis that needs the least travel
            if need_y <= need_x:
                s = 1.0 if dy >= 0 else -1.0
                if dy == 0:
                    s = 1.0
                a["y"] -= s * need_y / 2; b["y"] += s * need_y / 2
            else:
                s = 1.0 if dx >= 0 else -1.0
                if dx == 0:
                    s = 1.0
                a["x"] -= s * need_x / 2; b["x"] += s * need_x / 2
            moved = True
        for n in nodes:
            n["x"] = min(max(n["x"], m + n["w"] / 2), cw - m - n["w"] / 2)
            n["y"] = min(max(n["y"], m + 34 + n["h"] / 2), ch - m - n["h"] / 2)
        if not moved:
            break
    after = len(overlap_pairs(nodes))
    for n in nodes:
        n["x"], n["y"] = round(n["x"], 2), round(n["y"], 2)
    sc["overlaps_before"] = before
    sc["overlaps_after"] = after
    return after


def layout(scenes: list[dict], tokens: dict) -> dict:
    cw = float(tokens["canvas"]["width"]); ch = float(tokens["canvas"]["height"])
    # A source SVG carries a fill per object, not a semantic role. When the series'
    # palette already assigns that fill to a role, reuse that role so the same
    # object keeps its role palette and shape across the series instead of
    # falling back to the generic "object" style.
    fill_to_role: dict[str, str] = {}
    for role, spec in (tokens.get("palette") or {}).items():
        f = str((spec or {}).get("fill", "")).strip().lower()
        if f:
            fill_to_role.setdefault(f, role)
    for sc in scenes:
        for n in sc["nodes"]:
            if n.get("role") not in ("object", "", None):
                continue
            sf = str((n.get("extra") or {}).get("source_fill", "")).strip().lower()
            if sf in fill_to_role:
                n["role"] = fill_to_role[sf]
    margin = float(tokens["canvas"]["margin"])
    size = float(tokens["font"]["size_scale"]["node"])
    pad = tokens["shape"]["node_pad"]
    minw = float(tokens["shape"]["min_node"]["w"]); minh = float(tokens["shape"]["min_node"]["h"])

    for sc in scenes:
        nodes = sc["nodes"]
        if not nodes:
            continue
        # node sizes from label extents when the source gave none; a long label
        # grows its box rather than being cut
        for n in nodes:
            if n["w"] is None or n["h"] is None:
                sc_ = tokens["font"]["size_scale"]
                ladder = sorted({float(sc_["node"]), float(sc_.get("node_dense", sc_["node"])),
                                 float(sc_.get("node_tiny", sc_["node"]))}, reverse=True)
                lines, lsize = fit_label(display_text(n["label"] or n["id"]), 190, size, 60, ladder)
                w = max(minw, max([text_width(l, lsize) for l in lines] or [minw]) + 2 * pad["x"])
                h = max(minh, len(lines) * (lsize + 4) + 2 * pad["y"])
                n["w"] = n["w"] or w
                n["h"] = n["h"] or h
                n["label_size"] = lsize
        have_pos = all(n["x"] is not None and n["y"] is not None for n in nodes)
        if have_pos:
            xs = [n["x"] for n in nodes]; ys = [n["y"] for n in nodes]
            sx = [n["w"] / 2 for n in nodes]; sy = [n["h"] / 2 for n in nodes]
            x0, x1 = min(x - s for x, s in zip(xs, sx)), max(x + s for x, s in zip(xs, sx))
            y0, y1 = min(y - s for y, s in zip(ys, sy)), max(y + s for y, s in zip(ys, sy))
            aw, ah = max(1.0, x1 - x0), max(1.0, y1 - y0)
            avail_w, avail_h = cw - 2 * margin, ch - 2 * margin - 34
            k = min(avail_w / aw, avail_h / ah)
            # A sparse scene (a scoped 2-object figure) would otherwise blow its few
            # boxes up to fill the canvas. Cap the growth; the free space stays empty.
            k = min(k, 2.2)
            for n in nodes:
                n["x"] = margin + (n["x"] - x0) * k + (avail_w - aw * k) / 2
                n["y"] = margin + 34 + (n["y"] - y0) * k + (avail_h - ah * k) / 2
                n["w"] = max(minw, n["w"] * k)
                n["h"] = max(minh, n["h"] * k)
            sc["layout"] = "preserved-from-source"
        else:
            # deterministic layered grid: role bands left→right, stable label order
            order = ["input", "gene", "protein", "enzyme", "compound", "cell", "tissue",
                     "organ", "device", "process", "output", "group", "object"]
            nodes.sort(key=lambda n: (order.index(n["role"]) if n["role"] in order else 99,
                                      n["label"]))
            cols = max(1, int(math.ceil(math.sqrt(len(nodes)))))
            rows = int(math.ceil(len(nodes) / cols))
            cell_w = (cw - 2 * margin) / cols
            cell_h = (ch - 2 * margin - 34) / max(1, rows)
            for i, n in enumerate(nodes):
                r, c = divmod(i, cols)
                n["x"] = margin + cell_w * (c + 0.5)
                n["y"] = margin + 34 + cell_h * (r + 0.5)
                n["w"] = min(n["w"], cell_w - 16)
                n["h"] = min(n["h"], cell_h - 12)
            sc["layout"] = "deterministic-grid"
        sc["canvas"] = {"width": cw, "height": ch}
        for n in nodes:
            n["x"], n["y"] = round(n["x"], 2), round(n["y"], 2)
            n["w"], n["h"] = round(float(n["w"]), 2), round(float(n["h"]), 2)
            n.setdefault("shape", SHAPE_FOR_ROLE.get(n["role"], "roundrect"))
        # One role, one shape: a source SVG may draw two same-role objects with
        # different primitives (a pill and a box); the unified series keeps the
        # role's canonical shape so role->appearance never drifts. Only SVG-parsed
        # shapes are normalized; a shape the case declared explicitly is kept.
        for n in nodes:
            if (n.get("extra") or {}).get("source_fill") is None:
                continue
            if n.get("shape") not in (None, "text"):
                n["shape"] = SHAPE_FOR_ROLE.get(n["role"], "roundrect")
        relax_overlaps(sc, tokens, rounds=200)
        # bounded escalation: shrink oversized boxes and re-run, at most twice.
        # A declared canvas is a case rule, so the boxes give way, not the canvas.
        for _ in range(2):
            if not sc.get("overlaps_after"):
                break
            scale = math.sqrt(max(0.25, min(1.0, (cw * ch) /
                                           max(1.0, sum(n["w"] * n["h"] for n in nodes) * 3.2))))
            if scale >= 1.0:
                break
            for n in nodes:
                n["w"] = max(float(tokens["shape"]["min_node"]["w"]), n["w"] * scale)
                n["h"] = max(float(tokens["shape"]["min_node"]["h"]), n["h"] * scale)
            relax_overlaps(sc, tokens, rounds=200)
            sc["overlaps_after_shrink"] = sc.get("overlaps_after")
    return tokens


# --------------------------------------------------------------------------- #
# render: SVG
# --------------------------------------------------------------------------- #
def esc(s: str) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def clip_to_box(n: dict, tx: float, ty: float) -> tuple[float, float]:
    cx, cy, w, h = n["x"], n["y"], n["w"], n["h"]
    dx, dy = tx - cx, ty - cy
    if dx == 0 and dy == 0:
        return cx, cy
    hw, hh = w / 2 + 2, h / 2 + 2
    if n["shape"] in ("circle", "ellipse"):
        d = math.hypot(dx / hw, dy / hh) or 1
        return cx + dx / d, cy + dy / d
    k = min(hw / abs(dx) if dx else 1e9, hh / abs(dy) if dy else 1e9)
    return cx + dx * k, cy + dy * k


def label_ladder(tokens: dict, n: dict | None = None) -> list[float]:
    """Allowed label sizes: the node size the node was fitted at, then the
    declared dense/tiny tiers. Never a free-floating size."""
    sc = tokens["font"]["size_scale"]
    vals = {float(sc["node"]), float(sc.get("node_dense", sc["node"])),
            float(sc.get("node_tiny", sc["node"]))}
    if n and n.get("label_size"):
        vals.add(float(n["label_size"]))
    return sorted(vals, reverse=True)


def asset_for_node(n: dict, bindings: dict | None) -> dict | None:
    """The declared asset bound to a node: by role first, then by label/id.

    A shipped asset map binds concrete objects (GeneA -> sample_tube), a case may
    bind a whole role. Checking label/id after role lets both shapes resolve, and
    the renderer and the map use this one lookup so they cannot disagree."""
    b = bindings or {}
    return (b.get(str(n["role"]).lower())
            or b.get(str(n["label"]).strip().lower())
            or b.get(str(n["id"]).lower()))


def node_svg(n: dict, tokens: dict, bindings: dict | None = None) -> str:
    pal = tokens["palette"].get(n["role"]) or tokens["palette"]["object"]
    st = tokens["stroke"]
    size = float(tokens["font"]["size_scale"]["node"])
    fam = tokens["font"]["family"]
    x, y, w, h = n["x"], n["y"], n["w"], n["h"]
    shape = n["shape"]
    common = (f'fill="{pal["fill"]}" stroke="{pal["stroke"]}" stroke-width="{st["node_width"]}"')
    if n.get("in_scope"):
        # A named object is emphasised, not isolated: it keeps its role palette and
        # only takes the heavier width family, so the series stays one system.
        common = (f'fill="{pal["fill"]}" stroke="{pal["stroke"]}" '
                  f'stroke-width="{st["inhibition_width"]}"')
    out = []
    asset = asset_for_node(n, bindings)
    a = (f' data-node-id="{esc(n["id"])}" data-label="{esc(n["label"])}" data-role="{esc(n["role"])}"'
         + (' data-in-scope="1"' if n.get("in_scope") else "")
         + (f' data-asset="{esc(asset["asset_id"])}"' if asset else ""))
    if shape == "circle":
        out.append(f'<circle{a} cx="{x}" cy="{y}" r="{w/2:.2f}" {common}/>')
    elif shape == "ellipse":
        out.append(f'<ellipse{a} cx="{x}" cy="{y}" rx="{w/2:.2f}" ry="{h/2:.2f}" {common}/>')
    elif shape == "parallelogram":
        s = min(12.0, w * 0.18)
        pts = f"{x-w/2+s:.2f},{y-h/2:.2f} {x+w/2:.2f},{y-h/2:.2f} {x+w/2-s:.2f},{y+h/2:.2f} {x-w/2:.2f},{y+h/2:.2f}"
        out.append(f'<polygon{a} points="{pts}" {common}/>')
    elif shape == "rect":
        out.append(f'<rect{a} x="{x-w/2:.2f}" y="{y-h/2:.2f}" width="{w:.2f}" height="{h:.2f}" {common}/>')
    else:
        r = min(float(tokens["shape"]["corner_radius"]), h / 2)
        out.append(f'<rect{a} x="{x-w/2:.2f}" y="{y-h/2:.2f}" width="{w:.2f}" height="{h:.2f}" '
                   f'rx="{r:.2f}" ry="{r:.2f}" {common}/>')
    if asset:
        # Draw the declared asset as a small marker in the box's top-left corner, so
        # the asset the case named is visibly carried on the object, not just counted.
        ms = min(6.0, h * 0.3)
        out.append(f'<rect data-asset-marker="{esc(asset["asset_id"])}" x="{x-w/2+2:.2f}" '
                   f'y="{y-h/2+2:.2f}" width="{ms:.2f}" height="{ms:.2f}" rx="1" '
                   f'fill="{pal["stroke"]}" stroke="none"/>')
    lines, lsize = fit_label(display_text(n["label"]), max(10.0, w - 8), n.get("label_size") or size,
                             max(8.0, h - 4), label_ladder(tokens, n))
    lh = lsize + 3
    y0 = y - (len(lines) - 1) * lh / 2 + lsize * 0.35
    for i, line in enumerate(lines):
        out.append(f'<text x="{x:.2f}" y="{y0 + i*lh:.2f}" text-anchor="middle" '
                   f'font-family="{esc(fam)}" font-size="{lsize}" '
                   f'fill="{tokens["edge"]["label_color"]}">'
                   f'{esc(line)}</text>')
    out.append(f'<title>{esc(n["label"])}</title>')
    return "".join(out)


def edge_svg(e: dict, by_id: dict, tokens: dict, bindings: dict | None = None) -> str:
    a, b = by_id.get(e["source"]), by_id.get(e["target"])
    if not a or not b or a is b:
        return ""
    x1, y1 = clip_to_box(a, b["x"], b["y"])
    x2, y2 = clip_to_box(b, a["x"], a["y"])
    st = tokens["stroke"]; ec = tokens["edge"]
    width = st["inhibition_width"] if e["kind"] == "inhibition" else st["edge_width"]
    marker = "url(#tee)" if e["kind"] == "inhibition" else (
        "url(#arrow)" if e["kind"] == "activation" else "")
    dash = ' stroke-dasharray="4 3"' if e["kind"] == "plain" and not e["label"] else ""
    asset = (bindings or {}).get(str(e["kind"]).lower())
    extra = f' data-asset="{esc(asset["asset_id"])}"' if asset else ""
    out = [f'<line data-edge="1" data-kind="{e["kind"]}" data-source="{esc(e["source"])}" '
           f'data-target="{esc(e["target"])}"{extra} x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
           f'stroke="{ec["color"]}" stroke-width="{width}"{dash} '
           f'marker-end="{marker}" fill="none"/>']
    if e["label"]:
        size = float(tokens["font"]["size_scale"]["edge"])
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        out.append(f'<text data-edge-label="1" x="{mx:.2f}" y="{my - 4:.2f}" text-anchor="middle" '
                   f'font-family="{esc(tokens["font"]["family"])}" font-size="{size}" '
                   f'fill="{ec["label_color"]}">{esc(e["label"])}</text>')
    return "".join(out)


def legend_svg(tokens: dict, roles: list[str], x: float, y: float) -> str:
    size = float(tokens["font"]["size_scale"]["legend"])
    out = [f'<g data-role="__legend">']
    for i, role in enumerate(roles):
        pal = tokens["palette"].get(role) or tokens["palette"]["object"]
        yy = y + i * (size + 6)
        out.append(f'<rect x="{x:.2f}" y="{yy - size + 2:.2f}" width="{size}" height="{size}" '
                   f'rx="2" fill="{pal["fill"]}" stroke="{pal["stroke"]}" stroke-width="1"/>')
        out.append(f'<text data-role="__legend-item" x="{x + size + 5:.2f}" y="{yy:.2f}" '
                   f'font-family="{esc(tokens["font"]["family"])}" '
                   f'font-size="{size}" fill="{tokens["edge"]["label_color"]}">{esc(role)}</text>')
    out.append("</g>")
    return "".join(out)


def render_svg(sc: dict, tokens: dict, path: Path, bindings: dict | None = None) -> dict:
    cw, ch = sc["canvas"]["width"], sc["canvas"]["height"]
    bg = tokens["canvas"]["background"]
    title = sc.get("title") or sc["figure_id"]
    tsize = float(tokens["font"]["size_scale"]["title"])
    by_id = {n["id"]: n for n in sc["nodes"]}
    body = [f'<rect data-role="__bg" x="0" y="0" width="{cw}" height="{ch}" fill="{bg}"/>']
    body.append(f'<text data-role="__title" x="{float(tokens["canvas"]["margin"])}" y="24" '
                f'font-family="{esc(tokens["font"]["family"])}" font-size="{tsize}" '
                f'font-weight="{tokens["font"]["weight"]["title"]}" '
                f'fill="{tokens["edge"]["label_color"]}">{esc(title)}</text>')
    for e in sc["edges"]:
        body.append(edge_svg(e, by_id, tokens, bindings))
    for n in sc["nodes"]:
        body.append(node_svg(n, tokens, bindings))
    roles = []
    for n in sc["nodes"]:
        if n["role"] not in roles:
            roles.append(n["role"])
    body.append(legend_svg(tokens, roles, cw - 140, ch - 14 - len(roles) * 15))
    ac = tokens["edge"]["color"]
    asz = tokens["edge"]["arrow_size"]
    svg = (
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{cw}" height="{ch}" '
        f'viewBox="0 0 {cw} {ch}" data-style-id="{esc(tokens["style_id"])}" '
        f'data-figure-id="{esc(sc["figure_id"])}">\n'
        f'<defs>\n'
        f'<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="{asz}" '
        f'markerHeight="{asz}" orient="auto-start-reverse">'
        f'<path d="M 0 0 L 10 5 L 0 10 z" fill="{ac}"/></marker>\n'
        f'<marker id="tee" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="{asz}" '
        f'markerHeight="{asz}" orient="auto-start-reverse">'
        f'<path d="M 8 1 L 8 9" stroke="{ac}" stroke-width="2" fill="none"/></marker>\n'
        f'</defs>\n'
        + "\n".join(body) + "\n</svg>\n")
    path.write_text(svg, encoding="utf-8")
    return {"path": str(path), "bytes": len(svg.encode("utf-8"))}


# --------------------------------------------------------------------------- #
# render: PNG preview
# --------------------------------------------------------------------------- #
def render_png(sc: dict, tokens: dict, path: Path, bindings: dict | None = None) -> dict:
    """Same scene, same tokens, second renderer. Honest about absence."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Circle, Ellipse, FancyBboxPatch, Polygon, Rectangle
    except Exception as exc:  # noqa: BLE001
        return {"path": None, "backend": None, "reason": f"matplotlib unavailable: {exc}"}
    cw, ch = sc["canvas"]["width"], sc["canvas"]["height"]
    dpi = 150
    fig = plt.figure(figsize=(cw / dpi, ch / dpi), dpi=dpi,
                     facecolor=tokens["canvas"]["background"])
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, cw); ax.set_ylim(ch, 0); ax.axis("off")
    # The token's family may be a serif name. Setting sans-serif to a serif name
    # silently substitutes a different face; pick the general family that matches.
    fam = tokens["font"]["family"]
    generic = "serif" if any("serif" in f.strip().lower() and "sans" not in f.strip().lower()
                             for f in fam.split(",")) else "sans-serif"
    try:
        plt.rcParams["font.family"] = generic
        plt.rcParams[f"font.{generic}"] = [f.strip() for f in fam.split(",")]
    except Exception:  # noqa: BLE001
        pass
    by_id = {n["id"]: n for n in sc["nodes"]}
    for e in sc["edges"]:
        a, b = by_id.get(e["source"]), by_id.get(e["target"])
        if not a or not b or a is b:
            continue
        x1, y1 = clip_to_box(a, b["x"], b["y"])
        x2, y2 = clip_to_box(b, a["x"], a["y"])
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>" if e["kind"] == "activation" else "-",
                                    color=tokens["edge"]["color"],
                                    lw=tokens["stroke"]["edge_width"], shrinkA=0, shrinkB=0))
        if e["label"]:
            ax.text((x1 + x2) / 2, (y1 + y2) / 2 - 4, e["label"], ha="center", va="center",
                    fontsize=float(tokens["font"]["size_scale"]["edge"]),
                    color=tokens["edge"]["label_color"])
    for n in sc["nodes"]:
        pal = tokens["palette"].get(n["role"]) or tokens["palette"]["object"]
        x, y, w, h = n["x"], n["y"], n["w"], n["h"]
        kw = dict(facecolor=pal["fill"], edgecolor=pal["stroke"],
                  linewidth=tokens["stroke"]["node_width"])
        if n["shape"] == "circle":
            p = Circle((x, y), w / 2, **kw)
        elif n["shape"] == "ellipse":
            p = Ellipse((x, y), w, h, **kw)
        elif n["shape"] == "parallelogram":
            s = min(12.0, w * 0.18)
            p = Polygon([(x - w / 2 + s, y - h / 2), (x + w / 2, y - h / 2),
                         (x + w / 2 - s, y + h / 2), (x - w / 2, y + h / 2)], closed=True, **kw)
        elif n["shape"] == "rect":
            p = Rectangle((x - w / 2, y - h / 2), w, h, **kw)
        else:
            r = min(float(tokens["shape"]["corner_radius"]), h / 2)
            p = FancyBboxPatch((x - w / 2 + r, y - h / 2 + r), max(1.0, w - 2 * r),
                               max(1.0, h - 2 * r), boxstyle=f"round,pad={r}", **kw)
        ax.add_patch(p)
        if asset_for_node(n, bindings):
            ms = min(6.0, h * 0.3)
            ax.add_patch(Rectangle((x - w / 2 + 2, y - h / 2 + 2), ms, ms,
                                   facecolor=pal["stroke"], edgecolor="none"))
        size = float(tokens["font"]["size_scale"]["node"])
        lines, lsize = fit_label(display_text(n["label"]), max(10.0, w - 8),
                                 n.get("label_size") or size, max(8.0, h - 4),
                                 label_ladder(tokens, n))
        lh = lsize + 3
        y0 = y - (len(lines) - 1) * lh / 2 + lsize * 0.35
        for i, line in enumerate(lines):
            ax.text(x, y0 + i * lh, line, ha="center", va="center", fontsize=lsize * 0.9,
                    color=tokens["edge"]["label_color"])
    # Legend from the same tokens, so the PNG carries the same reading of the series.
    roles = []
    for n in sc["nodes"]:
        if n["role"] not in roles:
            roles.append(n["role"])
    lsize = float(tokens["font"]["size_scale"]["legend"])
    lx = cw - 140
    ly = ch - 14 - len(roles) * 15
    for i, role in enumerate(roles):
        pal = tokens["palette"].get(role) or tokens["palette"]["object"]
        yy = ly + i * (lsize + 6)
        ax.add_patch(Rectangle((lx, yy - lsize + 2), lsize, lsize, facecolor=pal["fill"],
                               edgecolor=pal["stroke"], linewidth=1))
        ax.text(lx + lsize + 5, yy, role, ha="left", va="center", fontsize=lsize,
                color=tokens["edge"]["label_color"])
    ax.text(float(tokens["canvas"]["margin"]), 24, sc.get("title") or sc["figure_id"],
            fontsize=float(tokens["font"]["size_scale"]["title"]) * 0.78, va="center",
            color=tokens["edge"]["label_color"])
    try:
        fig.savefig(path, dpi=dpi, facecolor=tokens["canvas"]["background"])
        plt.close(fig)
    except Exception as exc:  # noqa: BLE001
        try:
            plt.close(fig)
        except Exception:  # noqa: BLE001
            pass
        return {"path": None, "backend": "matplotlib", "reason": f"savefig failed: {exc}"}
    return {"path": str(path), "backend": "matplotlib", "bytes": path.stat().st_size}


# --------------------------------------------------------------------------- #
# verification: produced SVG vs scene graph
# --------------------------------------------------------------------------- #
NODE_TAG = re.compile(r'<(circle|ellipse|polygon|rect)\b([^>]*data-node-id="[^"]*"[^>]*)/>', re.I)


def read_svg_nodes(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8", errors="replace")
    nodes, edges, fills, sizes, fams, widths = {}, 0, set(), set(), set(), set()
    for tag, a in NODE_TAG.findall(raw):
        d = attrs(a)
        nodes[d.get("data-node-id")] = {"label": d.get("data-label", ""),
                                        "role": d.get("data-role", ""),
                                        "tag": tag.lower(), "fill": d.get("fill", ""),
                                        "stroke": d.get("stroke", "")}
        if d.get("fill"):
            fills.add(d["fill"].upper())
        if d.get("stroke"):
            fills.add(d["stroke"].upper())
        if d.get("stroke-width"):
            widths.add(d["stroke-width"])
    for m in re.finditer(r"<line\b([^>]*)/>", raw):
        d = attrs(m.group(1))
        if d.get("data-edge"):
            edges += 1
            if d.get("stroke"):
                fills.add(d["stroke"].upper())
            if d.get("stroke-width"):
                widths.add(d["stroke-width"])
    for a in re.findall(r"<text\b([^>]*)>", raw):
        d = attrs(a)
        if d.get("data-role") in ("__legend", "__title") or d.get("data-edge-label"):
            continue
        if d.get("font-size"):
            sizes.add(d["font-size"])
        if d.get("font-family"):
            fams.add(d["font-family"])
    return {"nodes": nodes, "edges": edges, "colors": fills, "sizes": sizes, "families": fams,
            "widths": widths}


def verify(scenes: list[dict], produced: list[dict], tokens: dict) -> dict:
    checks: list[dict] = []
    pal_colors = set()
    for spec in tokens["palette"].values():
        pal_colors.add(spec["fill"].upper()); pal_colors.add(spec["stroke"].upper())
    pal_colors.add(tokens["stroke"]["outline"].upper())
    pal_colors.add(tokens["edge"]["color"].upper())
    pal_colors.add(tokens["edge"]["label_color"].upper())
    bg = tokens["canvas"]["background"].upper()
    size_scale = {str(float(v)) for v in tokens["font"]["size_scale"].values()}
    width_set = {str(float(tokens["stroke"]["node_width"])),
                 str(float(tokens["stroke"]["edge_width"])),
                 str(float(tokens["stroke"]["inhibition_width"]))}

    all_colors: set[str] = set()
    all_sizes: set[str] = set()
    all_fams: set[str] = set()
    all_widths: set[str] = set()
    per_figure = []

    for sc, prod in zip(scenes, produced):
        got = read_svg_nodes(Path(prod["svg"]))
        expected = {n["id"]: n for n in sc["nodes"]}
        missing = [i for i in expected if i not in got["nodes"]]
        extra = [i for i in got["nodes"] if i not in expected]
        label_mismatch = [i for i in expected if i in got["nodes"]
                          and got["nodes"][i]["label"] != expected[i]["label"]]
        role_mismatch = [i for i in expected if i in got["nodes"]
                         and got["nodes"][i]["role"] != expected[i]["role"]]
        exp_edges = len([e for e in sc["edges"] if e["source"] in expected and e["target"] in expected
                         and e["source"] != e["target"]])
        per_figure.append({
            "figure_id": sc["figure_id"],
            "nodes_expected": len(expected),
            "nodes_present": len(got["nodes"]),
            "node_ids_missing": missing,
            "node_ids_unexpected": extra,
            "label_text_changed": label_mismatch,
            "role_changed": role_mismatch,
            "edges_expected": exp_edges,
            "edges_present": got["edges"],
            "edge_count_match": exp_edges == got["edges"],
            "edges_in_source": sc.get("source_edges"),
            "unresolved_source_lines": sc.get("unresolved_lines", 0),
            "source_edges_kept": (sc.get("unresolved_lines", 0) == 0
                                  if sc.get("source_edges") is not None else None),
            "layout": sc.get("layout"),
            "svg": prod["svg"],
        })
        all_colors |= got["colors"]; all_sizes |= got["sizes"]
        all_fams |= got["families"]; all_widths |= got["widths"]

    def add(name, ok, detail, dimension):
        checks.append({"check": name, "ok": bool(ok), "dimension": dimension, "detail": detail})

    add("content.node_count_preserved",
        all(f["nodes_expected"] == f["nodes_present"] and not f["node_ids_missing"]
            and not f["node_ids_unexpected"] for f in per_figure),
        [{f["figure_id"]: {"missing": f["node_ids_missing"], "unexpected": f["node_ids_unexpected"]}}
         for f in per_figure], "content_preserved")
    add("content.label_text_verbatim",
        all(not f["label_text_changed"] for f in per_figure),
        {f["figure_id"]: f["label_text_changed"] for f in per_figure}, "content_preserved")
    add("content.edge_count_preserved",
        all(f["edge_count_match"] for f in per_figure),
        {f["figure_id"]: [f["edges_expected"], f["edges_present"]] for f in per_figure},
        "content_preserved")
    # Comparing the scene to its own render passes when the parser dropped the
    # relation before either saw it; this one goes back to the source material.
    add("content.source_edges_accounted",
        all(f["source_edges_kept"] is not False for f in per_figure),
        {f["figure_id"]: {"in_source": f["edges_in_source"],
                          "unresolved": f["unresolved_source_lines"]} for f in per_figure},
        "content_preserved")
    add("content.roles_preserved",
        all(not f["role_changed"] for f in per_figure),
        {f["figure_id"]: f["role_changed"] for f in per_figure}, "content_preserved")
    # A case that names the objects a figure must carry is checked against the
    # delivered figure, not against the scene we built from it: the named object
    # has to be in the file the evaluator reads.
    scope_detail = {}
    scope_ok = True
    for sc, prod in zip(scenes, produced):
        want = pick(sc.get("declared") or {}, "objects", "object_ids", "required_objects",
                    "include", "keep_objects", "focus_objects", default=None)
        if not isinstance(want, list) or not want:
            continue
        got = read_svg_nodes(Path(prod["svg"]))["nodes"]
        labels = {str(v["label"]).strip().lower() for v in got.values()}
        ids = {str(k).strip().lower() for k in got}
        missing = [str(w) for w in want
                   if str(w).strip().lower() not in labels and str(w).strip().lower() not in ids]
        scope_detail[sc["figure_id"]] = {"declared": len(want), "missing": missing}
        scope_ok = scope_ok and not missing
    add("content.declared_objects_present", scope_ok,
        scope_detail or {"note": "no figure declared an explicit object list"}, "content_preserved")

    off_palette = sorted(c for c in all_colors if c not in pal_colors and c != bg)
    add("style.palette_closed", not off_palette, {"off_palette": off_palette,
                                                 "palette_size": len(pal_colors)}, "style_unified")
    add("style.font_family_single", len(all_fams) == 1, {"families": sorted(all_fams)},
        "style_unified")
    off_scale = sorted(s for s in all_sizes if s not in size_scale)
    add("style.font_size_scale_only", not off_scale,
        {"off_scale": off_scale, "scale": sorted(size_scale)}, "style_unified")
    off_w = sorted(w for w in all_widths if w not in width_set)
    add("style.stroke_weights_only", not off_w, {"off_weights": off_w,
                                                "allowed": sorted(width_set)}, "style_unified")
    canvases = {(sc["canvas"]["width"], sc["canvas"]["height"]) for sc in scenes}
    add("style.canvas_consistent", len(canvases) == 1, {"canvases": sorted(canvases)},
        "style_unified")
    role_shapes: dict[str, set] = {}
    for sc in scenes:
        for n in sc["nodes"]:
            role_shapes.setdefault(n["role"], set()).add(n["shape"])
    split = {r: sorted(s) for r, s in role_shapes.items() if len(s) > 1}
    role_shapes_out = {r: sorted(s) for r, s in role_shapes.items()}
    add("style.role_shape_consistent", not split, {"role_shapes": role_shapes_out,
                                                   "inconsistent": split}, "style_unified")
    add("style.single_token_source",
        all(Path(p["svg"]).read_text(encoding="utf-8").count(f'data-style-id="{tokens["style_id"]}"')
            for p in produced), {"style_id": tokens["style_id"]}, "style_unified")

    # drawable, not just consistent: boxes inside the canvas and not stacked.
    geo = []
    for sc in scenes:
        over = [n for n in sc["nodes"]
                if n["x"] - n["w"] / 2 < -0.5 or n["y"] - n["h"] / 2 < -0.5
                or n["x"] + n["w"] / 2 > sc["canvas"]["width"] + 0.5
                or n["y"] + n["h"] / 2 > sc["canvas"]["height"] + 0.5]
        geo.append({"figure_id": sc["figure_id"], "outside_canvas": len(over),
                    "overlaps_before": sc.get("overlaps_before"),
                    "overlaps_after": sc.get("overlaps_after")})
    add("delivery.nodes_inside_canvas", all(g["outside_canvas"] == 0 for g in geo),
        {g["figure_id"]: g["outside_canvas"] for g in geo}, "delivery")
    add("delivery.nodes_not_overlapping",
        all((g["overlaps_after"] or 0) == 0 for g in geo),
        {g["figure_id"]: {"before": g["overlaps_before"], "after": g["overlaps_after"]} for g in geo},
        "delivery")
    add("delivery.every_declared_figure_has_one_file",
        len(produced) == len(scenes) and len({p["figure_id"] for p in produced}) == len(scenes),
        {"declared": [s["figure_id"] for s in scenes],
         "produced": [p["figure_id"] for p in produced]}, "delivery")
    add("delivery.every_figure_has_svg",
        bool(produced) and all(Path(p["svg"]).exists()
                               and Path(p["svg"]).read_text(encoding="utf-8").startswith("<?xml")
                               for p in produced),
        [p["svg"] for p in produced], "delivery")
    # A series can be perfectly self-consistent and still violate the numbers the
    # case itself stated. That is a delivery failure, not a style one.
    declared_canvas = tokens.get("_canvas_declared_size")
    canvas_match, canvas_detail = True, {}
    if declared_canvas:
        want = {"width": float(declared_canvas["width"]), "height": float(declared_canvas["height"])}
        for sc in scenes:
            got_c = {"width": float(sc["canvas"]["width"]), "height": float(sc["canvas"]["height"])}
            ok = all(abs(got_c[k] - want[k]) <= 0.5 for k in want)
            canvas_detail[sc["figure_id"]] = {"declared": want, "produced": got_c, "ok": ok}
            canvas_match = canvas_match and ok
    add("delivery.canvas_matches_case", canvas_match,
        canvas_detail or {"note": "case declared no canvas size; nothing to enforce"}, "delivery")

    passed = sum(1 for c in checks if c["ok"])
    by_dim: dict[str, dict] = {}
    for c in checks:
        d = by_dim.setdefault(c["dimension"], {"passed": 0, "total": 0})
        d["total"] += 1
        d["passed"] += int(c["ok"])
    return {"checks": checks, "figures": per_figure, "passed": passed, "total": len(checks),
            "ratio": round(passed / len(checks), 4) if checks else 0.0, "by_dimension": by_dim,
            "colors_seen": sorted(all_colors), "font_sizes_seen": sorted(all_sizes),
            "font_families_seen": sorted(all_fams), "stroke_widths_seen": sorted(all_widths)}


# --------------------------------------------------------------------------- #
# asset map
# --------------------------------------------------------------------------- #
def build_asset_map(scenes: list[dict], case: dict, tokens: dict,
                    input_dir: Path | None = None) -> dict:
    declared = declared_assets(case, input_dir)
    assets: list[dict] = []
    for i, a in enumerate(declared if isinstance(declared, list) else []):
        if isinstance(a, str):
            assets.append({"asset_id": sanitize_id(a), "name": a, "kind": "named", "path": None})
        elif isinstance(a, dict):
            assets.append({
                "asset_id": sanitize_id(str(pick(a, "asset_id", "id", "name", default=f"asset_{i+1}"))),
                "name": str(pick(a, "name", "label", "title", default=f"asset_{i+1}")),
                "kind": str(pick(a, "kind", "type", default="named")),
                "path": pick(a, "path", "file", "src"),
            })
    by_name = {}
    for a in assets:
        by_name.setdefault(a["name"].strip().lower(), a)
        by_name.setdefault(a["asset_id"].lower(), a)

    bindings = bind_assets(case, input_dir)
    objects: dict[str, dict] = {}
    instances = 0
    for sc in scenes:
        for n in sc["nodes"]:
            key = n["label"] or n["id"]
            rec = objects.setdefault(key, {
                "object_label": n["label"], "role": n["role"],
                "shape": n["shape"], "figures": [], "object_ids": [],
                "asset": None, "fill": tokens["palette"].get(n["role"], {}).get("fill"),
                "stroke": tokens["palette"].get(n["role"], {}).get("stroke"),
            })
            if sc["figure_id"] not in rec["figures"]:
                rec["figures"].append(sc["figure_id"])
            rec["object_ids"].append(f'{sc["figure_id"]}:{n["id"]}')
            # The declared asset for an object is the one keyed by its role, else
            # by its label/id; the rendered box draws this same asset, so the map
            # matches the figure.
            hit = asset_for_node(n, bindings)
            if hit and not rec["asset"]:
                rec["asset"] = hit["asset_id"]
            instances += 1
    # every declared asset must be accounted for, used or explicitly unused.
    # An edge asset (an arrow kind) is used when some edge in the series carries it.
    edge_assets = {e["kind"] for sc in scenes for e in sc["edges"]
                   if bindings.get(str(e["kind"]).lower())}
    asset_usage = []
    for a in assets:
        used_by = [rec["object_label"] or rec["role"] for rec in objects.values()
                   if rec["asset"] == a["asset_id"]]
        edge_hit = a["asset_id"] in edge_assets or a["name"].strip().lower() in edge_assets
        n_inst = sum(len(rec["object_ids"]) for rec in objects.values()
                     if rec["asset"] == a["asset_id"])
        if edge_hit and not used_by:
            n_inst = sum(1 for sc in scenes for e in sc["edges"] if e["kind"] == a["name"])
        asset_usage.append({
            "asset_id": a["asset_id"], "name": a["name"],
            "status": "used" if (used_by or edge_hit) else "declared_not_used",
            "objects": used_by[:20],
            "instances": n_inst,
            "reason": None if (used_by or edge_hit) else
            "the case declares this asset but no object role in the materials carries it; left "
            "unused rather than assigning it to an unrelated object",
        })
    # Count what asset_usage actually says. Counting by label match alone made the
    # summary claim 4 unused while the table showed 3 used_by_role: the file
    # contradicted itself.
    unused = [u["asset_id"] for u in asset_usage if u["status"] == "declared_not_used"]
    return {
        "mapping_version": "1.0",
        "style_id": tokens["style_id"],
        "asset_library": assets,
        "objects": objects,
        "counts": {"objects": len(objects), "instances": instances,
                   "assets_declared": len(assets), "assets_unused": len(unused),
                   "assets_used": len(assets) - len(unused)},
        "asset_usage": asset_usage,
        "unused_assets": unused,
        "rule": ("one object label maps to one role, one shape and one palette entry across every "
                 "figure; a new figure reuses this table instead of re-deriving style"),
    }


# --------------------------------------------------------------------------- #
# output contract
# --------------------------------------------------------------------------- #
CONTRACT_ALIASES = {
    "figures": ["figures", "figure_files", "figure_paths", "outputs", "artifacts", "svgs", "files"],
    "style": ["style", "style_config", "style_tokens", "tokens", "design_tokens", "theme"],
    "assets": ["asset_map", "assets", "asset_mapping", "mapping", "object_map"],
    "consistency": ["consistency", "uniformity", "style_check", "consistency_report", "checks"],
    "report": ["report", "summary", "verification", "verification_report"],
}


def prefill_contract(contract, ctx: dict) -> tuple[dict, list[dict]]:
    """Fill only what was measured; everything else is null with a stated reason."""
    uncertainty: list[dict] = []

    def fill(value, path: str):
        key = path.split(".")[-1].split("[")[0].lower()
        for canon, aliases in CONTRACT_ALIASES.items():
            if key in aliases or any(a == key for a in aliases):
                v = ctx.get(canon)
                if v is not None:
                    return v
        if value is not None and not isinstance(value, (dict, list)):
            return value
        uncertainty.append({"item": path, "code": "draft",
                            "reason": "named by the case output_contract; no measured value for this "
                                      "field on this run, left null rather than invented"})
        return None

    def walk(node, path=""):
        if isinstance(node, dict):
            return {k: walk(v, f"{path}.{k}" if path else k) for k, v in node.items()}
        if isinstance(node, list):
            if node and isinstance(node[0], dict):
                return [walk(node[0], f"{path}[0]")]
            if node and isinstance(node[0], str):
                # A declared list of strings (e.g. figures: ["svg","png"]) names one
                # output field. Mapping it must return the measured list once, not a
                # list wrapping the list; unmapped lists stay as the case wrote them.
                v = fill(node[0], f"{path}[0]")
                return v if isinstance(v, list) else node
            return node
        return fill(node, path)

    if not isinstance(contract, (dict, list)) or not contract:
        return {}, uncertainty
    return walk(contract), uncertainty


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def resolve_dirs(args) -> tuple[Path, Path, Path]:
    input_dir = Path(args.input) if args.input else DEFAULT_INPUT
    if not input_dir.exists():
        for cand in (Path("input"), Path.cwd(), Path.cwd() / "..", Path("/app")):
            if (cand / "case.json").exists():
                input_dir = cand
                break
    output_dir = Path(args.output) if args.output else DEFAULT_OUTPUT
    work_dir = Path(args.work) if args.work else DEFAULT_WORK
    for d in (output_dir, work_dir):
        try:
            d.mkdir(parents=True, exist_ok=True)
        except Exception:  # noqa: BLE001
            d = Path.cwd() / d.name
            d.mkdir(parents=True, exist_ok=True)
    return input_dir, output_dir, work_dir


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Unify a figure series from one style token set.")
    ap.add_argument("--input"); ap.add_argument("--output"); ap.add_argument("--work")
    ap.add_argument("--mode", default="init", choices=["init", "extend", "replace"])
    ap.add_argument("--no-png", action="store_true")
    args = ap.parse_args(argv)

    input_dir, output_dir, work_dir = resolve_dirs(args)
    case = load_json(input_dir / "case.json") or {}
    task_md = input_dir / "task.md"
    task_text = task_md.read_text(encoding="utf-8", errors="replace") if task_md.exists() else ""
    cid = case_id_of(case, task_text, input_dir)
    log("resolved", input=str(input_dir), output=str(output_dir), case_id=cid, mode=args.mode)

    exceptions: list[dict] = []

    def emit(status: str, extra: dict) -> None:
        body = {
            "case_id": cid,
            "status": status,
            "pipeline": PIPELINE,
            "mode": args.mode,
            "output_contract": extra.pop("output_contract", {}),
            "artifacts": extra.pop("artifacts", {}),
            "consistency": extra.pop("consistency", {}),
            "style": extra.pop("style", {}),
            "asset_map": extra.pop("asset_map", {}),
            "exceptions": exceptions,
            "uncertainty": extra.pop("uncertainty", []),
            "sources": {"input_dir": str(input_dir), "case_id": cid,
                        "case_json": (input_dir / "case.json").exists(),
                        "task_md": task_md.exists()},
            "produced_at": __import__("datetime").datetime.now(
                __import__("datetime").timezone.utc).replace(
                microsecond=0).isoformat(),
        }
        body.update(extra)
        (output_dir / "result.json").write_text(json.dumps(body, ensure_ascii=False, indent=1),
                                                encoding="utf-8")
        (output_dir / "run_log.jsonl").write_text(
            "\n".join(json.dumps(e, ensure_ascii=False) for e in RUN_LOG) + "\n", encoding="utf-8")

    scenes, declared = collect_figures(case, input_dir, task_text)
    if not scenes:
        exceptions.append({"kind": "no_figure_material",
                          "evidence": {"locator": str(input_dir),
                                       "note": "no parseable figure material in the input tree; "
                                               "nothing was drawn rather than inventing figures"}})
        emit("partial", {"consistency": {"checks": [], "passed": 0, "total": 0, "ratio": 0.0}})
        print(f"wrote {output_dir/'result.json'} status=partial (no figure material) case_id={cid}",
              file=sys.stderr)
        return 0

    existing = None
    # A style.json shipped with the case is the series' confirmed rule set. Read
    # it in every mode (not only extend/replace): re-deriving tokens from defaults
    # would silently drop the palette/font/stroke the case already agreed on.
    for cand in (find_input_file(input_dir, ("style.json",)), work_dir / "style.json"):
        if cand is not None and cand.exists():
            existing = load_json(cand)
            if existing:
                break
    tokens, token_source = build_tokens(case, task_text, existing)
    tokens["_token_source"] = token_source
    # One canvas for the whole series; give a dense case room instead of stacking
    # boxes, so the shared canvas stays consistent and the figures stay legible.
    densest = max((len(s["nodes"]) for s in scenes), default=0)
    if densest > 80 and not tokens.get("_canvas_declared"):
        k = min(1.8, math.sqrt(densest / 80.0))
        tokens["canvas"]["width"] = round(float(tokens["canvas"]["width"]) * k)
        tokens["canvas"]["height"] = round(float(tokens["canvas"]["height"]) * k)
        tokens["_canvas_auto_scale"] = round(k, 3)
    tokens = layout(scenes, tokens)
    bindings = bind_assets(case, input_dir)

    produced = []
    for sc in scenes:
        base = sanitize_id(sc["figure_id"])
        svg_path = output_dir / f"{base}.svg"
        info = render_svg(sc, tokens, svg_path, bindings)
        png_info = {"path": None, "backend": None, "reason": "disabled by --no-png"} \
            if args.no_png else render_png(sc, tokens, output_dir / f"{base}.png", bindings)
        if png_info.get("path") is None:
            exceptions.append({"kind": "png_preview_unavailable",
                               "evidence": {"locator": f"{base}.png",
                                            "note": png_info.get("reason") or "no raster backend"}})
        produced.append({"figure_id": sc["figure_id"], "svg": info["path"],
                         "svg_bytes": info["bytes"],
                         "png": png_info.get("path"), "png_backend": png_info.get("backend")})
        log("rendered", figure=sc["figure_id"], svg=info["path"], png=png_info.get("path"))

    report = verify(scenes, produced, tokens)
    amap = build_asset_map(scenes, case, tokens, input_dir)
    # A declared asset that never reaches a figure is only a paper claim. Read the
    # produced SVGs back and require each used asset to appear on an object.
    used_assets = {rec["asset"] for rec in amap["objects"].values() if rec["asset"]}
    drawn_assets = set()
    for p in produced:
        drawn_assets |= set(re.findall(r'data-asset="([^"]+)"', Path(p["svg"]).read_text(encoding="utf-8")))
    missing_assets = sorted(used_assets - drawn_assets)
    report["checks"].append({"check": "content.assets_drawn_on_objects", "ok": not missing_assets,
                             "dimension": "content_preserved",
                             "detail": {"used": sorted(used_assets), "drawn": sorted(drawn_assets),
                                        "missing": missing_assets}})
    report["passed"] = sum(1 for c in report["checks"] if c["ok"])
    report["total"] = len(report["checks"])
    report["ratio"] = round(report["passed"] / report["total"], 4) if report["total"] else 0.0
    report["by_dimension"] = {}
    for c in report["checks"]:
        d = report["by_dimension"].setdefault(c["dimension"], {"passed": 0, "total": 0})
        d["total"] += 1
        d["passed"] += int(c["ok"])
    (output_dir / "consistency_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    (output_dir / "asset_map.json").write_text(json.dumps(amap, ensure_ascii=False, indent=1),
                                               encoding="utf-8")
    style_out = {k: v for k, v in tokens.items() if not k.startswith("_")}
    style_out["token_source"] = token_source
    style_out["derived_from"] = {"case_id": cid, "figures": [s["figure_id"] for s in scenes]}
    style_out["reuse"] = ("pass --mode extend with this file present in /input to render a new or "
                          "replaced figure with the same tokens instead of re-deriving them")
    (output_dir / "style.json").write_text(json.dumps(style_out, ensure_ascii=False, indent=1),
                                           encoding="utf-8")

    contract = pick(case, "output_contract", "outputContract", "outputs_contract", default=None)
    if contract is None:
        tm = re.search(r"output_contract\s*[:=]\s*(\{.*)", task_text, re.S)
        if tm:
            try:
                contract = json.loads(tm.group(1))
            except Exception:  # noqa: BLE001
                contract = None
    ctx = {
        "figures": [p["svg"] for p in produced],
        "style": "style.json",
        "assets": "asset_map.json",
        "consistency": "consistency_report.json",
        "report": "consistency_report.json",
    }
    prefilled, unc = prefill_contract(contract, ctx)
    if contract is None:
        unc.append({"item": "output_contract", "code": "absent_from_case",
                    "reason": "the case did not declare an output_contract; result.json therefore "
                              "carries the runtime contract fields and the produced artifact list"})
    failed = [c["check"] for c in report["checks"] if not c["ok"]]
    status = "success" if not failed else "partial"
    if report["total"] and report["ratio"] < 1.0:
        exceptions.append({"kind": "consistency_checks_failed",
                          "evidence": {"locator": "consistency_report.json",
                                       "note": ", ".join(failed)}})

    emit(status, {
        "output_contract": prefilled,
        "artifacts": {
            "figures": produced,
            "figure_count": len(produced),
            "svg_count": len(produced),
            "png_count": sum(1 for p in produced if p["png"]),
            "style_config": "style.json",
            "asset_map": "asset_map.json",
            "consistency_report": "consistency_report.json",
        },
        "consistency": {k: report[k] for k in ("passed", "total", "ratio", "by_dimension",
                                               "checks")},
        "style": {"style_id": tokens["style_id"], "token_source": token_source,
                  "palette": tokens["palette"],
                  "font": tokens["font"], "stroke": tokens["stroke"],
                  "canvas": tokens["canvas"]},
        "asset_map": {"objects": amap["counts"],
                      "unused_assets": amap["unused_assets"]},
        "uncertainty": unc,
        "run_state": {"finished": True, "figures": len(produced)},
    })
    print(f"wrote {output_dir/'result.json'} status={status} case_id={cid} "
          f"figures={len(produced)} checks={report['passed']}/{report['total']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001
        tb = traceback.format_exc(limit=4)
        out = Path(os.environ.get("SKILL_OUTPUT", str(DEFAULT_OUTPUT)))
        try:
            out.mkdir(parents=True, exist_ok=True)
            (out / "result.json").write_text(json.dumps({
                "case_id": "unknown", "status": "partial", "pipeline": PIPELINE,
                "output_contract": {},
                "exceptions": [{"kind": "pipeline_exception",
                                "evidence": {"locator": "scripts/run.py", "note": tb}}],
                "uncertainty": [{"item": "result", "code": "draft",
                                 "reason": "pipeline raised; nothing was reported as verified"}],
            }, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
        print(tb, file=sys.stderr)
        sys.exit(1)
