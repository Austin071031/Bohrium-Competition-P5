"""Read the *finished* artifact and report what is actually in it.

Every number used by preflight.json comes from here (or, for properties that a
raster file cannot carry, from the measured export context and is labelled as
such).  PDF/EPS parsing is done with pypdf when available and with a small
stdlib parser otherwise.  Rendering checks use ghostscript / poppler when
present and are explicitly marked as unavailable when they are not.
"""
from __future__ import annotations

import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

MM_PER_IN = 25.4
PT_PER_IN = 72.0

TIFF_COMPRESSION = {
    1: "NONE", 2: "CCITT", 3: "GROUP3", 4: "GROUP4", 5: "LZW", 6: "JPEG",
    7: "JPEG", 8: "DEFLATE", 32773: "PACKBITS", 32946: "DEFLATE",
    34712: "JPEG2000", 34892: "JPEG",
}


def _f(x) -> float | None:
    try:
        return float(x)
    except Exception:
        return None


# --------------------------------------------------------------------------
# TIFF
# --------------------------------------------------------------------------

def measure_tiff(path: str | Path) -> dict:
    from PIL import Image

    out: dict = {"format": "TIFF", "reader": "Pillow"}
    p = Path(path)
    out["bytes"] = p.stat().st_size
    with Image.open(p) as im:
        out["magic"] = "II*\x00" if p.read_bytes()[:4] in (b"II*\x00", b"II+\x00") else "MM\x00*"
        out["width_px"], out["height_px"] = [int(x) for x in im.size]
        out["mode"] = im.mode
        out["frames"] = int(getattr(im, "n_frames", 1) or 1)
        tags = im.tag_v2
        out["compression_tag"] = int(tags.get(259, -1)) if tags.get(259) is not None else None
        out["compression"] = TIFF_COMPRESSION.get(out["compression_tag"], f"TAG_{out['compression_tag']}")
        out["photometric"] = int(tags.get(262)) if tags.get(262) is not None else None
        out["bits_per_sample"] = tags.get(258)
        out["samples_per_pixel"] = tags.get(277)
        out["extra_samples"] = tags.get(338)
        # dpi from tags 282/283 (ResolutionUnit 296: 2=inch, 3=cm)
        unit = int(tags.get(296, 2)) if tags.get(296) is not None else 2
        xr = _f(tags.get(282)) if tags.get(282) is not None else None
        yr = _f(tags.get(283)) if tags.get(283) is not None else None
        dpi_src = None
        dpi = None
        if xr and yr and xr > 0 and yr > 0:
            if unit == 3:
                xr, yr = xr * 2.54, yr * 2.54
            dpi = [xr, yr]
            dpi_src = "TIFF tags 282/283 (ResolutionUnit 296)"
        elif im.info.get("dpi"):
            try:
                dpi = [float(im.info["dpi"][0]), float(im.info["dpi"][1])]
                dpi_src = "Pillow info['dpi']"
            except Exception:
                dpi = None
        out["dpi"] = dpi
        out["dpi_source"] = dpi_src
        out["resolution_unit"] = unit
        if dpi and dpi[0] and dpi[1]:
            out["width_mm"] = out["width_px"] / dpi[0] * MM_PER_IN
            out["height_mm"] = out["height_px"] / dpi[1] * MM_PER_IN
        else:
            out["width_mm"] = out["height_mm"] = None
        out["info_dpi"] = im.info.get("dpi")
        out["info_compression"] = im.info.get("compression")
        # validation: actually decode the pixels
        try:
            im.load()
            out["readable"] = True
        except Exception as exc:
            out["readable"] = False
            out["read_error"] = f"{type(exc).__name__}: {exc}"
        # blank-page check on a thumbnail
        try:
            th = im.convert("L")
            th.thumbnail((256, 256))
            ex = th.getextrema()
            out["luma_extrema"] = [int(ex[0]), int(ex[1])]
            out["blank"] = bool(ex[0] == ex[1])
        except Exception as exc:
            out["blank"] = None
            out["blank_error"] = str(exc)
        # transparency / alpha
        try:
            if "A" in im.getbands() or im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
                rgba = im.convert("RGBA")
                alpha = rgba.getchannel("A")
                ax = alpha.getextrema()
                out["has_alpha"] = True
                out["alpha_min"], out["alpha_max"] = [int(ax[0]), int(ax[1])]
                w, h = rgba.size
                out["corner_alpha"] = [int(rgba.getpixel((0, 0))[3]), int(rgba.getpixel((w - 1, 0))[3]),
                                       int(rgba.getpixel((0, h - 1))[3]), int(rgba.getpixel((w - 1, h - 1))[3])]
                out["transparent"] = bool(ax[0] < 255)
            else:
                out["has_alpha"] = False
                out["alpha_min"] = out["alpha_max"] = 255
                out["corner_alpha"] = None
                out["transparent"] = False
        except Exception as exc:
            out["has_alpha"] = None
            out["transparent"] = None
            out["alpha_error"] = str(exc)
    out["color_mode"] = out.get("mode")
    out["fonts_embedded"] = None
    out["font_family"] = None
    out["has_vector"] = False
    out["embedded_images"] = []
    out["render"] = {"verified": True, "method": "Pillow decode", "blank": out.get("blank")}
    return out


