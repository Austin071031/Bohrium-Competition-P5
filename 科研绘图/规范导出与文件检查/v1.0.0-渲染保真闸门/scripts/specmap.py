"""Requirement map for the render-fidelity gate.

The gate needs target values, not a prose interpretation.  This reader folds a
possibly nested JSON object into one namespace, tolerates the field aliases
seen in the task family, and keeps a small source map so the gate report can
say where each target came from.  It deliberately does not invent missing
requirements.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

MM = 25.4
PT = 72.0


def nk(key: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(key).lower())


def num(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        m = re.search(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", v.replace(",", ""))
        return float(m.group()) if m else None
    return None


def fnum(v: Any) -> float | None:
    if isinstance(v, (list, tuple)):
        for x in v:
            n = num(x)
            if n is not None:
                return n
        return None
    if isinstance(v, dict):
        for k in ("value", "val", "required", "target", "number", "resolution",
                  "dpi", "ppi", "width", "height"):
            if k in v:
                n = fnum(v[k])
                if n is not None:
                    return n
        return None
    return num(v)


def txt(v: Any) -> str | None:
    if isinstance(v, str):
        return v.strip()
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return str(v)
    if isinstance(v, dict):
        for k in ("value", "name", "family", "font", "mode", "type", "format",
                  "file_name", "filename", "path", "target"):
            if k in v:
                t = txt(v[k])
                if t is not None:
                    return t
        return None
    if isinstance(v, (list, tuple)):
        for x in v:
            t = txt(x)
            if t is not None:
                return t
    return None


def boolean(v: Any) -> bool | None:
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return bool(v) if v in (0, 1) else None
    if isinstance(v, str):
        s = v.strip().lower()
        if s in ("true", "yes", "y", "on", "1", "required", "embed", "embedded",
                 "subset", "type3", "type42", "是", "需要", "必须"):
            return True
        if s in ("false", "no", "n", "off", "0", "none", "not required",
                 "not_embedded", "disabled", "否", "不需要", "关闭", ""):
            return False
    if isinstance(v, dict):
        for k in ("value", "required", "enabled", "embed", "embedded",
                  "transparent", "flag", "on"):
            if k in v:
                b = boolean(v[k])
                if b is not None:
                    return b
    return None


def unit_of_text(v: Any) -> str | None:
    if not isinstance(v, str):
        return None
    s = v.strip().lower()
    if "millimeter" in s or "millimetre" in s or re.search(r"(?<![a-z])mm(?![a-z])", s):
        return "mm"
    if "centimeter" in s or "centimetre" in s or re.search(r"(?<![a-z])cm(?![a-z])", s):
        return "cm"
    if "inch" in s or re.search(r"(?<![a-z])in(?![a-z])", s):
        return "in"
    if "point" in s or re.search(r"(?<![a-z])pt(?![a-z])", s):
        return "pt"
    if "pixel" in s or re.search(r"(?<![a-z])px(?![a-z])", s):
        return "px"
    return None


def unit_of_key(key: str) -> str | None:
    k = nk(key)
    if k.endswith("inches") or k.endswith("inch") or (k.endswith("in") and not k.endswith("min")):
        return "in"
    if k.endswith("millimeters") or k.endswith("millimeter") or k.endswith("mm"):
        return "mm"
    if k.endswith("centimeters") or k.endswith("centimeter") or k.endswith("cm"):
        return "cm"
    if k.endswith("points") or k.endswith("point") or k.endswith("pt"):
        return "pt"
    if k.endswith("pixels") or k.endswith("pixel") or k.endswith("px"):
        return "px"
    return None


def to_mm(value: float, unit: str, dpi: float | None = None) -> float:
    if unit == "mm":
        return value
    if unit == "cm":
        return value * 10.0
    if unit == "in":
        return value * MM
    if unit == "pt":
        return value * MM / PT
    if unit == "px":
        if not dpi:
            raise ValueError("px units need dpi")
        return value / dpi * MM
    raise ValueError(f"unknown unit {unit}")


def to_pt(value: float, unit: str, dpi: float | None = None) -> float:
    if unit == "pt":
        return value
    if unit == "mm":
        return value * PT / MM
    if unit == "cm":
        return value * 10.0 * PT / MM
    if unit == "in":
        return value * PT
    if unit == "px":
        if not dpi:
            raise ValueError("px units need dpi")
        return value * PT / dpi
    raise ValueError(f"unknown unit {unit}")


def color_of(v: Any) -> str | None:
    s = (txt(v) or "").lower().replace(" ", "").replace("-", "").replace("_", "")
    if "cmyk" in s:
        return "CMYK"
    if "grayscale" in s or "greyscale" in s or s in ("gray", "grey", "l", "8bitgray"):
        return "GRAYSCALE"
    if "rgba" in s:
        return "RGBA"
    if "rgb" in s:
        return "RGB"
    if "bitmap" in s or s in ("1", "binary", "mono", "bw", "blackandwhite"):
        return "BITMAP"
    if "gray" in s or "grey" in s:
        return "GRAYSCALE"
    return None


def compression_of(v: Any) -> str | None:
    s = (txt(v) or "").lower().replace("-", "_").replace(" ", "_")
    if not s:
        return None
    if "lzw" in s:
        return "LZW"
    if "jpeg2000" in s or "jp2" in s:
        return "JPEG2000"
    if "packbits" in s or "rle" in s:
        return "PACKBITS"
    if "group4" in s or "g4" in s or "ccitt" in s:
        return "GROUP4"
    if "jpeg" in s or s == "jpg":
        return "JPEG"
    if "adobe" in s and "deflate" in s:
        return "DEFLATE"
    if "deflate" in s or "flate" in s or "zlib" in s or s == "zip":
        return "DEFLATE"
    if s in ("none", "raw", "uncompressed", "no", "false", "nocompression") or "none" in s:
        return "NONE"
    return s.upper()


def format_of(v: Any) -> str | None:
    s = (txt(v) or "").lower().lstrip(".")
    if not s:
        return None
    if s in ("tif", "tiff") or s.endswith((".tif", ".tiff")):
        return "TIFF"
    if s == "pdf" or s.endswith(".pdf"):
        return "PDF"
    if s in ("eps", "ps") or s.endswith((".eps", ".ps")):
        return "EPS"
    for fmt in ("TIFF", "PDF", "EPS"):
        if fmt.lower() in s:
            return fmt
    return None


@dataclass
class Entry:
    key: str
    value: Any
    parent: Any
    ptr: str
    depth: int
    loc: int


@dataclass
class Spec:
    source: str
    case_id: str
    case_id_source: str = ""
    file_name: str = ""
    file_name_source: str = ""
    fmt: str | None = None
    width_mm: float | None = None
    height_mm: float | None = None
    width_raw: float | None = None
    height_raw: float | None = None
    width_unit: str | None = None
    height_unit: str | None = None
    width_explicit: bool = False
    height_explicit: bool = False
    width_source: str = ""
    height_source: str = ""
    dpi: float | None = None
    dpi_source: str = ""
    color_mode: str | None = None
    color_source: str = ""
    compression: str | None = None
    compression_source: str = ""
    font_family: str | None = None
    font_embed: bool | None = None
    font_type: str | None = None
    font_source: str = ""
    embed_source: str = ""
    transparent: bool | None = None
    background: str | None = None
    transparency_source: str = ""
    min_linewidth_pt: float | None = None
    linewidth_source: str = ""
    max_file_size_bytes: int | None = None
    max_file_size_value: float | None = None
    max_file_size_unit: str | None = None
    max_file_size_source: str = ""
    require_vector: bool | None = None
    vector_source: str = ""
    output_contract: dict | None = None
    contract_source: str = ""
    assumptions: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    unknown_keys: list[str] = field(default_factory=list)
    sources: dict[str, str] = field(default_factory=dict)


WIDTH_UNIT_KEYS = (
    "widthmm", "figurewidthmm", "figwidthmm", "canvaswidthmm", "physicalwidthmm",
    "targetwidthmm", "widthinmm", "widthcm", "figurewidthcm", "widthin",
    "widthinch", "widthinches", "figurewidthin", "canvaswidthin", "widthpt",
    "widthpoint", "widthpoints", "widthpx", "widthpixel", "widthpixels",
)
HEIGHT_UNIT_KEYS = (
    "heightmm", "figureheightmm", "figheightmm", "canvasheightmm", "physicalheightmm",
    "targetheightmm", "heightinmm", "heightcm", "figureheightcm", "heightin",
    "heightinch", "heightinches", "figureheightin", "canvasheightin", "heightpt",
    "heightpoint", "heightpoints", "heightpx", "heightpixel", "heightpixels",
)
SIZE_KEYS = (
    "physicalsize", "physicalsizemm", "sizemm", "size", "figsize", "figuresize",
    "dimensions", "dimensionsmm", "canvas", "canvasmm", "targetsize",
    "targetsizemm", "physicaldimensions", "figdimensions", "imagesize",
    "canvassize", "artworksize", "printsize", "sizein", "sizeinch",
)
WIDTH_PLAIN = ("width", "figwidth", "figurewidth", "canvaswidth", "physicalwidth", "targetwidth")
HEIGHT_PLAIN = ("height", "figheight", "figureheight", "canvasheight", "physicalheight", "targetheight")
UNIT_KEYS = ("unit", "units", "sizeunit", "dimensionunit", "lengthunit", "physicalunit")
DPI_KEYS = ("dpi", "resolution", "resolutiondpi", "resdpi", "printdpi", "exportdpi",
            "targetdpi", "rasterdpi", "dpivalue", "ppi", "ppi_value", "mindpi",
            "minresolution", "minresolutiondpi", "minimumdpi")
COLOR_KEYS = ("colormode", "colorspace", "colourmode", "colourspace", "colormodel",
              "imagecolor", "color", "mode", "colorformat")
COMP_KEYS = ("compression", "compress", "compressiontype", "tiffcompression",
             "pdfcompression", "compressionmethod", "compressionalgorithm",
             "tiffcompressionmethod", "compressionlevel")
FONT_KEYS = ("font", "fontfamily", "fontname", "typeface", "fonts", "fontlist",
             "fontfamilies", "fontfamilyname")
EMBED_KEYS = ("fontembed", "fontsembedded", "embedfonts", "embedfont", "fontembedding",
              "fontembeddingrequired", "embedallfonts", "fontembedded", "embedfontfiles",
              "fontembedrequired", "embed")
FONTTYPE_KEYS = ("fonttype", "pdffonttype", "psfonttype", "fontembeddingtype",
                 "fontembeddingformat", "embeddingtype")
TRANSPARENT_KEYS = ("transparent", "transparency", "transparentbackground",
                    "backgroundtransparent", "transparentbg", "alpha", "opacity")
BG_KEYS = ("background", "backgroundcolor", "bgcolor", "pagecolor")
LW_KEYS = ("linewidth", "linewidthpt", "linewidthpoints", "linewidthmm", "linewidthcm",
           "linewidthin", "linewidthpx", "minlinewidth", "minlinewidthpt",
           "minimumlinewidth", "minimumlinewidthpt", "minlinewidthmm", "strokewidth",
           "minstrokewidth", "minimumstrokewidth", "linewidthminimum",
           "minlinewidthpoints", "linewidth_min", "linewidthminimumpt")
MAX_KEYS = ("maxfilesize", "maxfilesizekb", "maxfilesizemb", "maxfilesizebytes",
            "maxfilesizebyte", "maxsize", "maxsizekb", "maxsizemb", "filesizelimit",
            "filesizelimitkb", "filesizelimitmb", "filesizelimitbytes", "maxoutputsize",
            "maxoutputsizekb", "maxoutputsizemb", "sizelimit", "sizelimitkb",
            "maxfilesizekib", "maxsizekib", "filesizelimitkib", "upperfilesizelimit",
            "limitfilesize")
CONTRACT_KEYS = ("outputcontract", "outputscontract", "outputcontracts", "outputs",
                 "deliverables", "contract", "expectedoutputs", "deliverable",
                 "outputfiles")
CASE_KEYS = ("caseid", "taskid", "sampleid", "instanceid", "id", "case", "casecode")
VECTOR_KEYS = ("vector", "requirevector", "keepvector", "vectorrequired",
               "vectorpreserved", "preservevector", "vectorprimitives", "retainvector",
               "vectoroutput", "preservevectors", "isvector")
WRAPPER_KEYS = {"requirements", "requirement", "config", "configuration", "spec",
                "specification", "export", "exportconfig", "artwork", "figure",
                "output", "metadata", "task", "case", "payload", "data"}
FN_KEYS = ("filename", "outputfilename", "outputfile", "targetfilename",
           "exportfilename", "artfilename", "figurefile", "figurefilename",
           "imagefilename", "file", "path", "targetfile")
FORMAT_KEYS = ("format", "fileformat", "outputformat", "exportformat", "targetformat",
               "imageformat", "filetype", "type", "outputfiletype", "exporttype")

KNOWN_KEYS = set(sum((WIDTH_UNIT_KEYS, HEIGHT_UNIT_KEYS, SIZE_KEYS, WIDTH_PLAIN,
                      HEIGHT_PLAIN, UNIT_KEYS, DPI_KEYS, COLOR_KEYS, COMP_KEYS,
                      FONT_KEYS, EMBED_KEYS, FONTTYPE_KEYS, TRANSPARENT_KEYS,
                      BG_KEYS, LW_KEYS, MAX_KEYS, CONTRACT_KEYS, CASE_KEYS,
                      VECTOR_KEYS, FN_KEYS, FORMAT_KEYS, ("name",)), ()))


def _walk(obj: Any, ptr: str, depth: int, loc: int, out: list[Entry], skip: str | None):
    if depth > 6:
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            cp = f"{ptr}/{k}"
            if skip and (cp == skip or cp.startswith(skip + "/")):
                continue
            kn = nk(k)
            if kn in ("note", "notes", "synthetic", "description", "comment", "comments"):
                continue
            out.append(Entry(kn, v, obj, cp, depth, loc if depth else 0))
            if isinstance(v, dict):
                _walk(v, cp, depth + 1, 1, out, skip)
            elif isinstance(v, list) and v and all(isinstance(x, dict) for x in v[:3]):
                for i, x in enumerate(v[:4]):
                    _walk(x, f"{cp}/{i}", depth + 1, 1, out, skip)


def pick(entries: list[Entry], keys: tuple[str, ...]) -> Entry | None:
    for key in keys:
        hits = [e for e in entries if e.key == key]
        if hits:
            hits.sort(key=lambda e: (e.loc, len(e.ptr)))
            return hits[0]
    return None


def find_contract(raw: dict) -> Entry | None:
    entries: list[Entry] = []
    _walk(raw, "", 0, 0, entries, None)
    return pick(entries, CONTRACT_KEYS)


def _sibling_unit(e: Entry) -> str | None:
    if isinstance(e.parent, dict):
        for k in ("unit", "units", "uom", "size_unit", "dimension_unit"):
            if k in e.parent:
                u = unit_of_text(e.parent[k])
                if u:
                    return u
    return None


def _contract_value(v: Any) -> dict:
    if isinstance(v, dict):
        return dict(v)
    out: dict = {}
    if isinstance(v, (list, tuple)):
        for item in v:
            if isinstance(item, str):
                out[item] = None
            elif isinstance(item, dict):
                name = None
                for k in ("name", "field", "key", "id", "output", "artifact"):
                    if k in item:
                        name = str(item[k])
                        break
                if name is None:
                    continue
                val = None
                for k in ("file", "file_name", "filename", "path", "target", "value"):
                    if k in item:
                        val = item[k]
                        break
                out[name] = val
    elif isinstance(v, str):
        out[v] = None
    return out


def parse_requirements(path: str | Path) -> Spec:
    p = Path(path)
    raw = json.loads(p.read_text(encoding="utf-8-sig"))
    if isinstance(raw, list):
        raw = next((x for x in raw if isinstance(x, dict)), {})
    if not isinstance(raw, dict):
        raw = {}
    spec = Spec(source=str(p), case_id=p.stem or "unknown",
                case_id_source="requirements filename stem (fallback)")
    contract_src = find_contract(raw)
    skip = contract_src.ptr if contract_src else None
    entries: list[Entry] = []
    _walk(raw, "", 0, 0, entries, skip)

    # case id
    e = pick(entries, CASE_KEYS)
    if e and (t := txt(e.value)):
        spec.case_id, spec.case_id_source = t, e.ptr
        spec.sources["case_id"] = e.ptr
    else:
        spec.assumptions.append(f"case_id missing; used {spec.case_id!r}")

    # dpi first (needed for px units)
    e = pick(entries, DPI_KEYS)
    if e:
        v = e.value
        if isinstance(v, dict):
            d = fnum(v)
        elif isinstance(v, (list, tuple)):
            vals = [num(x) for x in v if num(x) is not None]
            d = min(vals) if vals else None
        else:
            d = fnum(v)
        if d is not None:
            spec.dpi = float(d)
            spec.dpi_source = e.ptr
            spec.sources["dpi"] = e.ptr

    # physical size
    wsrc, hsrc = pick(entries, WIDTH_UNIT_KEYS), pick(entries, HEIGHT_UNIT_KEYS)
    size_src = pick(entries, SIZE_KEYS) if not (wsrc and hsrc) else None
    global_unit = None
    gu = pick(entries, UNIT_KEYS)
    if gu:
        global_unit = unit_of_text(gu.value)
    if size_src:
        v = size_src.value
        wv = hv = None
        if isinstance(v, dict):
            wv, hv = v.get("width", v.get("w")), v.get("height", v.get("h"))
            if wv is None and isinstance(v.get("size"), (list, tuple)) and len(v["size"]) >= 2:
                wv, hv = v["size"][0], v["size"][1]
        elif isinstance(v, (list, tuple)) and len(v) >= 2:
            wv, hv = v[0], v[1]
        wn, hn = fnum(wv), fnum(hv)
        if wn is not None and hn is not None:
            unit = None
            if isinstance(v, dict):
                for k in ("unit", "units", "uom"):
                    if k in v:
                        unit = unit_of_text(v[k])
                        if unit:
                            break
            elif isinstance(v, (list, tuple)):
                for x in v:
                    if isinstance(x, str) and (u := unit_of_text(x)):
                        unit = u
                        break
            unit = unit or unit_of_key(size_src.key) or global_unit
            explicit = unit is not None
            if unit is None:
                unit = "in" if ("figsize" in size_src.key or size_src.key in ("sizein", "sizeinch")) else "mm"
                spec.assumptions.append(f"{size_src.ptr}: no unit; interpreted as {unit}")
            try:
                spec.width_mm, spec.height_mm = to_mm(wn, unit, spec.dpi), to_mm(hn, unit, spec.dpi)
            except Exception as exc:
                spec.warnings.append(f"cannot convert size at {size_src.ptr}: {exc}")
            spec.width_raw, spec.height_raw = wn, hn
            spec.width_unit = spec.height_unit = unit
            spec.width_explicit = spec.height_explicit = explicit
            spec.width_source = spec.height_source = size_src.ptr
            spec.sources["width_mm"] = spec.sources["height_mm"] = size_src.ptr
    if wsrc:
        wn = fnum(wsrc.value)
        if wn is not None:
            unit = unit_of_key(wsrc.key) or _sibling_unit(wsrc) or global_unit
            explicit = unit is not None
            if not unit:
                unit = "mm"
                spec.assumptions.append(f"{wsrc.ptr}: no unit; interpreted as mm")
            try:
                spec.width_mm = to_mm(wn, unit, spec.dpi)
                spec.width_raw, spec.width_unit = wn, unit
                spec.width_explicit, spec.width_source = explicit, wsrc.ptr
                spec.sources["width_mm"] = wsrc.ptr
            except Exception as exc:
                spec.warnings.append(f"cannot convert width at {wsrc.ptr}: {exc}")
    if not wsrc:
        wsrc = pick(entries, WIDTH_PLAIN)
        if wsrc:
            wn = fnum(wsrc.value)
            if wn is not None:
                unit = _sibling_unit(wsrc) or global_unit
                explicit = unit is not None
                if not unit:
                    unit = "mm"
                    spec.assumptions.append(f"{wsrc.ptr}: no unit; interpreted as mm")
                try:
                    spec.width_mm = to_mm(wn, unit, spec.dpi)
                    spec.width_raw, spec.width_unit = wn, unit
                    spec.width_explicit, spec.width_source = explicit, wsrc.ptr
                    spec.sources["width_mm"] = wsrc.ptr
                except Exception as exc:
                    spec.warnings.append(f"cannot convert width at {wsrc.ptr}: {exc}")
    if hsrc:
        hn = fnum(hsrc.value)
        if hn is not None:
            unit = unit_of_key(hsrc.key) or _sibling_unit(hsrc) or global_unit
            explicit = unit is not None
            if not unit:
                unit = "mm"
                spec.assumptions.append(f"{hsrc.ptr}: no unit; interpreted as mm")
            try:
                spec.height_mm = to_mm(hn, unit, spec.dpi)
                spec.height_raw, spec.height_unit = hn, unit
                spec.height_explicit, spec.height_source = explicit, hsrc.ptr
                spec.sources["height_mm"] = hsrc.ptr
            except Exception as exc:
                spec.warnings.append(f"cannot convert height at {hsrc.ptr}: {exc}")
    if not hsrc:
        hsrc = pick(entries, HEIGHT_PLAIN)
        if hsrc:
            hn = fnum(hsrc.value)
            if hn is not None:
                unit = _sibling_unit(hsrc) or global_unit
                explicit = unit is not None
                if not unit:
                    unit = "mm"
                    spec.assumptions.append(f"{hsrc.ptr}: no unit; interpreted as mm")
                try:
                    spec.height_mm = to_mm(hn, unit, spec.dpi)
                    spec.height_raw, spec.height_unit = hn, unit
                    spec.height_explicit, spec.height_source = explicit, hsrc.ptr
                    spec.sources["height_mm"] = hsrc.ptr
                except Exception as exc:
                    spec.warnings.append(f"cannot convert height at {hsrc.ptr}: {exc}")

    # format
    e = pick(entries, FORMAT_KEYS)
    if e and (f := format_of(e.value)):
        spec.fmt = f
        spec.sources["format"] = e.ptr
    elif e:
        spec.warnings.append(f"unrecognised format at {e.ptr}: {e.value!r}")

    # file name
    e = pick(entries, FN_KEYS)
    if e and (fn := txt(e.value)):
        spec.file_name, spec.file_name_source = fn, e.ptr
        spec.sources["file_name"] = e.ptr
    if not spec.file_name:
        e = pick(entries, ("name",))
        if e:
            t = txt(e.value) or ""
            if Path(t).suffix.lower().lstrip(".") in ("tif", "tiff", "pdf", "eps", "ps"):
                spec.file_name, spec.file_name_source = t, e.ptr
    if not spec.fmt and spec.file_name:
        ext = Path(spec.file_name).suffix.lower().lstrip(".")
        spec.fmt = {"tif": "TIFF", "tiff": "TIFF", "pdf": "PDF", "eps": "EPS", "ps": "EPS"}.get(ext)
        if spec.fmt:
            spec.assumptions.append("format inferred from file_name extension")
    if spec.fmt and not spec.file_name:
        spec.file_name = "figure." + {"TIFF": "tiff", "PDF": "pdf", "EPS": "eps"}[spec.fmt]
        spec.assumptions.append("file_name derived from format")
    if spec.file_name and not Path(spec.file_name).suffix and spec.fmt:
        spec.file_name += "." + {"TIFF": "tiff", "PDF": "pdf", "EPS": "eps"}[spec.fmt]

    # colour / compression
    e = pick(entries, COLOR_KEYS)
    if e:
        c = color_of(e.value)
        if c:
            spec.color_mode, spec.color_source = c, e.ptr
            spec.sources["color_mode"] = e.ptr
        else:
            spec.warnings.append(f"unrecognised colour mode at {e.ptr}: {e.value!r}")
    e = pick(entries, COMP_KEYS)
    if e:
        c = compression_of(e.value)
        if c:
            spec.compression, spec.compression_source = c, e.ptr
            spec.sources["compression"] = e.ptr
        else:
            spec.warnings.append(f"unrecognised compression at {e.ptr}: {e.value!r}")

    # fonts
    e = pick(entries, FONT_KEYS)
    fams: list[str] = []
    embed_local = None
    ftype_local = None
    if e:
        v = e.value
        if isinstance(v, str):
            fams = [v]
        elif isinstance(v, (list, tuple)):
            for x in v:
                if isinstance(x, str):
                    fams.append(x)
                elif isinstance(x, dict):
                    t = txt(x)
                    if t:
                        fams.append(t)
                    for k in ("embed", "embedded", "embedding", "required"):
                        if k in x and embed_local is None:
                            embed_local = boolean(x[k])
                    for k in ("type", "font_type"):
                        if k in x and ftype_local is None:
                            ftype_local = str(x[k])
        elif isinstance(v, dict):
            for k in ("family", "name", "font", "fontfamily", "family_name",
                      "regular", "primary", "value"):
                if k in v and (t := txt(v[k])):
                    fams.append(t)
                    break
            if not fams:
                for x in v.values():
                    t = txt(x)
                    if t:
                        fams.append(t)
                        break
            for k in ("embed", "embedded", "embedding", "embed_fonts", "required"):
                if k in v:
                    embed_local = boolean(v[k])
                    break
            for k in ("type", "font_type", "embedding_type"):
                if k in v and isinstance(v[k], (str, int)):
                    ftype_local = str(v[k])
        fams = [x.strip() for x in fams if isinstance(x, str) and x.strip()]
        if fams:
            spec.font_family, spec.font_source = fams[0], e.ptr
            spec.sources["font_family"] = e.ptr
    e2 = pick(entries, EMBED_KEYS)
    if e2:
        b = boolean(e2.value)
        if b is not None:
            spec.font_embed, spec.embed_source = b, e2.ptr
            spec.sources["font_embed"] = e2.ptr
    elif embed_local is not None:
        spec.font_embed, spec.embed_source = embed_local, e.ptr if e else ""
    e3 = pick(entries, FONTTYPE_KEYS)
    if e3 and (t := txt(e3.value)):
        spec.font_type = t
        spec.sources["font_type"] = e3.ptr
    elif ftype_local:
        spec.font_type = ftype_local

    # transparency / background
    e = pick(entries, TRANSPARENT_KEYS)
    if e:
        b = boolean(e.value)
        if b is None and e.key == "alpha":
            n = fnum(e.value)
            if n is not None:
                b = n < 1.0
        if b is not None:
            spec.transparent, spec.transparency_source = b, e.ptr
            spec.sources["transparent"] = e.ptr
    e = pick(entries, BG_KEYS)
    if e:
        t = txt(e.value)
        if t:
            s = t.strip().lower()
            if s in ("transparent", "none", "alpha"):
                if spec.transparent is None:
                    spec.transparent = True
                spec.background = "transparent"
                spec.transparency_source = spec.transparency_source or e.ptr
                spec.sources["transparent"] = e.ptr
            else:
                if spec.transparent is None:
                    spec.transparent = False
                spec.background = t
                spec.sources["background"] = e.ptr
        elif isinstance(e.value, bool):
            spec.background = "transparent" if e.value else "opaque"
            if spec.transparent is None:
                spec.transparent = e.value

    # line width
    e = pick(entries, LW_KEYS)
    if e:
        n = fnum(e.value)
        if n is not None:
            unit = unit_of_key(e.key) or _sibling_unit(e) or unit_of_text(e.value) or "pt"
            try:
                spec.min_linewidth_pt = to_pt(n, unit, spec.dpi)
                spec.linewidth_source = e.ptr
                spec.sources["min_line_width_pt"] = e.ptr
            except Exception as exc:
                spec.warnings.append(f"cannot convert line width at {e.ptr}: {exc}")

    # file size limit
    e = pick(entries, MAX_KEYS)
    if e:
        v = e.value
        value = fnum(v)
        unit = None
        explicit = False
        for suffix, u in (("kib", "KB"), ("kb", "KB"), ("mib", "MB"), ("mb", "MB"),
                          ("bytes", "BYTES"), ("byte", "BYTES")):
            if e.key.endswith(suffix):
                unit, explicit = u, True
                break
        if isinstance(v, dict):
            for k in ("unit", "units", "uom"):
                if k in v:
                    s = str(v[k]).lower()
                    if "kib" in s or "kb" in s or "kilobyte" in s:
                        unit, explicit = "KB", True
                    elif "mib" in s or "mb" in s or "megabyte" in s:
                        unit, explicit = "MB", True
                    elif "byte" in s:
                        unit, explicit = "BYTES", True
                    break
        elif isinstance(v, str):
            s = v.lower()
            if "kib" in s or "kb" in s or "kilobyte" in s:
                unit, explicit = "KB", True
            elif "mib" in s or "mb" in s or "megabyte" in s:
                unit, explicit = "MB", True
            elif "byte" in s:
                unit, explicit = "BYTES", True
        if value is not None:
            if not explicit:
                unit = "BYTES" if value >= 100_000 else ("KB" if value >= 32 else "MB")
                spec.assumptions.append(f"{e.ptr}: size limit unit inferred as {unit}")
            mult = {"KB": 1024, "MB": 1024 * 1024, "BYTES": 1}[unit]
            spec.max_file_size_value, spec.max_file_size_unit = float(value), unit
            spec.max_file_size_bytes = int(round(value * mult))
            spec.max_file_size_source = e.ptr
            spec.sources["max_file_size_bytes"] = e.ptr

    # vector
    e = pick(entries, VECTOR_KEYS)
    if e:
        b = boolean(e.value)
        if b is not None:
            spec.require_vector, spec.vector_source = b, e.ptr
            spec.sources["vector"] = e.ptr

    # contract
    if contract_src is not None:
        spec.output_contract = _contract_value(contract_src.value)
        spec.contract_source = contract_src.ptr
        spec.sources["output_contract"] = contract_src.ptr

    # unknown top-level requirement keys
    seen = set()
    for e in entries:
        if e.depth == 0 and e.key not in KNOWN_KEYS and any(
            w in e.key for w in ("synthetic", "note", "description", "comment",
                                 "example", "generator", "author", "version", "schema")):
            continue
        if e.depth == 0 and e.key not in KNOWN_KEYS and e.key not in WRAPPER_KEYS and e.key not in seen:
            seen.add(e.key)
            spec.unknown_keys.append(e.ptr)
    return spec


def spec_summary(spec: Spec) -> dict:
    return {
        "source": spec.source,
        "case_id": spec.case_id,
        "case_id_source": spec.case_id_source,
        "file_name": spec.file_name,
        "format": spec.fmt,
        "width_mm": spec.width_mm,
        "height_mm": spec.height_mm,
        "dpi": spec.dpi,
        "color_mode": spec.color_mode,
        "compression": spec.compression,
        "font_family": spec.font_family,
        "font_embed": spec.font_embed,
        "font_type": spec.font_type,
        "transparent": spec.transparent,
        "background": spec.background,
        "min_linewidth_pt": spec.min_linewidth_pt,
        "max_file_size_bytes": spec.max_file_size_bytes,
        "require_vector": spec.require_vector,
        "output_contract": spec.output_contract,
        "assumptions": spec.assumptions,
        "warnings": spec.warnings,
        "unknown_keys": spec.unknown_keys,
        "sources": spec.sources,
    }
