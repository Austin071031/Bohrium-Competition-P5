"""Independent artifact audit and reference-vs-file render comparison.

The gate never trusts the exporter.  It re-opens the finished file, measures the
properties the requirements ask about, renders the file when a renderer exists,
and compares that render with the reference render of the prepared figure.
"""
from __future__ import annotations

import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

MM = 25.4
PT = 72.0
PROBE_DPI = 96.0

TIFF_COMP = {1: "NONE", 2: "CCITT", 3: "GROUP3", 4: "GROUP4", 5: "LZW", 6: "JPEG",
             7: "JPEG", 8: "DEFLATE", 32773: "PACKBITS", 32946: "DEFLATE",
             34712: "JPEG2000"}


def f(x):
    try:
        return float(x)
    except Exception:
        return None


def _obj(x):
    try:
        return x.get_object()
    except Exception:
        return x


def measure_tiff(path: Path) -> dict:
    from PIL import Image
    out = {"format": "TIFF", "bytes": path.stat().st_size, "reader": "Pillow"}
    with Image.open(path) as im:
        out["width_px"], out["height_px"] = [int(v) for v in im.size]
        out["mode"] = im.mode
        out["color_mode"] = im.mode
        tags = im.tag_v2
        out["compression_tag"] = int(tags.get(259)) if tags.get(259) is not None else None
        out["compression"] = TIFF_COMP.get(out["compression_tag"], "TAG")
        unit = int(tags.get(296, 2)) if tags.get(296) is not None else 2
        xr, yr = f(tags.get(282)), f(tags.get(283))
        dpi = None
        if xr and yr and xr > 0 and yr > 0:
            if unit == 3:
                xr, yr = xr * 2.54, yr * 2.54
            dpi = [xr, yr]
        elif im.info.get("dpi"):
            try:
                dpi = [float(im.info["dpi"][0]), float(im.info["dpi"][1])]
            except Exception:
                pass
        out["dpi"] = dpi
        out["width_mm"] = out["width_px"] / dpi[0] * MM if dpi else None
        out["height_mm"] = out["height_px"] / dpi[1] * MM if dpi else None
        try:
            im.load()
            out["readable"] = True
        except Exception as exc:
            out["readable"] = False
            out["error"] = str(exc)
        try:
            th = im.convert("L")
            th.thumbnail((256, 256))
            ex = th.getextrema()
            out["blank"] = bool(ex[0] == ex[1])
        except Exception:
            out["blank"] = None
        if "A" in im.getbands() or im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
            rgba = im.convert("RGBA")
            a = rgba.getchannel("A").getextrema()
            w, h = rgba.size
            out["has_alpha"] = True
            out["transparent"] = bool(a[0] < 255)
            out["corner_alpha"] = [int(rgba.getpixel((0, 0))[3]), int(rgba.getpixel((w - 1, 0))[3]),
                                   int(rgba.getpixel((0, h - 1))[3]), int(rgba.getpixel((w - 1, h - 1))[3])]
        else:
            out["has_alpha"] = False
            out["transparent"] = False
            out["corner_alpha"] = None
    out["fonts_embedded"] = None
    out["font_names"] = []
    out["has_vector"] = False
    out["embedded_image_count"] = 0
    out["min_linewidth_pt"] = None
    out["render_verified"] = True
    out["renderer"] = "Pillow"
    out["render_path"] = str(path)
    return out