# --------------------------------------------------------------------------
# PDF
# --------------------------------------------------------------------------

def _get_obj(x):
    try:
        return x.get_object()
    except Exception:
        return x


def _pdf_fonts_from_resources(res, found: list, seen: set):
    if res is None:
        return
    try:
        res = _get_obj(res)
    except Exception:
        return
    if not hasattr(res, "get"):
        return
    fonts = res.get("/Font")
    if fonts is not None:
        try:
            items = fonts.items()
        except Exception:
            items = []
        for key, ref in items:
            f = _get_obj(ref)
            if not hasattr(f, "get"):
                continue
            base = str(f.get("/BaseFont") or "")
            subtype = str(f.get("/Subtype") or "")
            embedded = False
            desc_types = []
            if subtype == "/Type0":
                try:
                    desc = f.get("/DescendantFonts") or []
                    for df in desc:
                        d = _get_obj(df)
                        st = str(d.get("/Subtype") or "")
                        desc_types.append(st)
                        fd = d.get("/FontDescriptor")
                        if fd is not None:
                            fd = _get_obj(fd)
                            if any(k in fd for k in ("/FontFile", "/FontFile2", "/FontFile3")):
                                embedded = True
                except Exception:
                    pass
            else:
                fd = f.get("/FontDescriptor")
                if fd is not None:
                    fd = _get_obj(fd)
                    if any(k in fd for k in ("/FontFile", "/FontFile2", "/FontFile3")):
                        embedded = True
                if subtype == "/Type3":
                    cp = f.get("/CharProcs")
                    try:
                        embedded = bool(cp is not None and len(cp) > 0)
                    except Exception:
                        embedded = cp is not None
            found.append({
                "name": base or f"(unnamed {key})",
                "subtype": subtype,
                "descendant_types": desc_types,
                "embedded": bool(embedded),
            })
    # recurse into Form XObjects that carry their own resources
    xo = res.get("/XObject")
    if xo is not None:
        try:
            for key, ref in xo.items():
                o = _get_obj(ref)
                if str(o.get("/Subtype") or "") == "/Form":
                    rid = id(o)
                    if rid not in seen:
                        seen.add(rid)
                        _pdf_fonts_from_resources(o.get("/Resources"), found, seen)
        except Exception:
            pass


def _pdf_has_partial_alpha(reader, page) -> tuple[bool, list]:
    vals = []
    try:
        res = _get_obj(page.get("/Resources"))
        eg = res.get("/ExtGState") if hasattr(res, "get") else None
        if eg is not None:
            for key, ref in eg.items():
                o = _get_obj(ref)
                if not hasattr(o, "get"):
                    continue
                for k in ("/ca", "/CA"):
                    if k in o:
                        try:
                            v = float(o.get(k))
                        except Exception:
                            continue
                        vals.append(v)
    except Exception:
        pass
    partial = any(0.0 < v < 0.999 for v in vals)
    return partial, sorted(set(round(v, 4) for v in vals))


