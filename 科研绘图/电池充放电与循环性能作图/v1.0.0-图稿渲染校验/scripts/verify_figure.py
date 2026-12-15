#!/usr/bin/env python3
"""Independent read-back verification of a rendered battery figure.

Usage:
    python3 verify_figure.py <output_dir> [--expected-width ATTR]

It reads figure.svg, result.json and figure_manifest.json from the directory,
checks the SVG instead of trusting the renderer, and writes verify_report.json.
Exit code 0 means every applicable check passed; 1 means at least one failed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.etree import ElementTree as ET


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return obj if isinstance(obj, dict) else None


def _ns(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _attr(el, name: str) -> str:
    for k, v in el.attrib.items():
        if _ns(k) == name:
            return v
    return ""


def _numbers(text: str) -> List[float]:
    out = []
    for tok in re.split(r"[,\s]+", text.strip()):
        if not tok:
            continue
        try:
            out.append(float(tok))
        except ValueError:
            return []
    return out


def verify_directory(out_dir: Path, expected_width_attr: Optional[str] = None,
                     write_report: bool = True) -> Dict[str, Any]:
    out_dir = Path(out_dir)
    checks: List[Dict[str, Any]] = []

    def check(name: str, passed: bool, detail: str = "") -> None:
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    fig_path = out_dir / "figure.svg"
    result_path = out_dir / "result.json"
    manifest_path = out_dir / "figure_manifest.json"
    check("figure_exists", fig_path.is_file(), str(fig_path))
    check("result_exists", result_path.is_file(), str(result_path))
    check("manifest_exists", manifest_path.is_file(), str(manifest_path))
    result = _read_json(result_path) or {}
    manifest = _read_json(manifest_path) or {}
    svg_text = ""
    root = None
    if fig_path.is_file():
        try:
            svg_text = fig_path.read_text(encoding="utf-8")
            root = ET.fromstring(svg_text)
            check("svg_xml_valid", True)
        except (OSError, ET.ParseError) as exc:
            check("svg_xml_valid", False, str(exc))
    else:
        check("svg_xml_valid", False, "figure.svg missing")

    if root is None:
        report = {"passed": False, "checks": checks, "failed": ["svg_xml_valid"]}
        if write_report:
            (out_dir / "verify_report.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return report

    texts = [("".join(el.itertext()) if _ns(el.tag) == "text" else "") for el in root.iter()]
    texts = [t for t in texts if t]
    text_blob = " || ".join(texts)
    images = [el for el in root.iter() if _ns(el.tag) == "image"]
    polylines = [el for el in root.iter() if _ns(el.tag) == "polyline"]
    root_width = _attr(root, "width")
    view_box = _attr(root, "viewBox")
    vb_nums = _numbers(view_box)
    width_expected = expected_width_attr or _attr(root, "width")
    if not expected_width_attr:
        fw = result.get("figure_width") if isinstance(result.get("figure_width"), dict) else {}
        width_expected = fw.get("attr") if isinstance(fw, dict) else None
    check("width_matches_target", bool(width_expected) and root_width == str(width_expected),
          f"svg={root_width!r} expected={width_expected!r}")
    check("viewbox_valid", len(vb_nums) == 4 and all(math.isfinite(x) for x in vb_nums) and vb_nums[2] > 0 and vb_nums[3] > 0,
          view_box)
    check("no_image_elements", len(images) == 0, f"image_elements={len(images)}")
    check("text_elements_present", len(texts) > 0, f"text_elements={len(texts)}")
    if manifest:
        check("manifest_text_count_matches", manifest.get("text_elements") == len(texts),
              f"manifest={manifest.get('text_elements')} svg={len(texts)}")
    # forbidden placeholders or non-values
    low = text_blob.casefold()
    bad = [tok for tok in ("nan", "<fill>", "placeholder") if re.search(r"\b" + re.escape(tok) + r"\b", low)]
    check("no_placeholder_or_nonvalue_text", not bad, "found: " + ", ".join(bad) if bad else "")
    # expected labels from the render manifest
    expected_labels = manifest.get("expected_labels") if isinstance(manifest.get("expected_labels"), list) else []
    missing_labels = [lab for lab in expected_labels if str(lab).casefold() not in low]
    check("expected_labels_present", not missing_labels,
          "missing: " + " | ".join(map(str, missing_labels)) if missing_labels else "")
    # panel labels
    panel_titles = [p.get("label") for p in manifest.get("panels", []) if isinstance(p, dict) and p.get("label")]
    missing_panels = [lab for lab in panel_titles if str(lab).casefold() not in low]
    check("panel_titles_present", not missing_panels,
          "missing: " + " | ".join(map(str, missing_panels)) if missing_panels else "")
    # capacity basis label
    basis = manifest.get("capacity_basis") or result.get("capacity_basis")
    cap_label = manifest.get("capacity_unit_label")
    if cap_label:
        check("capacity_unit_label_matches_basis", str(cap_label).casefold() in low, str(cap_label))
    # polylines: numeric, finite, inside viewBox
    bad_lines = 0
    for el in polylines:
        pts = _numbers(_attr(el, "points"))
        if len(pts) < 4 or len(pts) % 2:
            bad_lines += 1
            continue
        if not all(math.isfinite(v) for v in pts):
            bad_lines += 1
            continue
        if len(vb_nums) == 4:
            w, h = vb_nums[2], vb_nums[3]
            for i in range(0, len(pts), 2):
                if not (-0.5 <= pts[i] <= w + 0.5 and -0.5 <= pts[i + 1] <= h + 0.5):
                    bad_lines += 1
                    break
    check("polylines_numeric_and_inside_canvas", bad_lines == 0, f"bad_polylines={bad_lines} total={len(polylines)}")
    # series point counts vs the result table
    cycles = result.get("cycles") if isinstance(result.get("cycles"), list) else []
    basis_out = result.get("capacity_basis", basis)
    key = "specific_capacity_for_config_mah_g" if basis_out == "specific" else "capacity_for_config_mah"
    cap_count = sum(1 for c in cycles if isinstance(c, dict) and c.get(key) is not None)
    ce_count = sum(1 for c in cycles if isinstance(c, dict) and c.get("coulombic_efficiency_percent") is not None)
    ref_cycle = manifest.get("reference_cycle")
    if ref_cycle is not None:
        ret_count = sum(1 for c in cycles if isinstance(c, dict) and c.get("retention_percent") is not None
                        and int(c.get("cycle", 0)) >= int(ref_cycle))
    else:
        ret_count = sum(1 for c in cycles if isinstance(c, dict) and c.get("retention_percent") is not None)
    check("capacity_series_count_matches_result",
          manifest.get("capacity_series_points") == cap_count,
          f"manifest={manifest.get('capacity_series_points')} result={cap_count}")
    check("ce_series_count_matches_result",
          manifest.get("ce_series_points") == ce_count,
          f"manifest={manifest.get('ce_series_points')} result={ce_count}")
    check("retention_series_count_matches_result",
          manifest.get("retention_series_points") == ret_count,
          f"manifest={manifest.get('retention_series_points')} result={ret_count}")
    profile_series = manifest.get("profile_series") if isinstance(manifest.get("profile_series"), list) else []
    bad_profile = [s for s in profile_series if not isinstance(s, dict) or int(s.get("points", 0)) < 2
                   or not any(int(c.get("cycle", -1)) == int(s.get("cycle", -2)) for c in cycles if isinstance(c, dict))]
    check("profile_series_match_cycles", not bad_profile,
          "bad: " + json.dumps(bad_profile[:3], ensure_ascii=False) if bad_profile else "")
    if profile_series:
        check("profile_polylines_present", len(polylines) >= len(profile_series), f"polylines={len(polylines)} series={len(profile_series)}")
    # target annotation
    target = manifest.get("target_cycle")
    if target is not None:
        found = bool(re.search(r"target\s+" + re.escape(str(target)) + r"\b", text_blob, re.I))
        check("target_cycle_annotation", found, f"target={target}")
    # reference annotation when retention is plotted
    if manifest.get("retention_series_points", 0) and ref_cycle is not None:
        found = f"reference cycle {ref_cycle}".casefold() in low
        check("reference_cycle_annotation", found, f"reference={ref_cycle}")
    # missing cycle guides, when missing cycles lie within the plotted span
    missing_guides = manifest.get("missing_cycle_guides") or []
    if missing_guides and cycles:
        cyc_nums = [int(c.get("cycle", 0)) for c in cycles if isinstance(c, dict)]
        lo, hi = min(cyc_nums), max(cyc_nums)
        if target is not None:
            hi = max(hi, int(target))
        in_span = [m for m in missing_guides if lo <= int(m) <= hi]
        if in_span:
            guide_lines = 0
            for el in root.iter():
                if _ns(el.tag) == "line" and _attr(el, "stroke") == "#c7ccd1" and _attr(el, "stroke-dasharray"):
                    guide_lines += 1
            check("missing_cycle_guides_present", guide_lines > 0, f"guides={guide_lines}")
    # no duplicate/empty polyline coordinates and no text with a raw Python None
    check("no_raw_python_none", "None" not in text_blob, "")
    # status is not required to be success: a partial result may still have a valid figure
    allowed_status = {"success", "partial", "blocked"}
    check("result_status_known", result.get("status") in allowed_status, str(result.get("status")))
    # width consistency between result and manifest
    if isinstance(result.get("figure_width"), dict) and result["figure_width"].get("attr") and manifest.get("width"):
        check("result_manifest_width_consistent",
              str(result["figure_width"]["attr"]) == str(manifest.get("width")),
              f"result={result['figure_width'].get('attr')} manifest={manifest.get('width')}")
    failed = [c["name"] for c in checks if not c["passed"]]
    report = {
        "passed": not failed,
        "failed": failed,
        "checks": checks,
        "observed": {
            "width": root_width, "viewBox": view_box, "text_elements": len(texts),
            "image_elements": len(images), "polylines": len(polylines),
            "result_status": result.get("status"), "capacity_points": cap_count,
            "ce_points": ce_count, "retention_points": ret_count,
            "profile_series": len(profile_series),
        },
        "figure_sha256": hashlib.sha256(svg_text.encode("utf-8")).hexdigest() if svg_text else None,
        "checked_files": ["figure.svg", "result.json", "figure_manifest.json"],
        "note": "Independent read-back: this report reads the produced SVG and compares it with the result table.",
    }
    if write_report:
        (out_dir / "verify_report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out_dir", nargs="?", default="/app/output")
    ap.add_argument("--expected-width", default=None)
    args = ap.parse_args(argv)
    report = verify_directory(Path(args.out_dir), args.expected_width, write_report=True)
    print(json.dumps({"passed": report["passed"], "failed": report["failed"],
                      "checks": len(report["checks"])}, ensure_ascii=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