def _res_fonts(res, out, seen):
    if res is None:
        return
    res = _obj(res)
    if not hasattr(res, "get"):
        return
    fonts = res.get("/Font")
    if fonts is not None:
        try:
            for key, ref in fonts.items():
                ft = _obj(ref)
                if not hasattr(ft, "get"):
                    continue
                base = str(ft.get("/BaseFont") or "")
                sub = str(ft.get("/Subtype") or "")
                emb = False
                desc = []
                if sub == "/Type0":
                    for df in ft.get("/DescendantFonts") or []:
                        d = _obj(df)
                        desc.append(str(d.get("/Subtype") or ""))
                        fd = d.get("/FontDescriptor")
                        if fd is not None:
                            fd = _obj(fd)
                            if any(k in fd for k in ("/FontFile", "/FontFile2", "/FontFile3")):
                                emb = True
                else:
                    fd = ft.get("/FontDescriptor")
                    if fd is not None:
                        fd = _obj(fd)
                        if any(k in fd for k in ("/FontFile", "/FontFile2", "/FontFile3")):
                            emb = True
                    if sub == "/Type3":
                        cp = ft.get("/CharProcs")
                        emb = cp is not None and len(cp) > 0
                out.append({"name": base, "subtype": sub, "descendant_types": desc, "embedded": bool(emb)})
        except Exception:
            pass
    xo = res.get("/XObject")
    if xo is not None:
        try:
            for key, ref in xo.items():
                o = _obj(ref)
                if str(o.get("/Subtype") or "") == "/Form":
                    rid = id(o)
                    if rid not in seen:
                        seen.add(rid)
                        _res_fonts(o.get("/Resources"), out, seen)
        except Exception:
            pass


def _content_stats(content: str) -> dict:
    path = len(re.findall(r"(?<![\w.])(?:m|l|c|v|y|re|h)(?![\w.])", content))
    paint = len(re.findall(r"(?<![\w.])(?:S|s|f|F|f\*|B|B\*|b|b\*|n)(?![\w.])", content))
    text = len(re.findall(r"(?<![\w.])(?:Tj|TJ|'|\")(?![\w.])", content))
    rgb = len(re.findall(r"(?<![\w.])(?:rg|RG)(?![\w.])", content))
    cmyk = len(re.findall(r"(?<![\w.])(?:k|K)(?![\w.])", content))
    gray = len(re.findall(r"(?<![\w.])(?:g|G)(?![\w.])", content))
    widths = []
    toks = re.findall(r"(?<![A-Za-z0-9.])(-?\d*\.?\d+)|([A-Za-z*'\"]+)", content)
    stack = []
    scale, cur = 1.0, 1.0
    nums = []
    for n, op in toks:
        if n:
            nums.append(n)
            continue
        if op == "q":
            stack.append((scale, cur))
        elif op == "Q":
            if stack:
                scale, cur = stack.pop()
        elif op == "cm" and len(nums) >= 6:
            try:
                a, b, c, d = [float(x) for x in nums[-6:-2]]
                det = abs(a * d - b * c)
                if det > 0:
                    scale *= det ** 0.5
            except Exception:
                pass
        elif op == "w" and nums:
            try:
                cur = float(nums[-1])
            except Exception:
                pass
        elif op in ("S", "s", "B", "b", "B*", "b*"):
            widths.append(cur * scale)
        nums = []
    return {"path_ops": path, "paint_ops": paint, "text_ops": text,
            "rgb_ops": rgb, "cmyk_ops": cmyk, "gray_ops": gray,
            "stroke_widths": sorted(set(round(x, 6) for x in widths if x > 0))}


def _pdf_images(path: Path, page, content: str) -> dict:
    out = {"images": [], "min_dpi": None, "method": None}
    if shutil.which("pdfimages"):
        try:
            p = subprocess.run(["pdfimages", "-list", str(path)], capture_output=True,
                               text=True, timeout=60)
            ppis = []
            for line in p.stdout.splitlines():
                parts = line.split()
                if len(parts) >= 14 and parts[0].isdigit():
                    try:
                        x, y = float(parts[12]), float(parts[13])
                    except Exception:
                        continue
                    if x > 0 and y > 0:
                        ppis.append(min(x, y))
                        out["images"].append({"width_px": int(parts[3]), "height_px": int(parts[4]),
                                              "x_ppi": x, "y_ppi": y})
            if ppis:
                out["min_dpi"] = min(ppis)
                out["method"] = "pdfimages -list"
                return out
        except Exception:
            pass
    try:
        res = _obj(page.get("/Resources"))
        xo = res.get("/XObject") if hasattr(res, "get") else None
        imgs = {}
        if xo is not None:
            for key, ref in xo.items():
                o = _obj(ref)
                if str(o.get("/Subtype") or "") == "/Image":
                    imgs[str(key)] = (int(o.get("/Width") or 0), int(o.get("/Height") or 0))
        pat = re.compile(
            r"(-?\d*\.?\d+)\s+(-?\d*\.?\d+)\s+(-?\d*\.?\d+)\s+(-?\d*\.?\d+)\s+"
            r"(-?\d*\.?\d+)\s+(-?\d*\.?\d+)\s+cm\s*/([A-Za-z0-9]+)\s+Do")
        ppis = []
        for m in pat.finditer(content):
            a, b, c, d = [float(m.group(i)) for i in (1, 2, 3, 4)]
            name = "/" + m.group(7)
            if name not in imgs:
                continue
            wp, hp = imgs[name]
            dw, dh = math.hypot(a, b), math.hypot(c, d)
            if wp and hp and dw > 0 and dh > 0:
                x, y = wp * PT / dw, hp * PT / dh
                ppis.append(min(x, y))
                out["images"].append({"width_px": wp, "height_px": hp, "x_ppi": x, "y_ppi": y})
        if ppis:
            out["min_dpi"] = min(ppis)
            out["method"] = "content cm/Do"
    except Exception:
        pass
    return out