def _pdf_content_has_background(content: str, w_pt: float, h_pt: float) -> bool:
    """Heuristic for an opaque page: a full-page rectangle is filled early."""
    head = content[:1600]
    # normalise numbers to one decimal for comparison
    nums = re.findall(r"-?\d+(?:\.\d+)?", head)
    has_full_rect = False
    # look for a rectangle path whose corners include 0,0 and w,h
    try:
        coords = [float(x) for x in nums]
    except Exception:
        coords = []
    if coords:
        tol = 1.5
        has_zero = any(abs(x) < tol for x in coords)
        has_w = any(abs(x - w_pt) < tol for x in coords)
        has_h = any(abs(x - h_pt) < tol for x in coords)
        has_full_rect = has_zero and has_w and has_h
    has_fill = bool(re.search(r"(?m)^\s*(f|F|f\*|B|B\*|b|b\*)\s*$", head)) or " f " in head
    return bool(has_full_rect and has_fill)


def _pdf_content_stats(content: str) -> dict:
    path_ops = len(re.findall(r"(?<![\w.])(?:m|l|c|v|y|re|h)(?![\w.])", content))
    paint_ops = len(re.findall(r"(?<![\w.])(?:S|s|f|F|f\*|B|B\*|b|b\*|n)(?![\w.])", content))
    text_show = len(re.findall(r"(?<![\w.])(?:Tj|TJ|'|\")(?![\w.])", content))
    stroke_widths = []
    tokens = re.findall(r"(?<![A-Za-z0-9.])(-?\d*\.?\d+)|([A-Za-z*'\"]+)", content)
    # Effective stroke width = local `w` value * CTM scale at the painting
    # operator.  Ghostscript's page fitting wraps content in a uniform scale
    # (e.g. q 0.1 0 0 0.1 0 0 cm ... 7.98 w ... stroke); ignoring it would
    # report 7.98 pt where the real width is 0.798 pt.
    stack = []
    scale = 1.0
    cur_w = 1.0
    nums = []
    for num, op in tokens:
        if num:
            nums.append(num)
            continue
        if op == "q":
            stack.append((scale, cur_w))
        elif op == "Q":
            if stack:
                scale, cur_w = stack.pop()
        elif op == "cm":
            if len(nums) >= 6:
                try:
                    a, b, c, d = [float(x) for x in nums[-6:-2]]
                    det = abs(a * d - b * c)
                    if det > 0:
                        scale *= det ** 0.5
                except Exception:
                    pass
        elif op == "w":
            if nums:
                try:
                    cur_w = float(nums[-1])
                except Exception:
                    pass
        elif op in ("S", "s", "B", "b", "B*", "b*"):
            if cur_w is not None:
                stroke_widths.append(cur_w * scale)
        nums = [] if not num else nums
    # operators for colour
    rgb = len(re.findall(r"(?<![\w.])(?:rg|RG)(?![\w.])", content))
    cmyk = len(re.findall(r"(?<![\w.])(?:k|K)(?![\w.])", content))
    gray = len(re.findall(r"(?<![\w.])(?:g|G)(?![\w.])", content))
    return {
        "path_ops": path_ops, "paint_ops": paint_ops, "text_show_ops": text_show,
        "stroke_widths": sorted(set(round(x, 6) for x in stroke_widths if x is not None and x > 0)),
        "rgb_ops": rgb, "cmyk_ops": cmyk, "gray_ops": gray,
        "has_vector": bool(path_ops + paint_ops + text_show > 0),
    }


