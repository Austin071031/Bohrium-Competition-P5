#!/usr/bin/env python3
"""PNG re-export: the package's own tools/svg2png.py first, honest fallback.

The contest package ships a converter; the repaired figure.png must be the
rasterisation of the repaired figure.svg, so the provided tool is always
preferred. Its CLI is discovered from its source (positional or flagged),
never assumed. If the tool is absent or fails, an internal Pillow renderer
produces the raster and the run records exporter='internal_fallback' with
the reason — it never silently passes a stale or fabricated PNG.
"""
from __future__ import annotations

import re
import struct
import subprocess
import sys
from pathlib import Path


def png_size(path):
    try:
        with open(path, "rb") as f:
            head = f.read(24)
        if head[:8] != b"\x89PNG\r\n\x1a\n":
            return None
        w, h = struct.unpack(">II", head[16:24])
        return [w, h]
    except Exception:
        return None


def detect_cli(source):
    """Infer the converter CLI from argparse declarations in its source."""
    pos, opts = [], []
    for m in re.finditer(r"add_argument\(\s*([^)]*)\)", source, re.S):
        args = m.group(1)
        names = re.findall(r"['\"]([^'\"]+)['\"]", args)
        if not names:
            continue
        if names[0].startswith("-"):
            opts.append(names)
        else:
            pos.append(names[0])
    svg_flags = [n for group in opts for n in group
                 if n.lstrip("-").lower() in ("svg", "input", "src", "in", "i", "input_svg", "input-svg")]
    png_flags = [n for group in opts for n in group
                 if n.lstrip("-").lower() in ("png", "output", "out", "dst", "o", "output_png", "output-png")]
    return {"positional": pos, "svg_flags": svg_flags, "png_flags": png_flags}


def run_provided_tool(pkg_dir, svg_path, png_path):
    pkg_dir = Path(pkg_dir).resolve()
    svg_path = Path(svg_path).resolve()
    png_path = Path(png_path).resolve()
    tool = pkg_dir / "tools" / "svg2png.py"
    info = {"exporter": None, "tool": str(tool), "cli": None, "returncode": None, "error": None}
    if not tool.is_file():
        info["error"] = "tools/svg2png.py not present in package"
        return False, info
    source = tool.read_text(encoding="utf-8", errors="replace")
    cli = detect_cli(source)
    info["cli"] = cli
    attempts = []
    if len(cli["positional"]) >= 2:
        attempts.append([sys.executable, str(tool), str(svg_path), str(png_path)])
    if cli["svg_flags"] and cli["png_flags"]:
        attempts.append([sys.executable, str(tool), cli["svg_flags"][0], str(svg_path),
                         cli["png_flags"][0], str(png_path)])
    if not attempts:
        attempts.append([sys.executable, str(tool), str(svg_path), str(png_path)])
        attempts.append([sys.executable, str(tool), "--input", str(svg_path), "--output", str(png_path)])
    for cmd in attempts:
        try:
            proc = subprocess.run(cmd, cwd=str(pkg_dir), capture_output=True, text=True, timeout=240)
        except Exception as exc:
            info["error"] = f"{type(exc).__name__}: {exc}"
            continue
        info["returncode"] = proc.returncode
        info["cmd"] = cmd
        if proc.returncode == 0 and Path(png_path).is_file() and Path(png_path).stat().st_size > 0:
            info["exporter"] = "provided_tool"
            info["stdout_tail"] = (proc.stdout or "")[-400:]
            return True, info
        info["error"] = (proc.stderr or proc.stdout or "")[-400:]
    return False, info


def internal_render(svg_path, png_path, scale=2):
    """Fallback rasteriser for the template subset (Pillow). Honest, approximate."""
    from PIL import Image, ImageDraw, ImageFont
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from svgread import load as load_svg
    doc = load_svg(svg_path)
    w, h = int(doc.width), int(doc.height)
    img = Image.new("RGB", (w * scale, h * scale), "white")
    dr = ImageDraw.Draw(img)

    def font(size):
        for cand in ("/System/Library/Fonts/Supplemental/Arial.ttf",
                     "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf"):
            try:
                return ImageFont.truetype(cand, int(size))
            except Exception:
                continue
        return ImageFont.load_default()

    for r in doc.rects:
        dr.rectangle([r["x"] * scale, r["y"] * scale,
                      (r["x"] + r["w"]) * scale, (r["y"] + r["h"]) * scale],
                     fill=r["fill"] if r["fill"] != "none" else None)
    for ln in doc.lines:
        if ln["stroke"] == "none":
            continue
        dr.line([ln["x1"] * scale, ln["y1"] * scale, ln["x2"] * scale, ln["y2"] * scale],
                fill=ln["stroke"], width=max(1, int(ln["stroke_width"] * scale)))
    for c in doc.curves:
        if c["stroke"] == "none" or len(c["points"]) < 2:
            continue
        pts = [(x * scale, y * scale) for x, y in c["points"]]
        dr.line(pts, fill=c["stroke"], width=max(1, int(c["stroke_width"] * scale)))
    for t in doc.texts:
        txt = t["content"]
        if not txt.strip():
            continue
        f = font(t["font_size"] * scale)
        xx, yy = t["x"] * scale, t["y"] * scale
        tw = dr.textlength(txt, font=f)
        if t["anchor"] == "middle":
            xx -= tw / 2
        elif t["anchor"] == "end":
            xx -= tw
        if "rotate" in t["transform"]:
            m = re.search(r"rotate\(\s*([-\d.]+)", t["transform"])
            ang = float(m.group(1)) if m else -90
            tmp = Image.new("RGBA", (int(tw) + 8, int(t["font_size"] * scale) + 8), (0, 0, 0, 0))
            td = ImageDraw.Draw(tmp)
            td.text((0, 0), txt, fill=t["fill"], font=f)
            tmp = tmp.rotate(ang, expand=True)
            img.paste(tmp, (int(xx - tmp.width / 2), int(yy - tmp.height / 2)), tmp)
        else:
            dr.text((xx, yy - t["font_size"] * scale * 0.85), txt, fill=t["fill"], font=f)
    img.save(png_path)
    return {"exporter": "internal_fallback", "note": "Pillow approximation of the template subset"}


def export(pkg_dir, svg_path, out_png):
    ok, info = run_provided_tool(pkg_dir, svg_path, out_png)
    if not ok:
        try:
            fb = internal_render(svg_path, out_png)
            info.update(fb)
            info["fallback_reason"] = info.get("error")
            ok = Path(out_png).is_file()
        except Exception as exc:
            info["error"] = f"fallback failed: {type(exc).__name__}: {exc}"
            return False, info
    size = png_size(out_png)
    info["png_size"] = size
    return ok, info