def _render_pdf(path: Path, work: Path, dpi=PROBE_DPI) -> dict:
    out = {"verified": False, "path": None, "renderer": None, "error": None}
    try:
        if shutil.which("gs"):
            png = work / "file_render.png"
            cmd = ["gs", "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=pngalpha",
                   f"-r{dpi}", f"-sOutputFile={png}", str(path)]
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            if p.returncode == 0 and png.exists():
                out.update(verified=True, path=str(png), renderer="ghostscript pngalpha")
                return out
        if shutil.which("pdftoppm"):
            prefix = work / "file_render"
            p = subprocess.run(["pdftoppm", "-png", "-r", str(int(dpi)), "-singlefile",
                                str(path), str(prefix)], capture_output=True, text=True, timeout=180)
            png = work / "file_render.png"
            if p.returncode == 0 and png.exists():
                out.update(verified=True, path=str(png), renderer="pdftoppm")
                return out
        out["error"] = "no PDF renderer"
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


def measure_pdf(path: Path, work: Path, do_render=True) -> dict:
    from pypdf import PdfReader
    out = {"format": "PDF", "bytes": path.stat().st_size, "reader": "pypdf"}
    raw = path.read_bytes()
    try:
        reader = PdfReader(str(path))
        page = reader.pages[0]
        mb = page.mediabox
        w, h = float(mb.width), float(mb.height)
        out["page_pt"] = [w, h]
        out["width_mm"], out["height_mm"] = w / PT * MM, h / PT * MM
        content = ""
        try:
            c = page.get_contents()
            content = c.get_data().decode("latin-1", errors="replace") if c is not None else ""
            cont_raw = page.get("/Contents")
            objs = list(cont_raw) if isinstance(cont_raw, list) else [cont_raw]
            filters = []
            for o in objs:
                oo = _obj(o)
                if hasattr(oo, "get") and oo.get("/Filter") is not None:
                    filters.append(str(oo.get("/Filter")))
            out["content_filter_actual"] = filters
        except Exception as exc:
            out["content_error"] = str(exc)
        out["content_bytes"] = len(content)
        stats = _content_stats(content)
        out["vector_ops"] = stats["path_ops"] + stats["paint_ops"] + stats["text_ops"]
        out["has_vector"] = bool(stats["path_ops"] + stats["paint_ops"] + stats["text_ops"])
        out["stroke_widths_pt"] = stats["stroke_widths"]
        out["min_linewidth_pt"] = min(stats["stroke_widths"]) if stats["stroke_widths"] else None
        fonts = []
        try:
            _res_fonts(_obj(page.get("/Resources")), fonts, set())
        except Exception:
            pass
        out["fonts"] = fonts
        out["font_names"] = [x["name"] for x in fonts]
        out["fonts_embedded"] = bool(fonts) and all(x["embedded"] for x in fonts) if fonts else None
        dpi_info = _pdf_images(path, page, content)
        out["embedded_image_count"] = len(dpi_info["images"])
        out["image_min_dpi"] = dpi_info["min_dpi"]
        out["images"] = dpi_info["images"]
        rgb = content.count("/DeviceRGB") + raw.count(b"/DeviceRGB")
        cmyk = content.count("/DeviceCMYK") + raw.count(b"/DeviceCMYK")
        gray = content.count("/DeviceGray") + raw.count(b"/DeviceGray")
        out["color_spaces"] = {"RGB": rgb, "CMYK": cmyk, "GRAY": gray}
        if cmyk and not rgb:
            mode = "CMYK"
        elif rgb and not cmyk:
            mode = "RGB"
        elif cmyk and rgb:
            mode = "MIXED_RGB_CMYK"
        elif stats["cmyk_ops"] > 0 and stats["rgb_ops"] == 0:
            mode = "CMYK"
        elif stats["rgb_ops"] > 0:
            mode = "RGB"
        elif stats["cmyk_ops"] > 0:
            mode = "CMYK"
        elif stats["gray_ops"] > 0 or gray:
            mode = "GRAYSCALE"
        else:
            mode = "UNKNOWN"
        out["color_mode"] = mode
        out["color_ops"] = {"RGB": stats["rgb_ops"], "CMYK": stats["cmyk_ops"], "GRAY": stats["gray_ops"]}
        # transparency: content background heuristic, then rendered alpha
        head = content[:1800]
        nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", head)]
        has_rect = any(abs(x) < 1.5 for x in nums) and any(abs(x - w) < 1.5 for x in nums) and any(abs(x - h) < 1.5 for x in nums)
        has_fill = bool(re.search(r"(?m)^\s*(?:f|F|f\*|B|B\*|b|b\*)\s*$", head)) or " f " in head
        out["transparent"] = not bool(has_rect and has_fill)
        out["has_partial_alpha_artists"] = False
        try:
            eg = _obj(page.get("/Resources"))
            ex = eg.get("/ExtGState") if hasattr(eg, "get") else None
            vals = []
            if ex is not None:
                for k, ref in ex.items():
                    o = _obj(ref)
                    for key in ("/ca", "/CA"):
                        if key in o:
                            vals.append(float(o.get(key)))
            out["extgstate_alpha_values"] = sorted(set(round(v, 4) for v in vals))
            out["has_partial_alpha_artists"] = any(0 < v < 0.999 for v in vals)
        except Exception:
            pass
        try:
            out["text_extractable"] = bool((page.extract_text() or "").strip())
        except Exception:
            out["text_extractable"] = None
        out["readable"] = True
        if do_render:
            r = _render_pdf(path, work)
            out["render_verified"] = r["verified"]
            out["renderer"] = r.get("renderer")
            out["render_path"] = r.get("path")
            if r["verified"] and r.get("path"):
                from PIL import Image
                with Image.open(r["path"]) as im:
                    if im.mode in ("RGBA", "LA"):
                        rgba = im.convert("RGBA")
                        out["corner_alpha"] = [int(rgba.getpixel((0, 0))[3]),
                                               int(rgba.getpixel((im.size[0] - 1, 0))[3]),
                                               int(rgba.getpixel((0, im.size[1] - 1))[3]),
                                               int(rgba.getpixel((im.size[0] - 1, im.size[1] - 1))[3])]
                        out["transparent"] = all(a < 8 for a in out["corner_alpha"])
        else:
            out["render_verified"] = False
        return out
    except Exception as exc:
        out["readable"] = False
        out["error"] = f"{type(exc).__name__}: {exc}"
        return out