def _pdf_image_dpi(path: Path, page, content: str) -> dict:
    out = {"images": [], "min_dpi": None, "methods": []}
    # pdfimages gives the effective placement ppi directly
    if shutil.which("pdfimages"):
        try:
            p = subprocess.run(["pdfimages", "-list", str(path)], capture_output=True, text=True, timeout=60)
            ppis = []
            for line in p.stdout.splitlines():
                parts = line.split()
                if len(parts) >= 14 and parts[0].isdigit():
                    try:
                        xppi, yppi = float(parts[12]), float(parts[13])
                    except Exception:
                        continue
                    if xppi > 0 and yppi > 0:
                        ppis.append(min(xppi, yppi))
                        out["images"].append({
                            "page": int(parts[0]), "type": parts[2],
                            "width_px": int(parts[3]), "height_px": int(parts[4]),
                            "x_ppi": xppi, "y_ppi": yppi,
                        })
            if ppis:
                out["min_dpi"] = min(ppis)
                out["methods"].append("pdfimages -list")
        except Exception:
            pass
    if out["images"]:
        return out
    # own parser: XObject image width/height + cm ... /Name Do placement
    try:
        res = _get_obj(page.get("/Resources"))
        xobjs = res.get("/XObject") if hasattr(res, "get") else None
        imgs = {}
        if xobjs is not None:
            for key, ref in xobjs.items():
                o = _get_obj(ref)
                if str(o.get("/Subtype") or "") == "/Image":
                    imgs[str(key)] = {"width_px": int(o.get("/Width") or 0),
                                      "height_px": int(o.get("/Height") or 0),
                                      "colorspace": str(o.get("/ColorSpace") or "")}
        pat = re.compile(
            r"(-?\d*\.?\d+)\s+(-?\d*\.?\d+)\s+(-?\d*\.?\d+)\s+(-?\d*\.?\d+)\s+"
            r"(-?\d*\.?\d+)\s+(-?\d*\.?\d+)\s+cm\s*/([A-Za-z0-9]+)\s+Do")
        ppis = []
        for m in pat.finditer(content):
            a, b, c, d = [float(m.group(i)) for i in (1, 2, 3, 4)]
            name = "/" + m.group(7)
            im = imgs.get(name)
            if not im or not im["width_px"] or not im["height_px"]:
                continue
            dw = math.hypot(a, b)
            dh = math.hypot(c, d)
            if dw <= 0 or dh <= 0:
                continue
            xppi = im["width_px"] * PT_PER_IN / dw
            yppi = im["height_px"] * PT_PER_IN / dh
            ppis.append(min(xppi, yppi))
            out["images"].append({
                "name": name, "width_px": im["width_px"], "height_px": im["height_px"],
                "display_pt": [round(dw, 3), round(dh, 3)],
                "x_ppi": round(xppi, 3), "y_ppi": round(yppi, 3),
            })
        if ppis:
            out["min_dpi"] = min(ppis)
            out["methods"].append("content-stream cm/Do placement")
    except Exception as exc:
        out["error"] = str(exc)
    return out


def _analyze_render_png(png: Path, renderer: str, dpi: float) -> dict:
    from PIL import Image
    info: dict = {"renderer": renderer, "dpi": dpi}
    with Image.open(png) as im:
        info["size_px"] = [int(im.size[0]), int(im.size[1])]
        info["mode"] = im.mode
        if im.mode in ("RGBA", "LA"):
            rgba = im.convert("RGBA")
            info["corner_alpha"] = [int(rgba.getpixel((0, 0))[3]), int(rgba.getpixel((im.size[0] - 1, 0))[3]),
                                    int(rgba.getpixel((0, im.size[1] - 1))[3]),
                                    int(rgba.getpixel((im.size[0] - 1, im.size[1] - 1))[3])]
        else:
            info["corner_alpha"] = None
        try:
            import numpy as np
            arr = np.asarray(im.convert("RGBA"), dtype=np.int16)
            alpha = arr[:, :, 3]
            rgb = arr[:, :, :3]
            corners = [arr[0, 0], arr[0, -1], arr[-1, 0], arr[-1, -1]]
            transparent_bg = all(int(c[3]) < 8 for c in corners)
            if transparent_bg:
                ink = alpha > 8
            else:
                opaque_corners = [c[:3] for c in corners if c[3] > 8]
                bg = opaque_corners[0] if opaque_corners else np.array([255, 255, 255])
                diff = np.abs(rgb - bg.reshape(1, 1, 3)).max(axis=2)
                ink = (alpha > 8) & (diff > 12)
            count = int(ink.sum())
            info["ink_pixels"] = count
            info["ink_coverage"] = count / max(1, ink.size)
            info["blank"] = count == 0
            if count:
                ys, xs = np.where(ink)
                info["ink_bbox_px"] = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
                h, w = ink.shape
                info["touches_edges"] = bool(xs.min() <= 1 or ys.min() <= 1 or xs.max() >= w - 2 or ys.max() >= h - 2)
            else:
                info["ink_bbox_px"] = None
                info["touches_edges"] = False
        except Exception as exc:
            info["ink_error"] = f"{type(exc).__name__}: {exc}"
    return info


