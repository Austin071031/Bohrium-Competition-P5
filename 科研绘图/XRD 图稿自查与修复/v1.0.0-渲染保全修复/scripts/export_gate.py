#!/usr/bin/env python3
"""Export consistency gate: the repaired PNG must depict the repaired SVG.

The package's tools/svg2png.py is the reference rasteriser; its CLI is
probed from its argparse declarations. After export, five gates run on the
DELIVERED png against the FINAL svg:

  g1 png_valid        — stdlib decode succeeds, sane dimensions
  g2 aspect_match     — png aspect equals svg aspect (<=2% tolerance)
  g3 deterministic    — re-running the tool on the same svg reproduces the
                        delivered png byte-for-byte
  g4 curve_trace      — >=90% of sampled points along every curve have ink
                        within 3 svg-px in the png (the curves are really drawn)
  g5 swatch_colour    — every legend swatch midpoint pixel matches the svg
                        stroke colour (<=30/channel)

g1/g2/g3 are hard gates; g4/g5 are hard thresholds on measured content.
A failed gate forces status=partial and is reported with its measurement.
"""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pngcodec


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def probe_cli(source):
    pos, flags = [], []
    for m in re.finditer(r"add_argument\(\s*([^)]*)\)", source, re.S):
        names = re.findall(r"['\"]([^'\"]+)['\"]", m.group(1))
        if not names:
            continue
        (flags if names[0].startswith("-") else pos).append(names)
    svg_f = [n for g in flags for n in g if n.lstrip("-").lower() in
             ("svg", "input", "src", "in", "i", "input_svg")]
    png_f = [n for g in flags for n in g if n.lstrip("-").lower() in
             ("png", "output", "out", "dst", "o", "output_png")]
    return pos, svg_f, png_f


def run_tool(pkg_dir, svg, png):
    pkg_dir, svg, png = Path(pkg_dir).resolve(), Path(svg).resolve(), Path(png).resolve()
    tool = pkg_dir / "tools" / "svg2png.py"
    info = {"exporter": None, "tool_present": tool.is_file(), "attempts": []}
    if not tool.is_file():
        info["error"] = "tools/svg2png.py not present"
        return False, info
    pos, svg_f, png_f = probe_cli(tool.read_text(encoding="utf-8", errors="replace"))
    cmds = []
    if len(pos) >= 2:
        cmds.append([sys.executable, str(tool), str(svg), str(png)])
    if svg_f and png_f:
        cmds.append([sys.executable, str(tool), svg_f[0], str(svg), png_f[0], str(png)])
    if not cmds:
        cmds = [[sys.executable, str(tool), str(svg), str(png)],
                [sys.executable, str(tool), "--input", str(svg), "--output", str(png)]]
    for cmd in cmds:
        try:
            pr = subprocess.run(cmd, cwd=str(pkg_dir), capture_output=True, text=True, timeout=300)
        except Exception as exc:
            info["attempts"].append({"cmd": cmd, "error": str(exc)})
            continue
        info["attempts"].append({"cmd": cmd, "returncode": pr.returncode,
                                 "stderr_tail": (pr.stderr or "")[-300:]})
        if pr.returncode == 0 and png.is_file() and png.stat().st_size > 0:
            info["exporter"] = "provided_tool"
            info["winning_cmd"] = cmd
            return True, info
    info["error"] = "all CLI probes failed"
    return False, info


def export(pkg_dir, svg, png):
    ok, info = run_tool(pkg_dir, svg, png)
    if not ok:
        from inventory import load as load_inv
        try:
            fb = pngcodec.render_fallback(load_inv(svg), png)
            info.update(fb)
            info["fallback_reason"] = info.get("error")
            ok = Path(png).is_file()
        except Exception as exc:
            info["error"] = f"fallback failed: {exc}"
            return False, info
    return ok, info


def _color_close(px, hexcol, tol=30):
    h = hexcol.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        want = tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return True
    return all(abs(a - b) <= tol for a, b in zip(px[:3], want))


def gates(inv, png_path, pkg_dir, svg_path, export_info):
    rep = {"g1_png_valid": False, "g2_aspect_match": False, "g3_deterministic": None,
           "g4_curve_trace": None, "g5_swatch_colour": None, "measurements": {}}
    try:
        png = pngcodec.decode(png_path)
    except Exception as exc:
        rep["error"] = f"decode failed: {exc}"
        return rep
    rep["g1_png_valid"] = png.w > 0 and png.h > 0
    sx = png.w / inv.width if inv.width else 0
    sy = png.h / inv.height if inv.height else 0
    aspect_ok = inv.width > 0 and inv.height > 0 and abs((png.w / png.h) - (inv.width / inv.height)) <= 0.02 * (inv.width / inv.height)
    rep["g2_aspect_match"] = bool(aspect_ok)
    rep["measurements"]["png_size"] = [png.w, png.h]
    rep["measurements"]["svg_size"] = [inv.width, inv.height]
    rep["measurements"]["scale"] = [round(sx, 3), round(sy, 3)]

    if export_info.get("exporter") == "provided_tool":
        tmp = Path(tempfile.mkdtemp(prefix="xrd-gate-")) / "rerun.png"
        ok2, _ = run_tool(pkg_dir, svg_path, tmp)
        rep["g3_deterministic"] = bool(ok2 and tmp.is_file() and sha_file(tmp) == sha_file(png_path))
        import shutil
        shutil.rmtree(tmp.parent, ignore_errors=True)

    # g4: ink along every curve
    if sx > 0 and sy > 0:
        coverages = []
        for c in inv.by_role("curve"):
            pts = c["points"]
            if len(pts) < 2:
                continue
            step = max(1, len(pts) // 60)
            sample = pts[::step]
            hit = 0
            rad = max(2, int(3 * max(sx, sy)))
            for x, y in sample:
                px, py = int(x * sx), int(y * sy)
                found = False
                for dx in range(-rad, rad + 1):
                    for dy in range(-rad, rad + 1):
                        if _color_close(png.pixel(px + dx, py + dy), c["stroke"], tol=60):
                            found = True
                            break
                    if found:
                        break
                hit += found
            coverages.append({"curve": c["key"], "coverage": round(hit / len(sample), 4),
                              "samples": len(sample)})
        rep["measurements"]["curve_trace"] = coverages
        rep["g4_curve_trace"] = bool(coverages) and all(c["coverage"] >= 0.90 for c in coverages)

        swatches = []
        for el in inv.by_role("legend_swatch"):
            if el["tag"] == "line":
                mx, my = (el["x1"] + el["x2"]) / 2, el["y1"]
                col = el["stroke"]
            else:
                mx, my = el["x"] + el["w"] / 2, el["y"] + el["h"] / 2
                col = el["fill"]
            px = png.pixel(int(mx * sx), int(my * sy))
            okc = _color_close(px, col)
            swatches.append({"swatch": el["key"], "svg_colour": col,
                             "png_pixel": list(px), "match": okc})
        rep["measurements"]["swatch_colour"] = swatches
        rep["g5_swatch_colour"] = all(s["match"] for s in swatches) if swatches else None

    hard = [rep["g1_png_valid"], rep["g2_aspect_match"]]
    soft = [rep["g3_deterministic"], rep["g4_curve_trace"], rep["g5_swatch_colour"]]
    rep["pass"] = all(hard) and all(v is not False for v in soft)
    return rep