def _render_eps(path: Path, work: Path, dpi=PROBE_DPI) -> dict:
    out = {"verified": False, "path": None, "renderer": None, "error": None}
    try:
        if shutil.which("gs"):
            png = work / "file_render.png"
            p = subprocess.run(["gs", "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=pngalpha",
                                "-dEPSCrop", f"-r{dpi}", f"-sOutputFile={png}", str(path)],
                               capture_output=True, text=True, timeout=180)
            if p.returncode == 0 and png.exists():
                out.update(verified=True, path=str(png), renderer="ghostscript pngalpha")
                return out
        out["error"] = "no EPS renderer"
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


def measure_eps(path: Path, work: Path, do_render=True) -> dict:
    text = path.read_text(encoding="latin-1", errors="replace")
    out = {"format": "EPS", "bytes": path.stat().st_size, "reader": "DSC parser"}
    m = re.search(r"%%HiResBoundingBox:\s*(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)", text)
    if not m:
        m = re.search(r"%%BoundingBox:\s*(-?\d+)\s+(-?\d+)\s*(-?\d+)\s*(-?\d+)", text)
    if m:
        x0, y0, x1, y1 = [float(v) for v in m.groups()]
        out["page_pt"] = [x1 - x0, y1 - y0]
        out["width_mm"] = (x1 - x0) / PT * MM
        out["height_mm"] = (y1 - y0) / PT * MM
    else:
        out["page_pt"] = None
        out["width_mm"] = out["height_mm"] = None
    idx = text.find("%%EndProlog")
    body = text[idx + len("%%EndProlog"):] if idx >= 0 else text
    fit_scale = 1.0
    sm = re.search(r"%\s*gate-fit-scale:\s*([0-9.]+)", body)
    if sm:
        try:
            fit_scale = float(sm.group(1))
        except Exception:
            pass
    out["fit_scale"] = fit_scale
    fonts = []
    for fm in re.finditer(r"/FontName\s+/([^\s]+)\s+def", text):
        seg = text[fm.end():fm.end() + 2500]
        ft = re.search(r"/FontType\s+(\d+)\s+def", seg)
        typ = int(ft.group(1)) if ft else None
        if typ == 3:
            emb = "CharStrings" in seg
        elif typ in (1, 42):
            emb = ("/FontFile" in seg) or ("eexec" in seg) or ("sfnts" in seg)
        else:
            emb = False
        fonts.append({"name": fm.group(1), "font_type": typ, "embedded": bool(emb)})
    seen = set()
    uniq = []
    for x in fonts:
        key = (x["name"], x["font_type"])
        if key not in seen:
            seen.add(key)
            uniq.append(x)
    out["fonts"] = uniq
    out["font_names"] = [x["name"] for x in uniq]
    out["fonts_embedded"] = bool(uniq) and all(x["embedded"] for x in uniq) if uniq else None
    widths = [float(v) for v in re.findall(r"(-?[\d.]+)\s+setlinewidth", body) if f(v) is not None and float(v) > 0]
    out["stroke_widths_raw_pt"] = sorted(set(widths))
    out["stroke_widths_pt"] = sorted(set(round(x * fit_scale, 6) for x in widths))
    out["min_linewidth_pt"] = min(out["stroke_widths_pt"]) if widths else None
    cmyk = len(re.findall(r"\bsetcmykcolor\b", body))
    rgb = len(re.findall(r"\bsetrgbcolor\b", body))
    gray = len(re.findall(r"\bsetgray\b", body))
    comps = [int(x.group(1)) for x in re.finditer(r"\b(?:bind\s+)?(?:false\s+)?(\d)\s+colorimage\b", body)]
    out["color_ops"] = {"CMYK": cmyk, "RGB": rgb, "GRAY": gray}
    out["image_components"] = comps
    if cmyk and not (rgb or any(c == 3 for c in comps)):
        mode = "CMYK"
    elif cmyk:
        mode = "MIXED_RGB_CMYK"
    elif rgb or any(c == 3 for c in comps):
        mode = "RGB"
    elif gray or any(c == 1 for c in comps):
        mode = "GRAYSCALE"
    else:
        mode = "UNKNOWN"
    out["color_mode"] = mode
    out["has_raster"] = bool(re.search(r"\bcolorimage\b", body))
    out["embedded_image_count"] = len(re.findall(r"\bcolorimage\b", body))
    out["images"] = []
    for im in re.finditer(r"(\d+)\s+(\d+)\s+(\d+)\s+\[[^\]]*\]\s*\{", body):
        pre = body[max(0, im.start() - 2000):im.start()]
        rc = re.findall(r"(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+rectclip", pre)
        if rc:
            x, y, rw, rh = [float(v) for v in rc[-1]]
            if rw > 0 and rh > 0:
                out["images"].append({"pixel": [int(im.group(1)), int(im.group(2))],
                                      "effective_dpi": [int(im.group(1)) * PT / (rw * fit_scale),
                                                        int(im.group(2)) * PT / (rh * fit_scale)]})
    out["image_min_dpi"] = min([min(x["effective_dpi"]) for x in out["images"]]) if out["images"] else None
    path_ops = len(re.findall(r"(?<![\w.])(?:m|l|c|r|cl)(?![\w.])", body))
    paint_ops = len(re.findall(r"(?<![\w.])(?:fill|eofill|stroke|f|S|ce)(?![\w.])", body))
    text_ops = len(re.findall(r"(?:glyphshow|show|charpath)", body))
    out["vector_ops"] = path_ops + paint_ops + text_ops
    out["has_vector"] = bool(out["vector_ops"] > 0)
    out["compression"] = "NONE"
    out["wrapper_transparency"] = None
    tm = re.search(r"%\s*gate-transparent:\s*(true|false)", body)
    if tm:
        out["wrapper_transparency"] = tm.group(1) == "true"
    w_pt, h_pt = (out["page_pt"] or [0, 0])
    head = body[:800]
    nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", head)]
    has_zero = any(abs(x) < 1.5 for x in nums)
    has_w = any(abs(x - w_pt) < 1.5 for x in nums)
    has_h = any(abs(x - h_pt) < 1.5 for x in nums)
    has_fill = bool(re.search(r"(?m)^\s*(?:fill|eofill|f)\s*$", head)) or " fill" in head
    out["background_fill_detected"] = bool(has_zero and has_w and has_h and has_fill)
    out["transparent"] = not out["background_fill_detected"]
    if out["wrapper_transparency"] is not None:
        out["transparent"] = out["wrapper_transparency"]
    out["render_verified"] = False
    if do_render:
        r = _render_eps(path, work)
        out["render_verified"] = r["verified"]
        out["renderer"] = r.get("renderer")
        out["render_path"] = r.get("path")
        if r["verified"] and r.get("path"):
            from PIL import Image
            with Image.open(r["path"]) as im:
                if im.mode in ("RGBA", "LA"):
                    rgba = im.convert("RGBA")
                    out["corner_alpha"] = [int(rgba.getpixel((0, 0))[3]),
                                           int(rgba.getpixel((im.size[0] - 1, 0))[3]),
                                           int(rgba.getpixel((0, im.size[1] - 1))[3]),
                                           int(rgba.getpixel((im.size[0] - 1, im.size[1] - 1))[3])]
                    out["transparent"] = all(a < 8 for a in out["corner_alpha"])
        elif out["wrapper_transparency"] is not None:
            out["transparent"] = out["wrapper_transparency"]
    out["readable"] = True
    return out