def _render_file(path: Path, fmt: str, work_dir: Path, dpi: float = 100.0) -> dict:
    """Render the actual file to a PNG with alpha if possible and analyse it."""
    out: dict = {"verified": False, "renderer": None, "error": None}
    tmp = Path(tempfile.mkdtemp(prefix="preview_", dir=str(work_dir)))
    png = tmp / "preview.png"
    try:
        if fmt == "PDF":
            if shutil.which("gs"):
                cmd = ["gs", "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=pngalpha",
                       f"-r{dpi}", f"-sOutputFile={png}", str(path)]
                p = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
                if p.returncode == 0 and png.exists():
                    out.update(_analyze_render_png(png, "ghostscript pngalpha", dpi))
                    out["verified"] = True
                    out["method"] = "ghostscript pngalpha"
                    return out
            if shutil.which("pdftoppm"):
                prefix = tmp / "preview"
                cmd = ["pdftoppm", "-png", "-r", str(int(dpi)), "-singlefile", str(path), str(prefix)]
                p = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
                produced = tmp / "preview.png"
                if p.returncode == 0 and produced.exists():
                    out.update(_analyze_render_png(produced, "pdftoppm", dpi))
                    out["verified"] = True
                    out["method"] = "pdftoppm"
                    out["note"] = "pdftoppm output is opaque; alpha cannot be measured with this renderer"
                    return out
            out["error"] = "no PDF renderer available (ghostscript/pdftoppm not found or failed)"
        elif fmt == "EPS":
            if shutil.which("gs"):
                cmd = ["gs", "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=pngalpha",
                       "-dEPSCrop", f"-r{dpi}", f"-sOutputFile={png}", str(path)]
                p = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
                if p.returncode == 0 and png.exists():
                    out.update(_analyze_render_png(png, "ghostscript pngalpha", dpi))
                    out["verified"] = True
                    out["method"] = "ghostscript pngalpha"
                    return out
            out["error"] = "no EPS renderer available (ghostscript not found or failed)"
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out


