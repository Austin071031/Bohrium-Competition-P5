# B direction (render-contract): independent implementation module.
# This file is part of the curve-svg-render-contract skill.
"""Input discovery for the curve-digitize skill (direction A).

The platform mounts the case materials under /input.  A case can carry its
metadata in meta.json, in case.json, or in both; case.json may also carry the
case_id and the output_contract.  This module finds those pieces without
assuming one exact layout.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}
META_KEYS = {
    "x_axis", "xaxis", "xAxis", "x", "y_axis", "yaxis", "yAxis", "y",
    "axes", "series", "curves", "data_series", "dataSeries", "plot", "chart",
}
CONTRACT_KEYS = ("output_contract", "outputContract", "outputs_contract", "outputsContract")
IMAGE_KEYS = ("image", "image_path", "imagePath", "input_image", "inputImage",
              "figure", "figure_path", "figurePath", "curve", "curve_path",
              "chart", "chart_path", "plot", "plot_path", "picture", "picture_path",
              "file", "path")
CASE_ID_KEYS = ("case_id", "caseId", "case", "task_id", "taskId", "id")


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


def read_json(path, default=None):
    try:
        return json.loads(read_text(path))
    except Exception:
        return default


def _score_meta(obj):
    if not isinstance(obj, dict):
        return 0
    s = 0
    for k in META_KEYS:
        if k in obj:
            s += 1
    for nest in ("meta", "chart", "plot", "figure", "spec"):
        v = obj.get(nest)
        if isinstance(v, dict):
            s += _score_meta(v)
    return s


def _looks_like_image(value):
    return isinstance(value, str) and Path(value).suffix.lower() in IMAGE_SUFFIXES


def _resolve_path(value, base_dir, input_dir):
    if not isinstance(value, str) or not value.strip():
        return None
    p = Path(value)
    candidates = [p] if p.is_absolute() else [base_dir / p, input_dir / p]
    for c in candidates:
        if c.is_file():
            return c
    return None


def _image_from_obj(obj, base_dir, input_dir):
    if not isinstance(obj, dict):
        return None
    for k in IMAGE_KEYS:
        v = obj.get(k)
        if _looks_like_image(v):
            p = _resolve_path(v, base_dir, input_dir)
            if p:
                return p
        elif isinstance(v, dict):
            for kk in ("path", "file", "value", "image"):
                vv = v.get(kk)
                if _looks_like_image(vv):
                    p = _resolve_path(vv, base_dir, input_dir)
                    if p:
                        return p
    return None


def _contract_in_text(text):
    """Best-effort extraction of an output_contract JSON object from task.md."""
    if not text:
        return None
    m = re.search(r'"?output_contract"?\s*[:=]\s*(\{)', text)
    if not m:
        return None
    start = m.start(1)
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start:i + 1])
                except Exception:
                    return None
    return None


def discover(input_dir=None, image=None, meta=None):
    """Return a discovery dict; never raises for a missing optional file."""
    input_dir = Path(input_dir) if input_dir else Path("/input")
    if not input_dir.exists():
        input_dir = Path.cwd()
    input_dir = input_dir.resolve()

    json_files = sorted(p for p in input_dir.rglob("*.json") if p.is_file())
    case_path = None
    for p in json_files:
        if p.name.lower() == "case.json":
            case_path = p
            break
    case = read_json(case_path) if case_path else None
    task_path = next((p for p in sorted(input_dir.rglob("task.md")) if p.is_file()), None)
    task_text = read_text(task_path) if task_path else ""

    # meta: explicit argument, then meta.json, then the best meta-like JSON.
    meta_path = None
    if meta:
        meta_path = Path(meta)
        if not meta_path.is_absolute():
            meta_path = input_dir / meta_path
    if meta_path is None:
        for p in json_files:
            if p.name.lower() == "meta.json":
                meta_path = p
                break
    if meta_path is None:
        best, best_score = None, 0
        for p in json_files:
            if case_path and p == case_path:
                continue
            obj = read_json(p)
            sc = _score_meta(obj)
            if sc > best_score:
                best, best_score = p, sc
        if best_score >= 1:
            meta_path = best
    meta_obj = read_json(meta_path) if meta_path else None

    # If case.json points at a meta file, follow it.
    if isinstance(case, dict):
        for k in ("meta", "meta_path", "metaPath", "meta_file", "metaFile", "metadata"):
            v = case.get(k)
            if isinstance(v, dict):
                meta_obj = v
                meta_path = meta_path or case_path
                break
            if isinstance(v, str):
                p = _resolve_path(v, case_path.parent if case_path else input_dir, input_dir)
                if p:
                    meta_path = p
                    meta_obj = read_json(p)
                    break

    # Merge a meta sub-object / case-level axis data into the working meta.
    if isinstance(meta_obj, dict) and isinstance(meta_obj.get("meta"), dict):
        merged = dict(meta_obj)
        merged.update(meta_obj["meta"])
        meta_obj = merged
    if not _score_meta(meta_obj) and isinstance(case, dict) and _score_meta(case):
        meta_obj = dict(case)

    image_path = None
    if image:
        image_path = Path(image)
        if not image_path.is_absolute():
            image_path = input_dir / image_path
    if image_path is None:
        for obj in (case, meta_obj):
            p = _image_from_obj(obj, (case_path or meta_path or input_dir).parent, input_dir)
            if p:
                image_path = p
                break
    if image_path is None:
        images = sorted(p for p in input_dir.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES)
        preferred = ("curve", "chart", "figure", "plot", "image", "input")
        images.sort(key=lambda p: (not any(w in p.stem.lower() for w in preferred), str(p)))
        image_path = images[0] if images else None

    case_id = None
    for obj in (case, meta_obj):
        if isinstance(obj, dict):
            for k in CASE_ID_KEYS:
                v = obj.get(k)
                if isinstance(v, (str, int)) and str(v).strip():
                    case_id = str(v).strip()
                    break
        if case_id:
            break
    if not case_id:
        case_id = (image_path.stem if image_path else (meta_path.stem if meta_path else "case"))

    contract = None
    for obj in (case, meta_obj):
        if isinstance(obj, dict):
            for k in CONTRACT_KEYS:
                if k in obj and obj[k] is not None:
                    contract = obj[k]
                    break
        if contract is not None:
            break
    if contract is None:
        contract = _contract_in_text(task_text)
    if contract is None and isinstance(case, dict):
        for nest in ("meta", "chart", "plot", "figure"):
            v = case.get(nest)
            if isinstance(v, dict):
                for k in CONTRACT_KEYS:
                    if k in v:
                        contract = v[k]
                        break
            if contract is not None:
                break

    title = ""
    for obj in (case, meta_obj):
        if isinstance(obj, dict) and isinstance(obj.get("title"), str):
            title = obj["title"]
            break

    return {
        "input_dir": input_dir,
        "case_path": case_path,
        "case": case,
        "task_path": task_path,
        "task_text": task_text,
        "meta_path": meta_path,
        "meta": meta_obj,
        "image_path": image_path,
        "case_id": case_id,
        "contract": contract,
        "title": title,
    }