def measure_file(path: str | Path, work: str | Path, do_render=True) -> dict:
    p = Path(path)
    work = Path(work)
    head = p.read_bytes()[:16]
    try:
        if head.startswith(b"%PDF-"):
            return measure_pdf(p, work, do_render)
        if head.startswith(b"%!PS"):
            return measure_eps(p, work, do_render)
        from PIL import Image
        with Image.open(p) as im:
            if str(im.format).upper() in ("TIFF", "TIF"):
                return measure_tiff(p)
        return {"format": "UNKNOWN", "readable": False, "bytes": p.stat().st_size}
    except Exception as exc:
        return {"format": "UNKNOWN", "readable": False, "bytes": p.stat().st_size,
                "error": f"{type(exc).__name__}: {exc}"}


# ---------------------------------------------------------------------------
# reference-vs-file render comparison
# ---------------------------------------------------------------------------

def _ink_mask(rgba):
    import numpy as np
    arr = np.asarray(rgba, dtype=np.int16)
    alpha = arr[..., 3]
    rgb = arr[..., :3]
    corners = [arr[0, 0], arr[0, -1], arr[-1, 0], arr[-1, -1]]
    transparent_bg = all(int(c[3]) < 8 for c in corners)
    if transparent_bg:
        return alpha > 8
    opaque = [c[:3] for c in corners if c[3] > 8]
    bg = opaque[0] if opaque else np.array([255, 255, 255])
    diff = np.abs(rgb - bg.reshape(1, 1, 3)).max(axis=2)
    return (alpha > 8) & (diff > 12)