def measure_pdf(path: str | Path, work_dir: str | Path, render: bool = True) -> dict:
    p = Path(path)
    out: dict = {"format": "PDF", "bytes": p.stat().st_size, "reader": "pypdf"}
    raw = p.read_bytes()
    out["magic"] = raw[:8].decode("latin-1", errors="replace")
    out["pdf_header"] = raw[:5].decode("latin-1", errors="replace")
    out["pdf_version"] = raw[:8].decode("latin-1", errors="replace").strip()
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(p))
        out["pages"] = len(reader.pages)
        page = reader.pages[0]
        mb = page.mediabox
        w_pt = float(mb.width)
        h_pt = float(mb.height)
        out["page_pt"] = [w_pt, h_pt]
        out["width_mm"] = w_pt / PT_PER_IN * MM_PER_IN
        out["height_mm"] = h_pt / PT_PER_IN * MM_PER_IN
        try:
            content_obj = page.get_contents()
            content = content_obj.get_data().decode("latin-1", errors="replace") if content_obj is not None else ""
            out["content_bytes"] = len(content)
            try:
                filt = content_obj.get("/Filter")
                out["content_filter"] = str(filt)
            except Exception:
                out["content_filter"] = None
            # the decoded ContentStream has no /Filter; inspect the raw objects
            actual = []
            try:
                cont = page.get("/Contents")
                objs = []
                if isinstance(cont, list) or (hasattr(cont, "__iter__") and not hasattr(cont, "get")):
                    objs = list(cont)
                else:
                    objs = [cont]
                for o in objs:
                    oo = _get_obj(o)
                    if hasattr(oo, "get") and oo.get("/Filter") is not None:
                        actual.append(str(oo.get("/Filter")))
                out["content_filter_actual"] = actual
            except Exception as exc:
                out["content_filter_actual"] = []
                out["content_filter_error"] = str(exc)
        except Exception as exc:
            content = ""
            out["content_error"] = f"{type(exc).__name__}: {exc}"
        # fonts
        fonts: list = []
        try:
            res = _get_obj(page.get("/Resources"))
            _pdf_fonts_from_resources(res, fonts, set())
        except Exception as exc:
            out["font_error"] = f"{type(exc).__name__}: {exc}"
        out["fonts"] = fonts
        out["font_names"] = [f["name"] for f in fonts]
        out["fonts_embedded"] = bool(fonts) and all(f["embedded"] for f in fonts) if fonts else None
        # images and effective dpi
        out["images"] = []
        dpi_info = _pdf_image_dpi(p, page, content)
        out["images"] = dpi_info.get("images", [])
        out["image_min_dpi"] = dpi_info.get("min_dpi")
        out["dpi_method"] = dpi_info.get("methods", [])
        out["embedded_image_count"] = len(out["images"])
        # content stats
        stats = _pdf_content_stats(content)
        out["content_stats"] = stats
        out["vector_ops"] = stats["path_ops"] + stats["paint_ops"] + stats["text_show_ops"]
        out["has_vector"] = stats["has_vector"]
        out["stroke_widths_pt"] = stats["stroke_widths"]
        out["min_linewidth_pt"] = min(stats["stroke_widths"]) if stats["stroke_widths"] else None
        # colour spaces
        declared_rgb = content.count("/DeviceRGB") + raw.count(b"/DeviceRGB")
        declared_cmyk = content.count("/DeviceCMYK") + raw.count(b"/DeviceCMYK")
        declared_gray = content.count("/DeviceGray") + raw.count(b"/DeviceGray")
        out["color_spaces_declared"] = {"RGB": declared_rgb, "CMYK": declared_cmyk, "GRAY": declared_gray}
        if declared_cmyk and not declared_rgb:
            mode = "CMYK"
        elif declared_rgb and not declared_cmyk:
            mode = "RGB"
        elif declared_cmyk and declared_rgb:
            mode = "MIXED_RGB_CMYK"
        elif stats["cmyk_ops"] > 0 and stats["rgb_ops"] == 0:
            mode = "CMYK"
        elif stats["rgb_ops"] > 0:
            mode = "RGB"
        elif stats["cmyk_ops"] > 0:
            mode = "CMYK"
        elif stats["gray_ops"] > 0 or declared_gray:
            mode = "GRAYSCALE"
        else:
            mode = "UNKNOWN"
        out["color_mode"] = mode
        out["color_ops"] = {"RGB": stats["rgb_ops"], "CMYK": stats["cmyk_ops"],
                            "GRAY": stats["gray_ops"]}
        # transparency: alpha render preferred, content heuristic fallback
        partial, alpha_vals = _pdf_has_partial_alpha(reader, page)
        out["extgstate_alpha_values"] = alpha_vals
        out["has_partial_alpha_artists"] = partial
        out["background_fill_detected"] = _pdf_content_has_background(content, w_pt, h_pt)
        out["raw_filter_counts"] = {
            "FlateDecode": raw.count(b"/FlateDecode"),
            "DCTDecode": raw.count(b"/DCTDecode"),
            "LZWDecode": raw.count(b"/LZWDecode"),
            "ASCIIHexDecode": raw.count(b"/ASCIIHexDecode"),
        }
        out["transparent"] = not out["background_fill_detected"]
        # text extraction
        try:
            txt = page.extract_text() or ""
            out["text_extractable"] = bool(txt.strip())
            out["text_sample"] = txt[:400]
        except Exception as exc:
            out["text_extractable"] = None
            out["text_error"] = str(exc)
        # readable: parsing succeeded
        out["readable"] = True
        # optional pdffonts independent check
        if shutil.which("pdffonts"):
            try:
                pf = subprocess.run(["pdffonts", str(p)], capture_output=True, text=True, timeout=60)
                lines = [ln for ln in pf.stdout.splitlines() if ln.strip()]
                out["pdffonts"] = lines[:20]
            except Exception:
                pass
        if render:
            rinfo = _render_file(p, "PDF", Path(work_dir), dpi=100)
            out["render"] = rinfo
            if rinfo.get("verified"):
                if rinfo.get("corner_alpha") is not None:
                    out["transparent"] = all(a < 8 for a in rinfo["corner_alpha"])
                    out["transparency_method"] = "rendered alpha at page corners"
                out["render_verified"] = True
            else:
                out["render_verified"] = False
                out["transparency_method"] = "content-stream background-fill heuristic"
        else:
            out["render_verified"] = False
            out["render"] = {"verified": False, "error": "render disabled"}
        return out
    except Exception as exc:
        out["readable"] = False
        out["parse_error"] = f"{type(exc).__name__}: {exc}"
        return out


# --------------------------------------------------------------------------
# EPS
# --------------------------------------------------------------------------

