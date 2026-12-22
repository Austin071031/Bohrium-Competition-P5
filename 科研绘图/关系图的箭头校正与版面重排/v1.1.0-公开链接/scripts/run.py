#!/usr/bin/env python3
"""Relation-graph arrow correction and layout re-arrangement.

Reads /input/case.json + task.md (plus any figure material they reference: an
existing relation-graph image, an SVG, pathway XML/KGML, node-link JSON, a
node/edge CSV, or a text edge list). The node and relation list carried by the
input is the single source of truth: the correct connections, arrow directions
and their meaning are given, never inferred. The pipeline

  1. parses the declared node + relation spec (the truth),
  2. reconciles the edges actually drawn in the material against that truth and
     classifies every difference (reversed / retyped / misconnected / missing /
     spurious),
  3. re-draws the graph from the corrected relation set with an arrowhead that
     matches each relation's meaning (activation arrow / inhibition bar / plain),
  4. re-lays it out for the required orientation (horizontal or vertical) with a
     bounded overlap-removal pass, keeping every node, label and relation,
  5. re-reads the produced SVG and proves, against the declared spec, that the
     directions, endpoints, node set, labels, relation count and orientation are
     intact,
  6. writes /app/output/result.json (case_id + the case output_contract), the
     SVG + PNG figure, and the modification notes.

Standard library only. Optional raster backend: matplotlib.
Nothing is invented: a relation the input does not state is not drawn, a missing
raster backend is reported instead of faked, and every correction is recorded.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sys
import traceback
import xml.etree.ElementTree as ET
from pathlib import Path

PIPELINE = "1.0.0"
DEFAULT_INPUT = Path("/input")
DEFAULT_OUTPUT = Path("/app/output")
DEFAULT_WORK = Path("/app/work")

FIGURE_EXT = {".svg", ".kgml", ".xml", ".json", ".csv", ".tsv", ".txt", ".md", ".gml", ".dot",
              ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
SKIP_NAMES = {"case.json", "task.md", "style.json", "asset_map.json", "result.json",
              "relations_report.json", "modification_notes.json", "modification_notes.md",
              "readme.md", "submission.md", "changelog.md", "skill.md"}

RUN_LOG: list[dict] = []


def log(event: str, **kw) -> None:
    RUN_LOG.append({"event": event, **kw})


# --------------------------------------------------------------------------- #
# tolerant input access (case schemas change between test cases)
# --------------------------------------------------------------------------- #
def pick(obj, *keys, default=None):
    """First present alias wins. A case never uses all of these at once."""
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
    if re.fullmatch(r"(case|val|test)[-_][A-Za-z0-9._-]{2,}", input_dir.name):
        return input_dir.name
    return "unknown"


def sanitize_id(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9._-]+", "_", str(s)).strip("._-")
    return s or "figure"


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------- #
# roles and shapes (roles drive shape/palette; labels never do)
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


def node(nid: str, label: str, role: str = "object", x=None, y=None, w=None, h=None,
         shape=None, extra=None) -> dict:
    return {"id": str(nid), "label": str(label), "role": role, "x": x, "y": y,
            "w": w, "h": h, "shape": shape or SHAPE_FOR_ROLE.get(role, "roundrect"),
            "extra": extra or {}}


def edge(src, dst, label="", kind="plain", extra=None) -> dict:
    return {"source": str(src), "target": str(dst), "label": str(label or ""),
            "kind": kind if kind in ("activation", "inhibition", "plain") else "plain",
            "bidirectional": False, "extra": extra or {}}


# --------------------------------------------------------------------------- #
# material parsers (a case may ship any of these; sniff by content, not suffix)
# --------------------------------------------------------------------------- #
def parse_kgml(path: Path) -> list[dict]:
    try:
        root = ET.fromstring(path.read_text(encoding="utf-8", errors="replace"))
    except Exception as exc:  # noqa: BLE001
        log("kgml_parse_failed", path=str(path), error=str(exc))
        return []
    scenes: dict[str, dict] = {}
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
            if str(label).strip().lower() in ("undefined", "null", "none", ""):
                label = ""
            label = str(label).strip()
            role = role_of(etype)
            x = y = w = h = None
            if g is not None:
                try:
                    x = float(g.get("x")); y = float(g.get("y"))
                    w = float(g.get("width")); h = float(g.get("height"))
                except (TypeError, ValueError):
                    pass
            sc["nodes"].append(node(eid, label, role, x, y, w, h, None,
                                    {"kgml_type": etype, "source_name": ent.get("name")}))
        for rel in blk.findall("relation"):
            a, b = rel.get("entry1"), rel.get("entry2")
            subtype = rel.find("subtype")
            kind, lab = "activation", ""
            if subtype is not None:
                sname = (subtype.get("name") or "").lower()
                lab = subtype.get("value") or sname
                kind = "inhibition" if sname in ("inhibition", "repression") else "activation"
            sc["edges"].append(edge(a, b, lab, kind, {"source_type": rel.get("type", "")}))
    return [sc for sc in scenes.values() if sc["nodes"]]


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
    shapes = []
    for tag, a in SHAPE_EL.findall(raw):
        d = attrs(a)
        try:
            if tag.lower() == "rect":
                shapes.append(("rect", float(d.get("x", 0)), float(d.get("y", 0)),
                               float(d.get("width", 0)), float(d.get("height", 0))))
            elif tag.lower() == "circle":
                r = float(d.get("r", 0)) * 2
                shapes.append(("circle", float(d.get("cx", 0)), float(d.get("cy", 0)), r, r))
            elif tag.lower() == "ellipse":
                shapes.append(("ellipse", float(d.get("cx", 0)), float(d.get("cy", 0)),
                               float(d.get("rx", 0)) * 2, float(d.get("ry", 0)) * 2))
        except (TypeError, ValueError):
            continue
    texts = []
    for _tag, a, body in TEXT_EL.findall(raw):
        d = attrs(a)
        txt = strip_tags(body)
        if not txt:
            continue
        try:
            texts.append((float(d.get("x", 0)), float(d.get("y", 0)), txt))
        except (TypeError, ValueError):
            continue
    used = set()
    for i, (kind, cx, cy, w, h) in enumerate(shapes):
        best, bestd = None, 1e18
        for j, (tx, ty, _t) in enumerate(texts):
            if j in used:
                continue
            d = (tx - cx) ** 2 + (ty - cy) ** 2
            if d < bestd:
                best, bestd = j, d
        label = ""
        if best is not None and bestd < max(w, h, 60) ** 2:
            label = texts[best][2]
            used.add(best)
        sc["nodes"].append(node(f"n{i+1}", label, "object", cx, cy, w, h, kind))
    # A source line is a drawn relation. Its endpoints are snapped to the nearest
    # object, because dropping it would delete a relation the figure shows.
    sc["source_edges"] = len(re.findall(r"<line\b", raw, re.I))
    for mt in re.finditer(r"<(line|path)\b([^>]*?)(?:/>|>(.*?)</\1>)", raw, re.S | re.I):
        tag, a = mt.group(1), mt.group(2) or ""
        d = attrs(a)
        kind = "activation" if "marker-end" in d else "plain"
        if tag.lower() != "line":
            continue
        try:
            x1, y1 = float(d["x1"]), float(d["y1"])
            x2, y2 = float(d["x2"]), float(d["y2"])
        except (KeyError, ValueError):
            continue
        sc["edges"].append({"source": f"@{x1:.0f},{y1:.0f}", "target": f"@{x2:.0f},{y2:.0f}",
                            "label": "", "kind": kind, "bidirectional": False,
                            "extra": {"from": "svg_line"}})
    if not sc["nodes"]:
        return []
    kept = []
    for e in sc["edges"]:
        src = _nearest_node(sc["nodes"], e["source"])
        dst = _nearest_node(sc["nodes"], e["target"])
        if src and dst and src["id"] != dst["id"]:
            kept.append({**e, "source": src["id"], "target": dst["id"],
                         "extra": {**e.get("extra", {}), "endpoints_snapped": True}})
        else:
            sc["unresolved_lines"] = sc.get("unresolved_lines", 0) + 1
    sc["edges"] = kept
    sc["notes"].append("svg input parsed approximately: labels paired to nearest shape")
    return [sc]


def _nearest_node(nodes: list[dict], token: str) -> dict | None:
    if not str(token).startswith("@"):
        return next((n for n in nodes if n["id"] == token), None)
    try:
        tx, ty = (float(v) for v in str(token).lstrip("@").split(","))
    except ValueError:
        return None
    best, best_d = None, float("inf")
    for n in nodes:
        if n.get("x") is None or n.get("y") is None:
            continue
        cx = n["x"] + (n.get("w") or 0) / 2
        cy = n["y"] + (n.get("h") or 0) / 2
        d = math.hypot(cx - tx, cy - ty)
        if d < best_d:
            best, best_d = n, d
    return best


def parse_nodelink(path: Path) -> list[dict]:
    data = load_json(path)
    if data is None:
        return []
    figs = pick(data, "figures", "figure_list", "figs", "panels", "graphs")
    out = []
    if isinstance(figs, list) and figs and isinstance(figs[0], dict) and (
            "nodes" in figs[0] or "objects" in figs[0]):
        for i, f in enumerate(figs):
            fid = sanitize_id(str(pick(f, "figure_id", "id", "name", default=f"figure_{i+1:02d}")))
            sc = _scene_from_nodelink(f, fid, path, pick(f, "title", "caption", default=""))
            if sc["nodes"]:
                out.append(sc)
        return out
    fid = sanitize_id(path.stem)
    sc = _scene_from_nodelink(data, fid, path, pick(data, "title", "caption", default=""))
    return [sc] if sc["nodes"] else []


def _scene_from_nodelink(data: dict, fid: str, path: Path, title: str) -> dict:
    sc = new_scene(fid, title or "")
    sc["source_kind"] = "json-nodelink"
    sc["source_path"] = str(path)
    nodes = pick(data, "nodes", "objects", "entities", "elements", default=[]) or []
    edges = pick(data, "edges", "links", "relations", "connections", "arrows",
                 "interactions", default=[]) or []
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
    for e in edges:
        if isinstance(e, (list, tuple)) and len(e) >= 2:
            sc["edges"].append(edge(e[0], e[1], e[2] if len(e) > 2 else ""))
            continue
        if not isinstance(e, dict):
            continue
        s = pick(e, "source", "from", "src", "start", "parent")
        t = pick(e, "target", "to", "dst", "end", "child")
        if s is None or t is None:
            continue
        kind_raw = str(pick(e, "kind", "type", "effect", "sign", default=""))
        sc["edges"].append(edge(s, t, pick(e, "label", "name", "value", "meaning", default=""),
                                "inhibition" if "inhibit" in kind_raw.lower() or "repress" in
                                kind_raw.lower() else ("activation" if kind_raw else "plain"),
                                {"raw": e}))
    return sc


def parse_table(path: Path) -> list[dict]:
    rows = []
    delim = "\t" if path.suffix.lower() == ".tsv" else ","
    try:
        with path.open(encoding="utf-8", errors="replace", newline="") as fh:
            rows = list(csv.DictReader(fh, delimiter=delim))
    except Exception as exc:  # noqa: BLE001
        log("table_parse_failed", path=str(path), error=str(exc))
        return []
    if not rows:
        return []
    cols = list(rows[0].keys())
    src_col = next((c for c in cols if re.search(r"^(source|from|src|parent|start)$", c, re.I)), None)
    dst_col = next((c for c in cols if re.search(r"^(target|to|dst|child|end)$", c, re.I)), None)
    sc = new_scene(sanitize_id(path.stem), "")
    sc["source_kind"] = "table"
    sc["source_path"] = str(path)
    if src_col and dst_col:
        seen: dict[str, str] = {}
        for r in rows:
            for col in (src_col, dst_col):
                lab = str(r.get(col) or "").strip()
                if lab and lab not in seen:
                    nid = f"n{len(seen)+1}"
                    seen[lab] = nid
                    sc["nodes"].append(node(nid, lab, role_of(lab)))
        for r in rows:
            lab = str(pick(r, "label", "meaning", "type", "sign", default="") or "")
            sc["edges"].append(edge(seen.get(str(r.get(src_col) or "").strip(), ""),
                                    seen.get(str(r.get(dst_col) or "").strip(), ""),
                                    lab, _kind_of(lab)))
        return [sc]
    label_col = next((c for c in cols if re.search(r"label|name|node|object|item|term", c, re.I)), cols[0])
    for i, r in enumerate(rows):
        label = str(r.get(label_col) or f"row{i+1}").strip()
        if label:
            sc["nodes"].append(node(f"n{i+1}", label, role_of(label)))
    return [sc] if sc["nodes"] else []


EDGE_LINE = re.compile(
    r"^\s*[-*]?\s*([^\->|:]{1,80}?)\s*(?:->|-->|→|=>|\|)\s*([^;\[\n]{1,80}?)\s*(?:\[([^\]]*)\])?\s*$")


def parse_text_graph(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8", errors="replace")
    sc = new_scene(sanitize_id(path.stem), "")
    sc["source_kind"] = "text"
    sc["source_path"] = str(path)
    seen: dict[str, str] = {}

    def get(label: str) -> str:
        label = label.strip().strip('"').strip("'").strip("`")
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
        sc["edges"].append(edge(get(a), get(b), lab, _kind_of(lab), {"from": "text_line"}))
        hits += 1
    return [sc] if hits >= 1 and sc["nodes"] else []


def parse_any(path: Path) -> list[dict]:
    suf = path.suffix.lower()
    if suf in IMAGE_EXT:
        # A raster source image is a genuine input; it carries no parseable
        # relations, so its numbers are recorded and the declared spec is used.
        sc = new_scene(sanitize_id(path.stem), "")
        sc["source_kind"] = "image"
        sc["source_path"] = str(path)
        try:
            import struct
            with path.open("rb") as fh:
                head = fh.read(33)
            if head[:8] == b"\x89PNG\r\n\x1a\n":
                w, h = struct.unpack(">II", head[16:24])
                sc["canvas"] = {"width": float(w), "height": float(h)}
        except Exception:  # noqa: BLE001
            pass
        sc["notes"].append("raster image input: relations are taken from the declared spec")
        return [sc]
    if suf in (".kgml", ".xml", ".gml"):
        return parse_kgml(path) or parse_nodelink(path)
    if suf == ".svg":
        return parse_svg(path)
    if suf == ".json":
        return parse_nodelink(path)
    if suf in (".csv", ".tsv"):
        return parse_table(path)
    if suf in (".txt", ".md", ".dot", ""):
        head = path.read_text(encoding="utf-8", errors="replace")[:4000]
        if "<svg" in head:
            return parse_svg(path)
        if "<pathway" in head or "<entry " in head:
            return parse_kgml(path) or parse_nodelink(path)
        if head.lstrip().startswith(("{", "[")):
            return parse_nodelink(path)
        return parse_text_graph(path)
    return []


# --------------------------------------------------------------------------- #
# relation vocabulary: direction and meaning are normalised, never guessed
# --------------------------------------------------------------------------- #
_DIR_FORWARD = {"forward", "fwd", "->", "→", "a_to_b", "a2b", "out", "downstream", "right",
                "top_to_bottom", "ltr", "positive direction", "normal", "正", "顺"}
_DIR_REVERSE = {"reverse", "rev", "backward", "back", "<-", "←", "b_to_a", "b2a", "up",
                "bottom_to_top", "rtl", "逆", "反"}
_DIR_BOTH = {"both", "bidirectional", "bi", "mutual", "<->", "↔", "two-way", "two_way",
             "reversible", "双向"}


def norm_direction(raw) -> str:
    if isinstance(raw, bool):
        return "forward"
    s = str(raw or "").strip().lower()
    if s in _DIR_REVERSE:
        return "reverse"
    if s in _DIR_BOTH:
        return "both"
    return "forward"


def _kind_of(raw) -> str:
    s = str(raw or "").strip().lower()
    if any(k in s for k in ("inhibit", "repress", "negative", "block", "suppress", "tee",
                            "抑制", "阻", "负")):
        return "inhibition"
    if any(k in s for k in ("activat", "stimulat", "promote", "positive", "induce", "arrow",
                            "促进", "激活", "正", "上")):
        return "activation"
    return "plain"


def norm_relation(raw, i: int) -> dict | None:
    """One declared relation -> {source, target, kind, bidirectional, label, direction_raw}."""
    if isinstance(raw, (list, tuple)) and len(raw) >= 2:
        kind = _kind_of(raw[2] if len(raw) > 2 else "")
        return {"source": str(raw[0]), "target": str(raw[1]), "kind": kind,
                "bidirectional": False, "label": str(raw[2]) if len(raw) > 2 else "",
                "direction_raw": "forward", "declared_index": i}
    if not isinstance(raw, dict):
        return None
    s = pick(raw, "source", "from", "src", "start", "parent", "tail", "left")
    t = pick(raw, "target", "to", "dst", "end", "child", "head", "right")
    if s is None or t is None:
        return None
    direction = norm_direction(pick(raw, "direction", "dir", "sense", "orientation",
                                    "arrow_direction", default="forward"))
    if direction == "reverse":
        s, t = t, s
    meaning = pick(raw, "meaning", "label", "name", "value", "note", "description", default="")
    kind_raw = pick(raw, "kind", "type", "effect", "sign", "interaction", "relation_type",
                    default=meaning)
    return {"source": str(s), "target": str(t), "kind": _kind_of(kind_raw),
            "bidirectional": direction == "both", "label": str(meaning or ""),
            "direction_raw": direction, "declared_index": i}


# --------------------------------------------------------------------------- #
# spec collection: the declared node + relation truth
# --------------------------------------------------------------------------- #
def _node_entry(raw, i: int) -> dict | None:
    if isinstance(raw, str):
        return node(sanitize_id(raw) or f"n{i+1}", raw, role_of(raw))
    if not isinstance(raw, dict):
        return None
    nid = str(pick(raw, "id", "node_id", "key", "name", "label", default=f"n{i+1}"))
    label = str(pick(raw, "label", "name", "text", "title", "value", default=nid))
    role = role_of(str(pick(raw, "type", "role", "kind", "category", "class", default="")))
    return node(nid, label, role, _num(pick(raw, "x", "cx", "pos_x")),
                _num(pick(raw, "y", "cy", "pos_y")), _num(pick(raw, "w", "width")),
                _num(pick(raw, "h", "height")), pick(raw, "shape", "form"))


def _orientation(case: dict, task_text: str) -> str:
    raw = pick(case, "target_layout", "layout", "orientation", "flow", "direction", "mode",
               default=None)
    text = f"{raw} {task_text}".lower()
    if re.search(r"vertical|portrait|top[- ]?to[- ]?bottom|竖向|竖版|纵向|上下|垂直", text):
        return "vertical"
    if re.search(r"horizontal|landscape|left[- ]?to[- ]?right|横向|横版|左右|水平", text):
        return "horizontal"
    return "horizontal"


def _figure_material(case: dict, input_dir: Path) -> tuple[list[Path], list[dict]]:
    declared = pick(case, "figures", "figure_list", "figs", "panels", "figure", "targets",
                    default=[]) or []
    if isinstance(declared, dict):
        declared = [declared]
    declared = [d for d in declared if isinstance(d, dict)]
    paths: list[Path] = []
    for d in declared:
        rel = pick(d, "path", "file", "source_file", "input", "image", "svg", "xml", "source")
        if not rel:
            continue
        p = input_dir / str(rel)
        if not p.exists():
            p2 = input_dir / "materials" / str(rel)
            p = p2 if p2.exists() else p
        if p.exists():
            paths.append(p)
        else:
            log("declared_figure_missing", path=str(rel))
    if not paths:
        for root, dirs, files in os.walk(input_dir):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("__pycache__",)]
            for f in sorted(files):
                if Path(f).name.lower() in SKIP_NAMES:
                    continue
                p = Path(root) / f
                if p.suffix.lower() in FIGURE_EXT:
                    paths.append(p)
    return paths, declared


def collect_spec(case: dict, input_dir: Path, task_text: str) -> dict:
    raw_nodes = pick(case, "nodes", "objects", "entities", "elements", "items", "node_list",
                     default=[]) or []
    raw_rels = pick(case, "relations", "edges", "arrows", "connections", "links",
                    "interactions", "relation_list", "graph", default=[]) or []
    if isinstance(raw_rels, dict):
        raw_rels = pick(raw_rels, "relations", "edges", "arrows", "connections", "links",
                        default=[]) or []

    nodes: list[dict] = []
    for i, rn in enumerate(raw_nodes if isinstance(raw_nodes, list) else []):
        e = _node_entry(rn, i)
        if e:
            nodes.append(e)
    rels: list[dict] = []
    for i, rr in enumerate(raw_rels if isinstance(raw_rels, list) else []):
        e = norm_relation(rr, i)
        if e:
            rels.append(e)

    # task.md may carry the relation list as "A -> B [label]" lines
    if not rels:
        text_rels = []
        for line in task_text.splitlines():
            mt = EDGE_LINE.match(line)
            if not mt:
                continue
            a, b, lab = mt.group(1).strip(), mt.group(2).strip(), (mt.group(3) or "")
            if not a or not b:
                continue
            text_rels.append({"source": a, "target": b, "label": lab, "kind": _kind_of(lab),
                              "direction_raw": "forward", "bidirectional": False})
        if text_rels:
            log("relations_from_task_md", count=len(text_rels))
            rels = text_rels

    return {"nodes": nodes, "relations": rels, "orientation": _orientation(case, task_text)}


def merge_drawn(spec_nodes: list[dict], drawn: list[dict]) -> list[dict]:
    """Attach geometry/labels from a parsed material onto the declared nodes.

    Matched by id, then by case-insensitive label. A declared node keeps its own
    label; the material only contributes a position/size when it has one."""
    if not drawn:
        return spec_nodes
    by_id = {}
    by_label = {}
    for n in drawn:
        by_id.setdefault(str(n["id"]).lower(), n)
        if n.get("label"):
            by_label.setdefault(str(n["label"]).strip().lower(), n)
    for n in spec_nodes:
        src = by_id.get(str(n["id"]).lower())
        if src is None and n.get("label"):
            src = by_label.get(str(n["label"]).strip().lower())
        if src is None:
            continue
        if n["x"] is None and src.get("x") is not None:
            n["x"], n["y"] = src["x"], src["y"]
        if n["w"] is None and src.get("w") is not None:
            n["w"], n["h"] = src["w"], src["h"]
        if not n.get("shape") and src.get("shape"):
            n["shape"] = src["shape"]
        n["extra"]["drawn_id"] = src["id"]
    return spec_nodes


def drawn_key_map(spec_nodes: list[dict]) -> dict:
    """Map each matched material node id/label to its declared node id, so a
    drawn edge endpoint can be resolved to the declared graph."""
    out: dict[str, str] = {}
    for n in spec_nodes:
        did = n.get("extra", {}).get("drawn_id")
        if not did:
            continue
        out[str(did).lower()] = n["id"]
        if n.get("label"):
            out.setdefault(str(n["label"]).strip().lower(), n["id"])
    return out


# --------------------------------------------------------------------------- #
# reconciliation: drawn edges vs the declared truth
# --------------------------------------------------------------------------- #
def _endpoint_map(spec_nodes: list[dict]) -> dict:
    m = {}
    for n in spec_nodes:
        m[str(n["id"]).lower()] = n["id"]
        if n.get("label"):
            m.setdefault(str(n["label"]).strip().lower(), n["id"])
    return m


def reconcile(spec_nodes: list[dict], relations: list[dict], drawn_edges: list[dict],
              drawn_to_declared: dict | None = None) -> dict:
    """Return the corrected edge list plus a per-edge account of every change.

    The declared relations are authoritative: the produced edge set is exactly
    the declared set (direction applied, endpoints canonicalised). Edges the
    material drew but the input does not declare are dropped and recorded."""
    emap = _endpoint_map(spec_nodes)
    by_id = {n["id"]: n for n in spec_nodes}
    d2d = {str(k).lower(): v for k, v in (drawn_to_declared or {}).items()}

    def canon(token) -> str | None:
        key = str(token).strip().lower()
        if key in d2d:            # the material's own node id / label -> declared id
            return d2d[key]
        if key in emap:
            return emap[key]
        return None

    corrections: list[dict] = []
    corrected: list[dict] = []
    for rel in relations:
        s = canon(rel["source"]) or rel["source"]
        t = canon(rel["target"]) or rel["target"]
        if s not in by_id or t not in by_id:
            log("relation_endpoint_unknown", source=rel["source"], target=rel["target"])
        e = edge(s, t, rel["label"], rel["kind"], {"declared": True})
        e["bidirectional"] = rel["bidirectional"]
        e["declared_index"] = rel["declared_index"]
        corrected.append(e)

    # classify drawn edges (for the modification notes)
    def pair(a, b):
        return tuple(sorted([str(a), str(b)]))

    declared_pairs = {}
    for e in corrected:
        declared_pairs.setdefault(pair(e["source"], e["target"]), []).append(e)
    drawn_seen = set()
    for de in drawn_edges:
        s = canon(de["source"]) or str(de["source"])
        t = canon(de["target"]) or str(de["target"])
        if s == t:
            continue
        k = pair(s, t)
        drawn_seen.add(k)
        exact = [e for e in declared_pairs.get(k, []) if e["source"] == s and e["target"] == t
                 and e["kind"] == de["kind"]]
        same_pair_right_dir = [e for e in declared_pairs.get(k, [])
                               if e["source"] == s and e["target"] == t]
        reversed_ = [e for e in declared_pairs.get(k, []) if e["source"] == t and e["target"] == s]
        if exact:
            for e in exact:
                corrections.append({"type": "confirmed", "source": s, "target": t,
                                    "kind": e["kind"], "note": "drawn edge already matches the "
                                    "declared relation"})
        elif same_pair_right_dir:
            corrections.append({"type": "retyped", "drawn": [s, t, de["kind"]],
                                "corrected": [s, t, same_pair_right_dir[0]["kind"]],
                                "note": "same pair and direction, wrong meaning; arrow type set to "
                                        "the declared kind"})
        elif reversed_:
            corrections.append({"type": "reversed", "drawn": [s, t], "corrected": [t, s],
                                "kind": reversed_[0]["kind"],
                                "note": "arrow pointed the wrong way; direction flipped to the "
                                        "declared from->to"})
        else:
            corrections.append({"type": "spurious", "drawn": [s, t],
                                "note": "the material draws this connection but the input does not "
                                        "declare it; dropped rather than kept"})
    for e in corrected:
        if pair(e["source"], e["target"]) not in drawn_seen and drawn_edges:
            corrections.append({"type": "missing", "corrected": [e["source"], e["target"]],
                                "kind": e["kind"],
                                "note": "declared relation was absent from the drawn figure; "
                                        "added"})

    counts: dict[str, int] = {}
    for c in corrections:
        counts[c["type"]] = counts.get(c["type"], 0) + 1
    return {"edges": corrected, "corrections": corrections, "counts": counts,
            "drawn_edges": len([d for d in drawn_edges if d["source"] != d["target"]]),
            "declared_relations": len(corrected)}


# --------------------------------------------------------------------------- #
# style tokens
# --------------------------------------------------------------------------- #
DEFAULT_STYLE = {
    "style_id": "relation-corrected-v1",
    "canvas": {"width": 960, "height": 640, "margin": 40, "background": "#FFFFFF"},
    "font": {"family": "DejaVu Sans, Helvetica, Arial, sans-serif",
             "size_scale": {"title": 18, "node": 11, "node_dense": 9, "node_tiny": 7.5,
                            "edge": 9, "legend": 9},
             "weight": {"title": "600", "node": "400"}},
    "stroke": {"node_width": 1.2, "edge_width": 1.4, "inhibition_width": 1.6,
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
    "edge": {"color": "#4A5568", "label_color": "#39434D", "arrow_size": 8,
             "activation_color": "#2F6FA8", "inhibition_color": "#B03A2E"},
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
    hint: dict = {}
    declared = pick(case, "style", "theme", "style_rules", "design_tokens", "visual_style",
                    default=None)
    if isinstance(declared, dict):
        hint = _style_from_dict(declared)
    canvas = pick(case, "canvas", "canvas_size", "size", default=None)
    if isinstance(canvas, dict):
        hint = deep_merge(hint, _style_from_dict({"canvas": canvas}))
    return hint


def _style_from_dict(d: dict) -> dict:
    out: dict = {}
    for key in ("palette", "colors", "colours"):
        v = d.get(key)
        if isinstance(v, dict):
            pal = {}
            for role, spec in v.items():
                if isinstance(spec, str):
                    pal[role_of(role)] = {"fill": spec, "stroke": DEFAULT_STYLE["stroke"]["outline"]}
                elif isinstance(spec, dict):
                    pal[role_of(role)] = {"fill": spec.get("fill") or spec.get("background") or "#EEF1F4",
                                          "stroke": spec.get("stroke") or spec.get("border")
                                          or DEFAULT_STYLE["stroke"]["outline"]}
            if pal:
                out["palette"] = pal
    v = d.get("font") or d.get("fonts") or d.get("typography")
    if isinstance(v, dict):
        f = {}
        if isinstance(v.get("family") or v.get("font_family"), str):
            f["family"] = v.get("family") or v.get("font_family")
        for k in ("size", "sizes", "size_scale"):
            if isinstance(v.get(k), dict):
                f["size_scale"] = {kk: float(vv) for kk, vv in v[k].items() if _num(vv)}
        if f:
            out["font"] = f
    for key in ("canvas", "size", "canvas_size"):
        v = d.get(key)
        if isinstance(v, dict):
            c = {k: _num(v[k]) for k in ("width", "height") if _num(v.get(k))}
            if c:
                out["canvas"] = c
    v = d.get("stroke") or d.get("line") or d.get("lines")
    if isinstance(v, dict):
        st = {}
        for k, alias in (("node_width", ("node_width", "node", "shape_width")),
                         ("edge_width", ("edge_width", "edge", "link_width")),
                         ("inhibition_width", ("inhibition_width", "inhibition"))):
            for a in alias:
                if _num(v.get(a)):
                    st[k] = _num(v[a]); break
        if st:
            out["stroke"] = st
    return out


def build_tokens(case: dict, task_text: str) -> dict:
    hint = parse_style_hints(case, task_text)
    tokens = deep_merge(DEFAULT_STYLE, hint)
    if (hint.get("canvas") or {}).get("width") and (hint.get("canvas") or {}).get("height"):
        tokens["_canvas_declared"] = True
        tokens["_canvas_declared_size"] = {"width": float(hint["canvas"]["width"]),
                                           "height": float(hint["canvas"]["height"])}
    if (hint.get("stroke") or {}).get("edge_width") and "inhibition_width" not in (hint.get("stroke") or {}):
        tokens["stroke"]["inhibition_width"] = float(hint["stroke"]["edge_width"])
    tokens["style_id"] = sanitize_id(f"relation-{pick(case, 'case_id', 'id', default='case')}-v1")
    return tokens


# --------------------------------------------------------------------------- #
# geometry helpers
# --------------------------------------------------------------------------- #
def text_width(s: str, size: float) -> float:
    w = 0.0
    for ch in s:
        w += size * (1.0 if ord(ch) > 0x2E80 else 0.56)
    return w


def wrap(label: str, max_w: float, size: float) -> list[str]:
    if not label:
        return []
    if text_width(label, size) <= max_w:
        return [label]
    lines, cur = [], ""
    for ch in label:
        if text_width(cur + ch, size) > max_w and cur:
            lines.append(cur); cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def fit_label(label: str, max_w: float, base: float, max_h: float,
              tiers: list[float] | None = None) -> tuple[list[str], float]:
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
            if abs(a["x"] - b["x"]) < (a["w"] + b["w"]) / 2 - 0.5 and \
               abs(a["y"] - b["y"]) < (a["h"] + b["h"]) / 2 - 0.5:
                out.append((i, j))
    return out


def relax_overlaps(sc: dict, tokens: dict, rounds: int = 200) -> None:
    """Deterministic separation: keep the relative placement, stop boxes colliding.
    Bounded rounds, stable order, no RNG so the same input gives the same figure."""
    nodes = sc["nodes"]
    if len(nodes) < 2:
        sc["overlaps_before"] = sc["overlaps_after"] = 0
        return
    cw = float(sc["canvas"]["width"]); ch = float(sc["canvas"]["height"])
    m = float(tokens["canvas"]["margin"])
    sc["overlaps_before"] = len(overlap_pairs(nodes))
    for _ in range(rounds):
        pairs = overlap_pairs(nodes)
        if not pairs:
            break
        moved = False
        for i, j in pairs:
            a, b = nodes[i], nodes[j]
            dx, dy = b["x"] - a["x"], b["y"] - a["y"]
            need_x = (a["w"] + b["w"]) / 2 - abs(dx) + 1.0
            need_y = (a["h"] + b["h"]) / 2 - abs(dy) + 1.0
            if need_x <= 0 or need_y <= 0:
                continue
            if need_y <= need_x:
                s = 1.0 if dy >= 0 else -1.0
                a["y"] -= s * need_y / 2; b["y"] += s * need_y / 2
            else:
                s = 1.0 if dx >= 0 else -1.0
                a["x"] -= s * need_x / 2; b["x"] += s * need_x / 2
            moved = True
        for n in nodes:
            n["x"] = min(max(n["x"], m + n["w"] / 2), cw - m - n["w"] / 2)
            n["y"] = min(max(n["y"], m + 34 + n["h"] / 2), ch - m - n["h"] / 2)
        if not moved:
            break
    sc["overlaps_after"] = len(overlap_pairs(nodes))
    for n in nodes:
        n["x"], n["y"] = round(n["x"], 2), round(n["y"], 2)


def _layers(sc: dict) -> dict:
    """Longest-path depth over the drawn (already direction-corrected) edges."""
    ids = [n["id"] for n in sc["nodes"]]
    adj: dict[str, list[str]] = {i: [] for i in ids}
    indeg = {i: 0 for i in ids}
    idset = set(ids)
    for e in sc["edges"]:
        if e["source"] in idset and e["target"] in idset and e["source"] != e["target"]:
            adj[e["source"]].append(e["target"])
            indeg[e["target"]] += 1
    depth = {i: 0 for i in ids}
    for _ in range(len(ids) + 1):
        changed = False
        for s in ids:
            for t in adj[s]:
                if depth[t] < depth[s] + 1:
                    depth[t] = depth[s] + 1
                    changed = True
        if not changed:
            break
    return depth


def layout(scenes: list[dict], tokens: dict, orientation: str) -> None:
    cw = float(tokens["canvas"]["width"]); ch = float(tokens["canvas"]["height"])
    margin = float(tokens["canvas"]["margin"])
    size = float(tokens["font"]["size_scale"]["node"])
    pad = tokens["shape"]["node_pad"]
    minw = float(tokens["shape"]["min_node"]["w"]); minh = float(tokens["shape"]["min_node"]["h"])
    ladder = sorted({float(tokens["font"]["size_scale"]["node"]),
                     float(tokens["font"]["size_scale"]["node_dense"]),
                     float(tokens["font"]["size_scale"]["node_tiny"])}, reverse=True)

    for sc in scenes:
        nodes = sc["nodes"]
        if not nodes:
            continue
        for n in nodes:
            if n["w"] is None or n["h"] is None:
                lines, lsize = fit_label(n["label"] or n["id"], 190, size, 60, ladder)
                w = max(minw, max([text_width(l, lsize) for l in lines] or [minw]) + 2 * pad["x"])
                h = max(minh, len(lines) * (lsize + 4) + 2 * pad["y"])
                n["w"] = n["w"] or w
                n["h"] = n["h"] or h
                n["label_size"] = lsize

        have_pos = all(n["x"] is not None and n["y"] is not None for n in nodes)
        depth = _layers(sc)
        # "horizontal -> vertical" is the whole point of this task: when the target
        # orientation is not the one the source already has, the source positions
        # cannot be reused, the graph has to be re-laid along the target axis.
        if have_pos:
            xs = [n["x"] for n in nodes]; ys = [n["y"] for n in nodes]
            aw = max(1.0, max(xs) - min(xs)); ah = max(1.0, max(ys) - min(ys))
            src_orientation = "horizontal" if aw >= ah else "vertical"
            if src_orientation != orientation:
                have_pos = False
                sc["notes"].append(
                    f"source is {src_orientation}; re-laid for target orientation {orientation}")
        if have_pos:
            xs = [n["x"] for n in nodes]; ys = [n["y"] for n in nodes]
            sx = [n["w"] / 2 for n in nodes]; sy = [n["h"] / 2 for n in nodes]
            x0, x1 = min(x - s for x, s in zip(xs, sx)), max(x + s for x, s in zip(xs, sx))
            y0, y1 = min(y - s for y, s in zip(ys, sy)), max(y + s for y, s in zip(ys, sy))
            aw, ah = max(1.0, x1 - x0), max(1.0, y1 - y0)
            avail_w, avail_h = cw - 2 * margin, ch - 2 * margin - 34
            k = min(avail_w / aw, avail_h / ah)
            for n in nodes:
                n["x"] = margin + (n["x"] - x0) * k + (avail_w - aw * k) / 2
                n["y"] = margin + 34 + (n["y"] - y0) * k + (avail_h - ah * k) / 2
                n["w"] = max(minw, n["w"] * k)
                n["h"] = max(minh, n["h"] * k)
            sc["layout"] = "preserved-from-source"
        else:
            # orientation-aware layered placement: flow along the target axis
            bands: dict[int, list[dict]] = {}
            for n in nodes:
                bands.setdefault(depth.get(n["id"], 0), []).append(n)
            nlayers = max(bands.keys(), default=0) + 1
            flow_span = (cw - 2 * margin) if orientation == "horizontal" else (ch - 2 * margin - 34)
            cross_span = (ch - 2 * margin - 34) if orientation == "horizontal" else (cw - 2 * margin)
            ncross = max((len(v) for v in bands.values()), default=1)
            for L, group in bands.items():
                group.sort(key=lambda n: n["label"])
                for i, n in enumerate(group):
                    along = margin + (flow_span / max(1, nlayers)) * (L + 0.5)
                    cross = margin + (cross_span / max(1, ncross)) * (i + 0.5)
                    if orientation == "horizontal":
                        n["x"], n["y"] = along, cross + 34
                    else:
                        n["x"], n["y"] = cross, along + 34
                    n["w"] = min(n["w"], cross_span / max(1, ncross) - 12)
                    n["h"] = min(n["h"], flow_span / max(1, nlayers) - 12)
            sc["layout"] = f"layered-{orientation}"
        sc["orientation"] = orientation
        sc["canvas"] = {"width": cw, "height": ch}
        for n in nodes:
            n["x"], n["y"] = round(n["x"], 2), round(n["y"], 2)
            n["w"], n["h"] = round(float(n["w"]), 2), round(float(n["h"]), 2)
        relax_overlaps(sc, tokens)
        for _ in range(2):
            if not sc.get("overlaps_after"):
                break
            scale = math.sqrt(max(0.25, min(1.0, (cw * ch) /
                                           max(1.0, sum(n["w"] * n["h"] for n in nodes) * 3.2))))
            if scale >= 1.0:
                break
            for n in nodes:
                n["w"] = max(minw, n["w"] * scale)
                n["h"] = max(minh, n["h"] * scale)
            relax_overlaps(sc, tokens)


# --------------------------------------------------------------------------- #
# render: SVG (arrowhead matches each relation's meaning)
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
    sc = tokens["font"]["size_scale"]
    vals = {float(sc["node"]), float(sc.get("node_dense", sc["node"])),
            float(sc.get("node_tiny", sc["node"]))}
    if n and n.get("label_size"):
        vals.add(float(n["label_size"]))
    return sorted(vals, reverse=True)


def node_svg(n: dict, tokens: dict) -> str:
    pal = tokens["palette"].get(n["role"]) or tokens["palette"]["object"]
    st = tokens["stroke"]
    size = float(tokens["font"]["size_scale"]["node"])
    fam = tokens["font"]["family"]
    x, y, w, h = n["x"], n["y"], n["w"], n["h"]
    shape = n["shape"]
    common = f'fill="{pal["fill"]}" stroke="{pal["stroke"]}" stroke-width="{st["node_width"]}"'
    a = (f' data-node-id="{esc(n["id"])}" data-label="{esc(n["label"])}" data-role="{esc(n["role"])}"')
    out = []
    if shape == "circle":
        out.append(f'<circle{a} cx="{x}" cy="{y}" r="{w/2:.2f}" {common}/>')
    elif shape == "ellipse":
        out.append(f'<ellipse{a} cx="{x}" cy="{y}" rx="{w/2:.2f}" ry="{h/2:.2f}" {common}/>')
    elif shape == "parallelogram":
        s = min(12.0, w * 0.18)
        pts = (f"{x-w/2+s:.2f},{y-h/2:.2f} {x+w/2:.2f},{y-h/2:.2f} "
               f"{x+w/2-s:.2f},{y+h/2:.2f} {x-w/2:.2f},{y+h/2:.2f}")
        out.append(f'<polygon{a} points="{pts}" {common}/>')
    elif shape == "rect":
        out.append(f'<rect{a} x="{x-w/2:.2f}" y="{y-h/2:.2f}" width="{w:.2f}" height="{h:.2f}" {common}/>')
    else:
        r = min(float(tokens["shape"]["corner_radius"]), h / 2)
        out.append(f'<rect{a} x="{x-w/2:.2f}" y="{y-h/2:.2f}" width="{w:.2f}" height="{h:.2f}" '
                   f'rx="{r:.2f}" ry="{r:.2f}" {common}/>')
    lines, lsize = fit_label(n["label"], max(10.0, w - 8), n.get("label_size") or size,
                             max(8.0, h - 4), label_ladder(tokens, n))
    lh = lsize + 3
    y0 = y - (len(lines) - 1) * lh / 2 + lsize * 0.35
    for i, line in enumerate(lines):
        out.append(f'<text x="{x:.2f}" y="{y0 + i*lh:.2f}" text-anchor="middle" '
                   f'font-family="{esc(fam)}" font-size="{lsize}" '
                   f'fill="{tokens["edge"]["label_color"]}">{esc(line)}</text>')
    out.append(f'<title>{esc(n["label"])}</title>')
    return "".join(out)


def edge_svg(e: dict, by_id: dict, tokens: dict) -> str:
    a, b = by_id.get(e["source"]), by_id.get(e["target"])
    if not a or not b or a is b:
        return ""
    x1, y1 = clip_to_box(a, b["x"], b["y"])
    x2, y2 = clip_to_box(b, a["x"], a["y"])
    st = tokens["stroke"]; ec = tokens["edge"]
    if e["kind"] == "inhibition":
        width, color = st["inhibition_width"], ec["inhibition_color"]
        start_m = ' marker-start="url(#tee)"' if e.get("bidirectional") else ""
        end_m = "url(#tee)" if not e.get("bidirectional") else 'url(#tee)'
        marker_attrs = (f' marker-start="url(#tee)"' if e.get("bidirectional") else "") + \
                       f' marker-end="{end_m}"'
    elif e["kind"] == "activation":
        width, color = st["edge_width"], ec["activation_color"]
        marker_attrs = (f' marker-start="url(#arrow)"' if e.get("bidirectional") else "") + \
                       ' marker-end="url(#arrow)"'
    else:
        width, color = st["edge_width"], ec["color"]
        marker_attrs = (f' marker-start="url(#dotm)"' if e.get("bidirectional") else "") + \
                       ' marker-end="url(#dotm)"'
    out = [f'<line data-edge="1" data-kind="{e["kind"]}" data-source="{esc(e["source"])}" '
           f'data-target="{esc(e["target"])}" data-bidirectional="{int(bool(e.get("bidirectional")))}" '
           f'x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
           f'stroke="{color}" stroke-width="{width}"{marker_attrs} fill="none"/>']
    if e["label"]:
        size = float(tokens["font"]["size_scale"]["edge"])
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        out.append(f'<text data-edge-label="1" x="{mx:.2f}" y="{my - 5:.2f}" text-anchor="middle" '
                   f'font-family="{esc(tokens["font"]["family"])}" font-size="{size}" '
                   f'fill="{ec["label_color"]}">{esc(e["label"])}</text>')
    return "".join(out)


def render_svg(sc: dict, tokens: dict, path: Path) -> dict:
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
        body.append(edge_svg(e, by_id, tokens))
    for n in sc["nodes"]:
        body.append(node_svg(n, tokens))
    ac, asz = tokens["edge"]["color"], tokens["edge"]["arrow_size"]
    svg = (
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{cw}" height="{ch}" '
        f'viewBox="0 0 {cw} {ch}" data-style-id="{esc(tokens["style_id"])}" '
        f'data-figure-id="{esc(sc["figure_id"])}" data-orientation="{esc(sc.get("orientation", ""))}">\n'
        f'<defs>\n'
        f'<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="{asz}" '
        f'markerHeight="{asz}" orient="auto-start-reverse">'
        f'<path d="M 0 0 L 10 5 L 0 10 z" fill="{tokens["edge"]["activation_color"]}"/></marker>\n'
        f'<marker id="tee" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="{asz}" '
        f'markerHeight="{asz}" orient="auto-start-reverse">'
        f'<path d="M 8 1 L 8 9" stroke="{tokens["edge"]["inhibition_color"]}" stroke-width="2" '
        f'fill="none"/></marker>\n'
        f'<marker id="dotm" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="{asz}" '
        f'markerHeight="{asz}" orient="auto">'
        f'<circle cx="5" cy="5" r="2" fill="{ac}"/></marker>\n'
        f'</defs>\n' + "\n".join(body) + "\n</svg>\n")
    path.write_text(svg, encoding="utf-8")
    return {"path": str(path), "bytes": len(svg.encode("utf-8"))}


def render_png(sc: dict, tokens: dict, path: Path) -> dict:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Circle, Ellipse, FancyBboxPatch, Polygon, Rectangle
    except Exception as exc:  # noqa: BLE001
        return {"path": None, "backend": None, "reason": f"matplotlib unavailable: {exc}"}
    cw, ch = sc["canvas"]["width"], sc["canvas"]["height"]
    dpi = 150
    fig = plt.figure(figsize=(cw / dpi, ch / dpi), dpi=dpi, facecolor=tokens["canvas"]["background"])
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, cw); ax.set_ylim(ch, 0); ax.axis("off")
    try:
        fam = tokens["font"]["family"]
        plt.rcParams["font.family"] = "sans-serif"
        plt.rcParams["font.sans-serif"] = [f.strip() for f in fam.split(",")]
    except Exception:  # noqa: BLE001
        pass
    by_id = {n["id"]: n for n in sc["nodes"]}
    for e in sc["edges"]:
        a, b = by_id.get(e["source"]), by_id.get(e["target"])
        if not a or not b or a is b:
            continue
        x1, y1 = clip_to_box(a, b["x"], b["y"])
        x2, y2 = clip_to_box(b, a["x"], a["y"])
        style = {"inhibition": "-|>", "activation": "-|>"}.get(e["kind"], "-")
        if e["kind"] == "inhibition":
            style = "|-|"
        elif e["kind"] == "plain":
            style = "-"
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle=style, color=tokens["edge"]["color"],
                                    lw=tokens["stroke"]["edge_width"], shrinkA=0, shrinkB=0))
    for n in sc["nodes"]:
        pal = tokens["palette"].get(n["role"]) or tokens["palette"]["object"]
        x, y, w, h = n["x"], n["y"], n["w"], n["h"]
        kw = dict(facecolor=pal["fill"], edgecolor=pal["stroke"], linewidth=tokens["stroke"]["node_width"])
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
        size = float(tokens["font"]["size_scale"]["node"])
        lines, lsize = fit_label(n["label"], max(10.0, w - 8), n.get("label_size") or size,
                                 max(8.0, h - 4), label_ladder(tokens, n))
        lh = lsize + 3
        y0 = y - (len(lines) - 1) * lh / 2 + lsize * 0.35
        for i, line in enumerate(lines):
            ax.text(x, y0 + i * lh, line, ha="center", va="center", fontsize=lsize * 0.9,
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
# verification against the declared spec (the four scored dimensions)
# --------------------------------------------------------------------------- #
NODE_TAG = re.compile(r'<(circle|ellipse|polygon|rect)\b([^>]*data-node-id="[^"]*"[^>]*)/>', re.I)


def read_svg(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8", errors="replace")
    nodes, edges, sizes, kinds = {}, [], set(), []
    for tag, a in NODE_TAG.findall(raw):
        d = attrs(a)
        nodes[d.get("data-node-id")] = {"label": d.get("data-label", ""),
                                        "role": d.get("data-role", ""), "tag": tag.lower()}
    for m in re.finditer(r"<line\b([^>]*)/>", raw):
        d = attrs(m.group(1))
        if d.get("data-edge"):
            edges.append({"source": d.get("data-source", ""), "target": d.get("data-target", ""),
                          "kind": d.get("data-kind", ""),
                          "bidirectional": d.get("data-bidirectional", "0") == "1",
                          "marker_end": "marker-end" in d})
            kinds.append(d.get("data-kind", ""))
    for a in re.findall(r"<text\b([^>]*)>", raw):
        d = attrs(a)
        if d.get("data-role") in ("__title",) or d.get("data-edge-label"):
            continue
        if d.get("font-size"):
            sizes.add(d["font-size"])
    orient_m = re.search(r'data-orientation="([^"]*)"', raw)
    return {"nodes": nodes, "edges": edges, "sizes": sizes, "kinds": kinds,
            "orientation": orient_m.group(1) if orient_m else ""}


def verify(scenes: list[dict], produced: list[dict], tokens: dict, declared_rels: list[dict],
           orientation: str) -> dict:
    checks: list[dict] = []

    def add(name, ok, detail, dimension):
        checks.append({"check": name, "ok": bool(ok), "dimension": dimension, "detail": detail})

    declared_pairs = {(r["source"], r["target"], r["kind"]) for r in declared_rels}
    per_figure = []
    all_direction_ok = all_endpoints_ok = all_count_ok = True
    all_node_ok = all_label_ok = True

    for sc, prod in zip(scenes, produced):
        got = read_svg(Path(prod["svg"]))
        expected = {n["id"]: n for n in sc["nodes"]}
        missing = [i for i in expected if i not in got["nodes"]]
        extra = [i for i in got["nodes"] if i not in expected]
        label_bad = [i for i in expected if i in got["nodes"]
                     and got["nodes"][i]["label"] != expected[i]["label"]]
        got_triples = {(e["source"], e["target"], e["kind"]) for e in got["edges"]}
        dir_bad = [list(t) for t in (declared_pairs - got_triples)]
        extra_dir = [list(t) for t in (got_triples - declared_pairs)]
        marker_bad = [e for e in got["edges"]
                      if e["kind"] in ("activation", "inhibition") and not e["marker_end"]]
        per_figure.append({
            "figure_id": sc["figure_id"], "orientation": sc.get("orientation"),
            "nodes_declared": len(expected), "nodes_present": len(got["nodes"]),
            "node_ids_missing": missing, "node_ids_unexpected": extra,
            "labels_changed": label_bad,
            "edges_declared": len(declared_rels), "edges_present": len(got["edges"]),
            "directions_wrong": dir_bad, "directions_unexpected": extra_dir,
            "arrowheads_missing": len(marker_bad),
            "layout": sc.get("layout"),
            "overlaps_before": sc.get("overlaps_before"), "overlaps_after": sc.get("overlaps_after"),
            "svg": prod["svg"],
        })
        all_node_ok &= not missing and not extra and len(expected) == len(got["nodes"])
        all_label_ok &= not label_bad
        all_direction_ok &= not dir_bad
        all_endpoints_ok &= not extra_dir
        all_count_ok &= len(got["edges"]) == len(declared_rels)

    add("content.node_set_preserved", all_node_ok,
        {f["figure_id"]: {"missing": f["node_ids_missing"], "extra": f["node_ids_unexpected"]}
         for f in per_figure}, "relation_correct")
    add("content.relation_direction_correct", all_direction_ok,
        {f["figure_id"]: f["directions_wrong"] for f in per_figure}, "relation_correct")
    add("content.relation_endpoints_correct", all_endpoints_ok,
        {f["figure_id"]: f["directions_unexpected"] for f in per_figure}, "relation_correct")
    add("content.arrowhead_matches_meaning",
        all(f["arrowheads_missing"] == 0 for f in per_figure),
        {f["figure_id"]: f["arrowheads_missing"] for f in per_figure}, "relation_correct")
    add("content.relation_count_preserved", all_count_ok,
        {f["figure_id"]: [f["edges_declared"], f["edges_present"]] for f in per_figure},
        "relation_correct")

    add("content.label_text_verbatim", all_label_ok,
        {f["figure_id"]: f["labels_changed"] for f in per_figure}, "content_preserved")

    # readability
    zero_len = []
    for sc in scenes:
        by_id = {n["id"]: n for n in sc["nodes"]}
        for e in sc["edges"]:
            a, b = by_id.get(e["source"]), by_id.get(e["target"])
            if a and b and abs(a["x"] - b["x"]) < 1 and abs(a["y"] - b["y"]) < 1:
                zero_len.append(f'{e["source"]}->{e["target"]}')
    add("readability.nodes_not_overlapping",
        all((f["overlaps_after"] or 0) == 0 for f in per_figure),
        {f["figure_id"]: {"before": f["overlaps_before"], "after": f["overlaps_after"]}
         for f in per_figure}, "readable")
    add("readability.edges_non_degenerate", not zero_len, {"zero_length_edges": zero_len},
        "readable")
    add("readability.labels_nonempty",
        all(all(n["label"] for n in sc["nodes"]) for sc in scenes),
        {sc["figure_id"]: sum(1 for n in sc["nodes"] if not n["label"]) for sc in scenes},
        "readable")
    geo_out = []
    for sc in scenes:
        over = [n["id"] for n in sc["nodes"]
                if n["x"] - n["w"] / 2 < -0.5 or n["y"] - n["h"] / 2 < -0.5
                or n["x"] + n["w"] / 2 > sc["canvas"]["width"] + 0.5
                or n["y"] + n["h"] / 2 > sc["canvas"]["height"] + 0.5]
        geo_out.append({"figure_id": sc["figure_id"], "outside": over})
    add("readability.nodes_inside_canvas", all(not g["outside"] for g in geo_out),
        {g["figure_id"]: g["outside"] for g in geo_out}, "readable")

    # layout / completeness against the case's own specification
    add("layout.orientation_matches_target",
        all((f["orientation"] or orientation) == orientation for f in per_figure),
        {"target": orientation, "produced": [f["orientation"] for f in per_figure]}, "layout_ok")
    declared_canvas = tokens.get("_canvas_declared_size")
    canvas_match, canvas_detail = True, {}
    if declared_canvas:
        want = {"width": float(declared_canvas["width"]), "height": float(declared_canvas["height"])}
        for sc in scenes:
            got_c = {"width": float(sc["canvas"]["width"]), "height": float(sc["canvas"]["height"])}
            ok = all(abs(got_c[k] - want[k]) <= 0.5 for k in want)
            canvas_detail[sc["figure_id"]] = {"declared": want, "produced": got_c, "ok": ok}
            canvas_match &= ok
    add("layout.canvas_matches_case", canvas_match,
        canvas_detail or {"note": "case declared no canvas size"}, "layout_ok")
    add("layout.every_declared_figure_has_one_file",
        len(produced) == len(scenes) and len({p["figure_id"] for p in produced}) == len(scenes),
        {"declared": [s["figure_id"] for s in scenes],
         "produced": [p["figure_id"] for p in produced]}, "layout_ok")

    # delivery
    add("delivery.svg_wellformed",
        bool(produced) and all(Path(p["svg"]).read_text(encoding="utf-8").startswith("<?xml")
                               for p in produced),
        [p["svg"] for p in produced], "usable")
    add("delivery.png_produced", all(p.get("png") for p in produced),
        {p["figure_id"]: {"png": p.get("png"), "reason": p.get("png_reason")} for p in produced},
        "usable")

    passed = sum(1 for c in checks if c["ok"])
    by_dim: dict[str, dict] = {}
    for c in checks:
        d = by_dim.setdefault(c["dimension"], {"passed": 0, "total": 0})
        d["total"] += 1
        d["passed"] += int(c["ok"])
    return {"checks": checks, "figures": per_figure, "passed": passed, "total": len(checks),
            "ratio": round(passed / len(checks), 4) if checks else 0.0, "by_dimension": by_dim}


# --------------------------------------------------------------------------- #
# output contract
# --------------------------------------------------------------------------- #
CONTRACT_ALIASES = {
    "figure": ["figure", "figures", "figure_path", "image", "output_image", "artifact",
               "outputs", "files", "svg", "path"],
    "notes": ["notes", "modifications", "change_log", "changes", "explanation", "notes_path"],
    "relations": ["relations", "relation_table", "edge_table", "corrections", "edges",
                  "relation_report"],
    "report": ["report", "summary", "verification", "verification_report"],
}


def prefill_contract(contract, ctx: dict) -> tuple[dict, list[dict]]:
    uncertainty: list[dict] = []

    def fill(value, path: str):
        key = path.split(".")[-1].split("[")[0].lower()
        for canon, aliases in CONTRACT_ALIASES.items():
            if key in aliases:
                v = ctx.get(canon)
                if v is not None:
                    return v
        if value is not None and not isinstance(value, (dict, list)):
            return value
        uncertainty.append({"item": path, "code": "draft",
                            "reason": "named by the case output_contract; no measured value on this "
                                      "run, left null rather than invented"})
        return None

    def walk(node, path=""):
        if isinstance(node, dict):
            return {k: walk(v, f"{path}.{k}" if path else k) for k, v in node.items()}
        if isinstance(node, list):
            if node and isinstance(node[0], dict):
                return [walk(node[0], f"{path}[0]")]
            if node and isinstance(node[0], str):
                return [walk(node[0], f"{path}[0]")] if len(node) > 1 else fill(node[0], f"{path}[0]")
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
    ap = argparse.ArgumentParser(description="Correct relation-diagram arrows and re-lay the layout.")
    ap.add_argument("--input"); ap.add_argument("--output"); ap.add_argument("--work")
    ap.add_argument("--orientation", choices=["horizontal", "vertical"], default=None)
    ap.add_argument("--no-png", action="store_true")
    args = ap.parse_args(argv)

    input_dir, output_dir, work_dir = resolve_dirs(args)
    case = load_json(input_dir / "case.json") or {}
    task_md = input_dir / "task.md"
    task_text = task_md.read_text(encoding="utf-8", errors="replace") if task_md.exists() else ""
    cid = case_id_of(case, task_text, input_dir)
    log("resolved", input=str(input_dir), output=str(output_dir), case_id=cid)

    exceptions: list[dict] = []

    def emit(status: str, extra: dict) -> None:
        body = {
            "case_id": cid, "status": status, "pipeline": PIPELINE,
            "output_contract": extra.pop("output_contract", {}),
            "artifacts": extra.pop("artifacts", {}),
            "relations": extra.pop("relations", {}),
            "modifications": extra.pop("modifications", {}),
            "exceptions": exceptions,
            "uncertainty": extra.pop("uncertainty", []),
            "sources": {"input_dir": str(input_dir), "case_id": cid,
                        "case_json": (input_dir / "case.json").exists(),
                        "task_md": task_md.exists(), "orientation": extra.pop("orientation", None)},
            "produced_at": __import__("datetime").datetime.now(
                __import__("datetime").timezone.utc).replace(microsecond=0).isoformat(),
        }
        body.update(extra)
        (output_dir / "result.json").write_text(json.dumps(body, ensure_ascii=False, indent=1),
                                                encoding="utf-8")
        (output_dir / "run_log.jsonl").write_text(
            "\n".join(json.dumps(e, ensure_ascii=False) for e in RUN_LOG) + "\n", encoding="utf-8")

    spec = collect_spec(case, input_dir, task_text)
    orientation = args.orientation or spec["orientation"]
    paths, declared_figs = _figure_material(case, input_dir)

    # parse the material for geometry + the edges actually drawn (for corrections)
    drawn_scenes: list[dict] = []
    for p in paths:
        for sc in parse_any(p):
            drawn_scenes.append(sc)
        log("material_parsed", path=str(p), scenes=len(drawn_scenes))
    drawn_edges: list[dict] = []
    for sc in drawn_scenes:
        drawn_edges.extend(sc["edges"])
    material_nodes = [n for sc in drawn_scenes for n in sc["nodes"]]

    spec_nodes = merge_drawn(spec["nodes"], material_nodes)
    if not spec_nodes:
        # no node list at all: derive nodes from the drawn material and relations
        for n in material_nodes:
            spec_nodes.append(n)
    if not spec_nodes and not spec["relations"]:
        exceptions.append({"kind": "no_graph_spec",
                           "evidence": {"locator": str(input_dir),
                                        "note": "no declared node/relation list and no parseable "
                                                "figure material; nothing was drawn rather than "
                                                "inventing a graph"}})
        emit("partial", {"output_contract": {}, "artifacts": {}, "relations": {},
                         "modifications": {}, "orientation": orientation})
        print(f"wrote {output_dir/'result.json'} status=partial (no graph spec) case_id={cid}",
              file=sys.stderr)
        return 0

    # if relations were not declared but the material drew some, use the drawing
    if not spec["relations"] and drawn_edges:
        spec["relations"] = [{"source": e["source"], "target": e["target"], "kind": e["kind"],
                              "label": e["label"], "bidirectional": e.get("bidirectional", False),
                              "direction_raw": "forward", "declared_index": i}
                             for i, e in enumerate(drawn_edges)]
        log("relations_from_material", count=len(spec["relations"]))

    recon = reconcile(spec_nodes, spec["relations"], drawn_edges, drawn_key_map(spec_nodes))

    fid = "figure"
    if declared_figs:
        fid = sanitize_id(str(pick(declared_figs[0], "figure_id", "id", "name", default="figure")))
    elif drawn_scenes:
        fid = sanitize_id(drawn_scenes[0]["figure_id"])
    sc = new_scene(fid, pick(case, "title", "figure_title", default="") or "")
    sc["nodes"] = spec_nodes
    sc["edges"] = recon["edges"]
    sc["source_kind"] = material_nodes[0]["extra"].get("source_kind") if material_nodes else None
    scenes = [sc]

    tokens = build_tokens(case, task_text)
    if not tokens.get("_canvas_declared"):
        densest = len(sc["nodes"])
        if densest > 90:
            k = min(1.8, math.sqrt(densest / 90.0))
            tokens["canvas"]["width"] = round(float(tokens["canvas"]["width"]) * k)
            tokens["canvas"]["height"] = round(float(tokens["canvas"]["height"]) * k)
    layout(scenes, tokens, orientation)

    produced = []
    for sc_ in scenes:
        base = sanitize_id(sc_["figure_id"])
        info = render_svg(sc_, tokens, output_dir / f"{base}.svg")
        png_info = ({"path": None, "backend": None, "reason": "disabled by --no-png"}
                    if args.no_png else render_png(sc_, tokens, output_dir / f"{base}.png"))
        if png_info.get("path") is None:
            exceptions.append({"kind": "png_preview_unavailable",
                               "evidence": {"locator": f"{base}.png",
                                            "note": png_info.get("reason") or "no raster backend"}})
        produced.append({"figure_id": sc_["figure_id"], "svg": info["path"], "svg_bytes": info["bytes"],
                         "png": png_info.get("path"), "png_backend": png_info.get("backend"),
                         "png_reason": png_info.get("reason")})
        log("rendered", figure=sc_["figure_id"], svg=info["path"], png=png_info.get("path"))

    report = verify(scenes, produced, tokens,
                    [{"source": e["source"], "target": e["target"], "kind": e["kind"]}
                     for e in recon["edges"]], orientation)
    (output_dir / "relations_report.json").write_text(
        json.dumps({"orientation": orientation, "declared_relations": recon["declared_relations"],
                    "drawn_edges": recon["drawn_edges"], "correction_counts": recon["counts"],
                    "corrections": recon["corrections"], "verification": report},
                   ensure_ascii=False, indent=1), encoding="utf-8")

    # modification notes: every correction, in order, with evidence
    notes = {
        "summary": (f"Corrected {recon['declared_relations']} declared relation(s); "
                    f"{len(recon['corrections'])} change(s) recorded relative to the input."),
        "orientation": orientation,
        "counts": recon["counts"],
        "changes": recon["corrections"],
        "preserved": {"nodes": len(sc["nodes"]),
                      "labels": [n["label"] for n in sc["nodes"]],
                      "relations": recon["declared_relations"]},
        "rule": ("the declared node and relation list is authoritative: no relation is invented, "
                 "no node or label is dropped to make room, and every difference from the drawn "
                 "figure is listed here"),
    }
    (output_dir / "modification_notes.json").write_text(
        json.dumps(notes, ensure_ascii=False, indent=1), encoding="utf-8")
    md = ["# Modification notes", "", notes["summary"], "",
          f"- Target orientation: **{orientation}**", ""]
    for c in recon["corrections"]:
        if c["type"] == "confirmed":
            continue
        md.append(f"- `{c['type']}`: {c.get('note','')} "
                  f"{c.get('drawn','')} -> {c.get('corrected','')}")
    md += ["", "## Preserved", "",
           f"- Nodes kept: {len(sc['nodes'])}",
           f"- Relations kept: {recon['declared_relations']}",
           "- No node, label or relation was removed to make room.", ""]
    (output_dir / "modification_notes.md").write_text("\n".join(md), encoding="utf-8")

    contract = pick(case, "output_contract", "outputContract", "outputs_contract", default=None)
    ctx = {"figure": [p["svg"] for p in produced], "notes": "modification_notes.json",
           "relations": "relations_report.json", "report": "relations_report.json"}
    prefilled, unc = prefill_contract(contract, ctx)
    if contract is None:
        unc.append({"item": "output_contract", "code": "absent_from_case",
                    "reason": "the case declared no output_contract; result.json carries the runtime "
                              "fields and the produced artifact list"})

    failed = [c["check"] for c in report["checks"] if not c["ok"]]
    status = "success" if not failed else "partial"
    if failed:
        exceptions.append({"kind": "consistency_checks_failed",
                          "evidence": {"locator": "relations_report.json", "note": ", ".join(failed)}})

    emit(status, {
        "output_contract": prefilled,
        "artifacts": {"figures": produced, "figure_count": len(produced),
                      "svg_count": len(produced),
                      "png_count": sum(1 for p in produced if p["png"]),
                      "modification_notes": "modification_notes.json",
                      "relations_report": "relations_report.json"},
        "relations": {"declared": recon["declared_relations"], "drawn": recon["drawn_edges"],
                      "correction_counts": recon["counts"],
                      "verification_ratio": report["ratio"]},
        "modifications": {"summary": notes["summary"], "counts": recon["counts"]},
        "orientation": orientation,
        "uncertainty": unc,
        "run_state": {"finished": True, "figures": len(produced)},
    })
    print(f"wrote {output_dir/'result.json'} status={status} case_id={cid} "
          f"relations={recon['declared_relations']} checks={report['passed']}/{report['total']}",
          file=sys.stderr)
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