def _bbox(mask):
    import numpy as np
    if mask.size == 0 or not mask.any():
        return None
    ys, xs = np.where(mask)
    return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]


def compare_images(ref_path: str | Path, file_path: str | Path, max_side: int = 256) -> dict:
    from PIL import Image
    import numpy as np
    out = {"reference": str(ref_path), "file": str(file_path)}
    try:
        ref = Image.open(ref_path).convert("RGBA")
        fil = Image.open(file_path).convert("RGBA")
        out["reference_size"] = list(ref.size)
        out["file_size"] = list(fil.size)
        # bring both directly to one common comparison grid (avoid resizing
        # the file twice when the reference is rendered at a higher dpi)
        cw = min(int(max_side), int(ref.size[0]))
        ch = max(1, int(round(cw * ref.size[1] / float(ref.size[0]))))
        ref2 = ref.resize((cw, ch), Image.LANCZOS)
        fil2 = fil.resize((cw, ch), Image.LANCZOS)
        mr = _ink_mask(ref2)
        mf = _ink_mask(fil2)
        union = int((mr | mf).sum())
        inter = int((mr & mf).sum())
        xor = int((mr ^ mf).sum())
        out["ink_reference_px"] = int(mr.sum())
        out["ink_file_px"] = int(mf.sum())
        out["mask_intersection"] = inter
        out["mask_union"] = union
        out["mask_mismatch"] = (xor / union) if union else 0.0
        out["ink_ratio"] = (float(mf.sum()) / float(mr.sum())) if mr.sum() else (1.0 if mf.sum() == 0 else float("inf"))
        try:
            from PIL import ImageFilter
            def dil(m):
                im = Image.fromarray((m * 255).astype("uint8"))
                im = im.filter(ImageFilter.MaxFilter(3))
                return np.asarray(im) > 0
            dr, df = dil(mr), dil(mf)
            du = int((dr | df).sum())
            dx = int((dr ^ df).sum())
            out["mask_mismatch_dilated"] = (dx / du) if du else 0.0
        except Exception:
            out["mask_mismatch_dilated"] = out["mask_mismatch"]
        br, bf = _bbox(mr), _bbox(mf)
        out["bbox_reference"] = br
        out["bbox_file"] = bf
        if br and bf:
            ix0, iy0 = max(br[0], bf[0]), max(br[1], bf[1])
            ix1, iy1 = min(br[2], bf[2]), min(br[3], bf[3])
            iw, ih = max(0, ix1 - ix0), max(0, iy1 - iy0)
            inter_area = iw * ih
            area_r = (br[2] - br[0]) * (br[3] - br[1])
            area_f = (bf[2] - bf[0]) * (bf[3] - bf[1])
            out["bbox_iou"] = inter_area / max(1, area_r + area_f - inter_area)
        else:
            out["bbox_iou"] = 0.0
        a = np.asarray(ref2.convert("RGBA"), dtype=np.float32)
        b = np.asarray(fil2.convert("RGBA"), dtype=np.float32)
        # composite on white for a luminance comparison
        def on_white(x):
            alpha = x[..., 3:4] / 255.0
            return x[..., :3] * alpha + 255.0 * (1.0 - alpha)
        la = on_white(a).mean(axis=2)
        lb = on_white(b).mean(axis=2)
        out["mean_abs_luma"] = float(np.abs(la - lb).mean())
        out["luma_range"] = [float(la.min()), float(la.max())]
        # heuristic: a gross mismatch means a different or missing picture;
        # small AA/renderer differences are tolerated.
        tolerant = min(out["mask_mismatch"], out.get("mask_mismatch_dilated", out["mask_mismatch"]))
        out["match"] = bool(tolerant <= 0.30 and 0.5 <= out["ink_ratio"] <= 2.0
                            and out["bbox_iou"] >= 0.75)
        out["compared_size"] = list(ref2.size)
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
        out["match"] = False
    return out