def measure_eps(path: str | Path, work_dir: str | Path, render: bool = True) -> dict:
    p = Path(path)
    try:
        text = p.read_text(encoding="latin-1", errors="replace")
    except Exception:
        text = p.read_bytes().decode("latin-1", errors="replace")
    out: dict = {"format": "EPS", "bytes": p.stat().st_size, "reader": "stdlib DSC parser"}
    out["magic"] = text[:100].splitlines()[0] if text else ""
    out["header_ok"] = text.startswith("%!PS-Adobe") and "EPSF" in text[:80]
    m = re.search(r"%%HiResBoundingBox:\s*(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)", text)
    src = "HiResBoundingBox"
    if not m:
        m = re.search(r"%%BoundingBox:\s*(-?\d+)\s+(-?\d+)\s*(-?\d+)\s*(-?\d+)", text)
        src = "BoundingBox"
    if m:
        x0, y0, x1, y1 = [float(v) for v in m.groups()]
        out["bbox_pt"] = [x0, y0, x1, y1]
        out["bbox_source"] = src
        out["page_pt"] = [x1 - x0, y1 - y0]
        out["width_mm"] = (x1 - x0) / PT_PER_IN * MM_PER_IN
        out["height_mm"] = (y1 - y0) / PT_PER_IN * MM_PER_IN
    else:
        out["bbox_pt"] = None
        out["page_pt"] = None
        out["width_mm"] = out["height_mm"] = None
    out["language_level"] = (re.search(r"%%LanguageLevel:\s*(\d+)", text).group(1)
                             if re.search(r"%%LanguageLevel:\s*(\d+)", text) else None)
    # fonts
    fonts = []
    for fm in re.finditer(r"/FontName\s+/([^\s]+)\s+def", text):
        seg = text[fm.end():fm.end() + 2500]
        ft = re.search(r"/FontType\s+(\d+)\s+def", seg)
        ftype = int(ft.group(1)) if ft else None
        if ftype == 3:
            embedded = "CharStrings" in seg
        elif ftype in (1, 42):
            embedded = ("/FontFile" in seg) or ("/FontFile2" in seg) or ("eexec" in seg and "%%BeginResource: font" in seg)
        else:
            embedded = False
        fonts.append({"name": fm.group(1), "font_type": ftype, "embedded": bool(embedded)})
    # de-duplicate by name+type
    seen = set()
    uniq = []
    for f in fonts:
        key = (f["name"], f["font_type"])
        if key not in seen:
            seen.add(key)
            uniq.append(f)
    out["fonts"] = uniq
    out["font_names"] = [f["name"] for f in uniq]
    out["fonts_embedded"] = bool(uniq) and all(f["embedded"] for f in uniq) if uniq else None
    # drawing body: everything after the prolog/font resources
    idx = text.find("%%EndProlog")
    body = text[idx + len("%%EndProlog"):] if idx >= 0 else text
    out["body_bytes"] = len(body)
    fit_scale = 1.0
    sm = re.search(r"%\s*skill-fit-scale:\s*([0-9.]+)", body)
    if sm:
        try:
            fit_scale = float(sm.group(1))
        except Exception:
            fit_scale = 1.0
    out["fit_scale"] = fit_scale
    wrapper_tr = None
    trm = re.search(r"%\s*skill-transparent:\s*(true|false)", body)
    if trm:
        wrapper_tr = trm.group(1) == "true"
        out["wrapper_transparency_marker"] = wrapper_tr
    # transparency heuristic: full-page background fill before other drawing
    w_pt, h_pt = (out["page_pt"] or [0, 0])
    head = body[:800]
    nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", head)] if head else []
    has_zero = any(abs(x) < 1.5 for x in nums)
    has_w = any(abs(x - w_pt) < 1.5 for x in nums)
    has_h = any(abs(x - h_pt) < 1.5 for x in nums)
    has_fill = bool(re.search(r"(?m)^\s*(?:fill|eofill|f)\s*$", head)) or " fill" in head
    out["background_fill_detected"] = bool(has_zero and has_w and has_h and has_fill)
    out["transparent"] = not out["background_fill_detected"]
    # vector / raster
    out["has_raster"] = bool(re.search(r"\b(colorimage|image|imagemask)\b", body))
    image_hits = []
    for im in re.finditer(r"(\d+)\s+(\d+)\s+(\d+)\s+\[[^\]]*\]\s*\{", body):
        # nearest preceding rectclip gives the displayed box
        pre = body[max(0, im.start() - 2000):im.start()]
        rc = re.findall(r"(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+rectclip", pre)
        if rc:
            x, y, rw, rh = [float(v) for v in rc[-1]]
            if rw > 0 and rh > 0:
                image_hits.append({
                    "pixel": [int(im.group(1)), int(im.group(2))],
                    "bits": int(im.group(3)),
                    "display_pt": [rw, rh],
                    "effective_dpi": [int(im.group(1)) * PT_PER_IN / rw,
                                      int(im.group(2)) * PT_PER_IN / rh],
                })
    out["images"] = image_hits
    out["image_min_dpi"] = min([min(x["effective_dpi"]) for x in image_hits]) if image_hits else None
    path_ops = len(re.findall(r"(?<![\w.])(?:m|l|c|r|cl)(?![\w.])", body))
    paint_ops = len(re.findall(r"(?<![\w.])(?:fill|eofill|stroke|f|S|ce)(?![\w.])", body))
    text_ops = len(re.findall(r"(?:glyphshow|show|charpath)", body))
    out["vector_ops"] = path_ops + paint_ops + text_ops
    out["has_vector"] = bool(path_ops + paint_ops + text_ops > 0)
    # line widths in the drawing body
    widths = [float(v) for v in re.findall(r"(-?[\d.]+)\s+setlinewidth", body) if _f(v) is not None and float(v) > 0]
    out["stroke_widths_raw_pt"] = sorted(set(widths))
    widths = [w * fit_scale for w in widths]
    out["stroke_widths_pt"] = sorted(set(round(w, 6) for w in widths))
    out["min_linewidth_pt"] = min(widths) if widths else None
    # colours
    cmyk = len(re.findall(r"\bsetcmykcolor\b", body))
    rgb = len(re.findall(r"\bsetrgbcolor\b", body))
    gray = len(re.findall(r"\bsetgray\b", body))
    comps = [int(x.group(1)) for x in re.finditer(r"\b(?:bind\s+)?(?:false\s+)?(\d)\s+colorimage\b", body)]
    out["color_ops"] = {"CMYK": cmyk, "RGB": rgb, "GRAY": gray}
    out["image_components"] = comps
    if cmyk:
        mode = "CMYK" if not rgb else "MIXED_RGB_CMYK"
    elif rgb or any(c == 3 for c in comps):
        mode = "RGB"
    elif gray or any(c == 1 for c in comps):
        mode = "GRAYSCALE"
    else:
        mode = "UNKNOWN"
    out["color_mode"] = mode
    # compression: plain EPS is uncompressed unless a filter is present
    out["compression"] = "NONE" if text.startswith("%!PS") else "UNKNOWN"
    out["readable"] = True
    # render
    if render:
        rinfo = _render_file(p, "EPS", Path(work_dir), dpi=100)
        out["render"] = rinfo
        if rinfo.get("verified"):
            out["render_verified"] = True
            if rinfo.get("corner_alpha") is not None:
                out["transparent"] = all(a < 8 for a in rinfo["corner_alpha"])
                out["transparency_method"] = "rendered alpha at page corners"
        else:
            out["render_verified"] = False
            if wrapper_tr is not None:
                out["transparent"] = wrapper_tr
                out["transparency_method"] = "wrapper transparency marker in the EPS body (no renderer available)"
            else:
                out["transparency_method"] = "content-stream background-fill heuristic"
    else:
        out["render_verified"] = False
        out["render"] = {"verified": False, "error": "render disabled"}
    return out


def measure_artifact(path: str | Path, work_dir: str | Path, export_info: dict | None = None) -> dict:
    p = Path(path)
    head = p.read_bytes()[:16]
    try:
        if head.startswith(b"%PDF-"):
            return measure_pdf(p, work_dir)
        if head.startswith(b"%!PS-Adobe"):
            return measure_eps(p, work_dir)
        # TIFF / other raster via Pillow
        from PIL import Image
        with Image.open(p) as im:
            if str(im.format).upper() in ("TIFF", "TIF"):
                return measure_tiff(p)
            return {"format": str(im.format), "reader": "Pillow", "bytes": p.stat().st_size,
                    "readable": True, "note": "unexpected raster format for this task"}
    except Exception as exc:
        return {"format": "UNKNOWN", "bytes": p.stat().st_size, "readable": False,
                "parse_error": f"{type(exc).__name__}: {exc}"}
