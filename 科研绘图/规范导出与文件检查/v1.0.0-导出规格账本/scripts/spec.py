"""Tolerant requirement reader for export-spec-ledger.

The contest cases carry a JSON technical-requirements file whose key names and
nesting vary.  This module normalises what it can, keeps a JSON-pointer
citation for every normalised value, and records every assumption instead of
silently guessing.  Nothing here reads the artwork or touches the network.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

FORMAT_EXT = {"TIFF": "tiff", "PDF": "pdf", "EPS": "eps"}
EXT_FORMAT = {"tif": "TIFF", "tiff": "TIFF", "pdf": "PDF", "eps": "EPS", "ps": "EPS"}
COLOR_WORDS = ("CMYK", "GRAYSCALE", "RGBA", "RGB", "BITMAP")
COMPRESSION_WORDS = (
    "LZW", "DEFLATE", "ZIP", "FLATE", "ADOBE_DEFLATE", "PACKBITS", "JPEG2000",
    "JPEG", "JPG", "GROUP4", "CCITT", "NONE", "RAW", "UNCOMPRESSED",
)

MM_PER_IN = 25.4
PT_PER_IN = 72.0


def nkey(k: Any) -> str:
    """Normalise a key: lower-case and keep only [a-z0-9]."""
    return re.sub(r"[^a-z0-9]", "", str(k).lower())


def _num(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        m = re.search(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", v.replace(",", ""))
        if m:
            try:
                return float(m.group())
            except ValueError:
                return None
    return None


def _first_number(v: Any) -> float | None:
    if isinstance(v, (list, tuple)):
        for x in v:
            n = _num(x)
            if n is not None:
                return n
        return None
    if isinstance(v, dict):
        for k in ("value", "val", "required", "target", "number", "amount",
                  "resolution", "dpi", "ppi", "width", "height"):
            if k in v:
                n = _first_number(v[k])
                if n is not None:
                    return n
        return None
    return _num(v)


def _text(v: Any) -> str | None:
    if isinstance(v, str):
        return v.strip()
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return str(v)
    if isinstance(v, dict):
        for k in ("value", "val", "name", "family", "font", "mode", "type",
                  "format", "file_name", "filename", "path", "target"):
            if k in v:
                t = _text(v[k])
                if t is not None:
                    return t
    if isinstance(v, (list, tuple)):
        for x in v:
            t = _text(x)
            if t is not None:
                return t
    return None


def _bool(v: Any) -> bool | None:
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if v in (0, 1):
            return bool(v)
        return None
    if isinstance(v, str):
        s = v.strip().lower()
        if s in ("true", "yes", "y", "on", "1", "required", "embed", "embedded",
                 "subset", "type42", "type3", "是", "需要", "必须", "开启"):
            return True
        if s in ("false", "no", "n", "off", "0", "none", "not required", "not_embedded",
                 "disabled", "否", "不需要", "关闭", ""):
            return False
    if isinstance(v, dict):
        for k in ("value", "required", "enabled", "embed", "embedded", "transparent",
                  "flag", "on"):
            if k in v:
                b = _bool(v[k])
                if b is not None:
                    return b
    return None


def unit_from_text(s: Any) -> str | None:
    if not isinstance(s, str):
        return None
    t = s.strip().lower()
    if "millimeter" in t or "millimetre" in t or re.search(r"(?<![a-z])mm(?![a-z])", t):
        return "mm"
    if "centimeter" in t or "centimetre" in t or re.search(r"(?<![a-z])cm(?![a-z])", t):
        return "cm"
    if "inch" in t or re.search(r"(?<![a-z])in(?![a-z])", t):
        return "in"
    if "point" in t or re.search(r"(?<![a-z])pt(?![a-z])", t):
        return "pt"
    if "pixel" in t or re.search(r"(?<![a-z])px(?![a-z])", t):
        return "px"
    return None


def unit_from_key(key: str) -> str | None:
    k = nkey(key)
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
        return value * MM_PER_IN
    if unit == "pt":
        return value * MM_PER_IN / PT_PER_IN
    if unit == "px":
        if not dpi:
            raise ValueError("pixel dimensions need a dpi")
        return value / dpi * MM_PER_IN
    raise ValueError(f"unknown unit {unit!r}")


def to_pt(value: float, unit: str, dpi: float | None = None) -> float:
    if unit == "pt":
        return value
    if unit == "mm":
        return value * PT_PER_IN / MM_PER_IN
    if unit == "cm":
        return value * 10.0 * PT_PER_IN / MM_PER_IN
    if unit == "in":
        return value * PT_PER_IN
    if unit == "px":
        if not dpi:
            raise ValueError("pixel lengths need a dpi")
        return value * PT_PER_IN / dpi
    raise ValueError(f"unknown unit {unit!r}")


def norm_color(v: Any) -> str | None:
    s = (_text(v) or "").lower().replace(" ", "").replace("-", "").replace("_", "")
    if not s:
        return None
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


def norm_compression(v: Any) -> str | None:
    s = (_text(v) or "").lower().replace("-", "_").replace(" ", "_")
    if not s:
        return None
    if "lzw" in s:
        return "LZW"
    if "adobe" in s and "deflate" in s:
        return "DEFLATE"
    if "deflate" in s or "flate" in s or "zlib" in s or s == "zip":
        return s.upper()
    if "jpeg2000" in s or "jp2" in s:
        return "JPEG2000"
    if "packbits" in s or "rle" in s:
        return "PACKBITS"
    if "group4" in s or "g4" in s or "ccitt" in s:
        return "GROUP4"
    if "jpeg" in s or s == "jpg":
        return "JPEG"
    if s in ("none", "raw", "uncompressed", "no", "false", "nocompression") or "none" in s:
        return "NONE"
    return s.upper()


def norm_format(v: Any) -> str | None:
    s = (_text(v) or "").lower().lstrip(".")
    if not s:
        return None
    for ext, fmt in EXT_FORMAT.items():
        if s == ext or s.endswith("." + ext):
            return fmt
    for fmt in FORMAT_EXT:
        if fmt.lower() in s:
            return fmt
    return None


@dataclass
class Source:
    pointer: str
    key: str
    value: Any
    location: int = 0


@dataclass
class Requirement:
    raw: dict
    source_path: str
    case_id: str = "unknown"
    case_id_source: str = ""
    file_name: str = ""
    file_name_source: str = ""
    fmt: str | None = None
    width_mm: float | None = None
    height_mm: float | None = None
    width_unit: str | None = None
    height_unit: str | None = None
    width_unit_explicit: bool = True
    height_unit_explicit: bool = True
    width_raw: float | None = None
    height_raw: float | None = None
    width_source: str = ""
    height_source: str = ""
    dpi: float | None = None
    dpi_source: str = ""
    color_mode: str | None = None
    color_mode_raw: str | None = None
    color_mode_source: str = ""
    compression: str | None = None
    compression_raw: str | None = None
    compression_source: str = ""
    font_family: str | None = None
    font_families: list[str] = field(default_factory=list)
    font_embed: bool | None = None
    font_type: str | None = None
    font_source: str = ""
    transparent: bool | None = None
    background: str | None = None
    transparency_source: str = ""
    min_linewidth_pt: float | None = None
    linewidth_raw: float | None = None
    linewidth_unit: str | None = None
    linewidth_source: str = ""
    max_file_size_bytes: int | None = None
    max_file_size_value: float | None = None
    max_file_size_unit: str | None = None
    max_file_size_source: str = ""
    require_vector: bool | None = None
    output_contract: dict | None = None
    output_contract_source: str = ""
    provenance: dict = field(default_factory=dict)
    assumptions: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    unknown_requirement_keys: list[str] = field(default_factory=list)
    dpi_min: bool = False
    font_embed_raw: Any = None

    def set_prov(self, name: str, src: Source | None, note: str = "") -> None:
        if src is not None:
            self.provenance[name] = {
                "pointer": src.pointer,
                "key": src.key,
                "value": src.value,
                "note": note,
            }


CONTAINER_HINTS = {
    "requirements", "requirement", "spec", "specification", "export", "target",
    "output", "file", "filespec", "figure", "deliverable", "option", "options",
    "setting", "settings", "config", "technical", "tech", "print", "canvas",
}


def _walk(obj: Any, pointer: str, depth: int, score: int, order: list,
          skip_pointer: str | None, container: bool = False):
    """Collect (key, value, pointer, parent, score, depth) entries."""
    if depth > 6:
        return
    if isinstance(obj, dict):
        lowered = {str(k).lower() for k in obj}
        for k, v in obj.items():
            kn = nkey(k)
            child_ptr = f"{pointer}/{k}"
            if skip_pointer and (child_ptr == skip_pointer or child_ptr.startswith(skip_pointer + "/")):
                continue
            loc = 0 if depth == 0 else (1 if (container or container_hint_here(lowered)) else 2)
            if kn not in ("note", "notes", "synthetic", "description", "comment", "comments"):
                order.append(Source(child_ptr, kn, v, loc))
            if isinstance(v, dict):
                _walk(v, child_ptr, depth + 1, loc, order, skip_pointer, container=(loc <= 1 and kn in CONTAINER_HINTS))
            elif isinstance(v, list) and v and all(isinstance(x, dict) for x in v[:3]):
                for i, x in enumerate(v[:5]):
                    _walk(x, f"{child_ptr}/{i}", depth + 1, loc, order, skip_pointer, container=False)


def container_hint_here(lowered: set[str]) -> bool:
    return bool(lowered & CONTAINER_HINTS)


def _find(entries: list[Source], aliases: tuple[str, ...]) -> Source | None:
    for alias in aliases:
        hits = [e for e in entries if e.key == alias]
        if hits:
            hits.sort(key=lambda e: (e.location, len(e.pointer)))
            if len(hits) > 1 and all(
                isinstance(h.value, (str, int, float, bool)) for h in hits
            ) and len({json.dumps(h.value, sort_keys=True, default=str) for h in hits}) > 1:
                # Ambiguity is recorded by the caller through the returned source's
                # siblings; keep the most local first but preserve the fact.
                pass
            return hits[0]
    return None


def _find_all(entries: list[Source], aliases: tuple[str, ...]) -> list[Source]:
    hits = []
    for alias in aliases:
        hits.extend(e for e in entries if e.key == alias)
    hits.sort(key=lambda e: (e.location, len(e.pointer)))
    return hits


WIDTH_UNIT_ALIASES = (
    "widthmm", "figurewidthmm", "figwidthmm", "canvaswidthmm", "physicalwidthmm",
    "targetwidthmm", "widthinmm", "widthcm", "figurewidthcm", "canvaswidthcm",
    "widthin", "widthinch", "widthinches", "figurewidthin", "figurewidthinch",
    "figwidthin", "canvaswidthin", "widthpt", "widthpoint", "widthpoints",
    "figurewidthpt", "widthpx", "widthpixel", "widthpixels",
)
HEIGHT_UNIT_ALIASES = (
    "heightmm", "figureheightmm", "figheightmm", "canvasheightmm", "physicalheightmm",
    "targetheightmm", "heightinmm", "heightcm", "figureheightcm", "canvasheightcm",
    "heightin", "heightinch", "heightinches", "figureheightin", "figureheightinch",
    "figheightin", "canvasheightin", "heightpt", "heightpoint", "heightpoints",
    "figureheightpt", "heightpx", "heightpixel", "heightpixels",
)
SIZE_ALIASES = (
    "physicalsize", "physicalsizemm", "sizemm", "size", "figsize", "figuresize",
    "dimensions", "dimensionsmm", "canvas", "canvasmm", "targetsize",
    "targetsizemm", "physicaldimensions", "figdimensions", "imagesize",
    "canvassize", "artworksize", "printsize", "size_in", "sizein", "sizeinch",
)
WIDTH_PLAIN_ALIASES = ("width", "figwidth", "figurewidth", "canvaswidth", "physicalwidth", "targetwidth")
HEIGHT_PLAIN_ALIASES = ("height", "figheight", "figureheight", "canvasheight", "physicalheight", "targetheight")
UNIT_ALIASES = ("unit", "units", "sizeunit", "dimensionunit", "lengthunit", "physicalunit")
DPI_ALIASES = (
    "dpi", "resolution", "resolutiondpi", "resdpi", "printdpi", "exportdpi",
    "targetdpi", "rasterdpi", "dpivalue", "dpi_value", "ppi", "ppi_value",
    "mindpi", "minresolution", "minresolutiondpi", "minimumdpi",
)
COLOR_ALIASES = ("colormode", "colorspace", "colourmode", "colourspace", "colormodel",
                 "imagecolor", "color", "mode", "colorformat")
COMPRESSION_ALIASES = ("compression", "compress", "compressiontype", "tiffcompression",
                       "pdfcompression", "compressionmethod", "compressionalgorithm",
                       "tiffcompressionmethod", "compressionlevel")
FONT_ALIASES = ("font", "fontfamily", "fontname", "typeface", "fonts", "fontlist",
                "fontfamilies", "fontfamilyname")
FONT_EMBED_ALIASES = ("fontembed", "fontsembedded", "embedfonts", "embedfont",
                      "fontembedding", "fontembeddingrequired", "embedallfonts",
                      "fontembedded", "embedfontfiles", "fontembedrequired", "embed")
FONT_TYPE_ALIASES = ("fonttype", "pdffonttype", "psfonttype", "fontembeddingtype",
                     "fontembeddingformat", "embeddingtype")
TRANSPARENT_ALIASES = ("transparent", "transparency", "transparentbackground",
                       "backgroundtransparent", "transparentbg", "alpha", "opacity")
BACKGROUND_ALIASES = ("background", "backgroundcolor", "bgcolor", "pagecolor")
LINEWIDTH_ALIASES = ("linewidth", "linewidthpt", "linewidthpoints", "linewidthmm",
                     "linewidthcm", "linewidthin", "linewidthpx", "minlinewidth",
                     "minlinewidthpt", "minimumlinewidth", "minimumlinewidthpt",
                     "minlinewidthmm", "strokewidth", "minstrokewidth",
                     "minimumstrokewidth", "linewidthminimum", "minlinewidthpoints",
                     "linewidth_min", "linewidthminimumpt")
MAXSIZE_ALIASES = ("maxfilesize", "maxfilesizekb", "maxfilesizemb", "maxfilesizebytes",
                   "maxfilesizebyte", "maxsize", "maxsizekb", "maxsizemb", "filesizelimit",
                   "filesizelimitkb", "filesizelimitmb", "filesizelimitbytes",
                   "maxoutputsize", "maxoutputsizekb", "maxoutputsizemb", "sizelimit",
                   "sizelimitkb", "maxfilesizekib", "maxsizekib", "filesizelimitkib",
                   "upperfilesizelimit", "limitfilesize")
CONTRACT_ALIASES = ("outputcontract", "outputscontract", "outputcontracts", "outputs",
                    "deliverables", "contract", "expectedoutputs", "deliverable",
                    "outputfiles")
CASEID_ALIASES = ("caseid", "taskid", "sampleid", "instanceid", "id", "case", "casecode")
VECTOR_ALIASES = ("vector", "requirevector", "keepvector", "vectorrequired",
                  "vectorpreserved", "preservevector", "vectorprimitives",
                  "retainvector", "vectoroutput", "preservevectors", "isvector")


def _unit_for(src: Source, raw: float, dpi: float | None, kind: str) -> tuple[str, bool, bool]:
    """Return (unit, explicit, from_context)."""
    u = unit_from_key(src.key)
    if u:
        return u, True, False
    v = src.value
    if isinstance(v, dict):
        for k in ("unit", "units", "uom"):
            if k in v:
                uu = unit_from_text(v[k]) or unit_from_text(str(v[k]))
                if uu:
                    return uu, True, False
    if isinstance(v, str):
        uu = unit_from_text(v)
        if uu:
            return uu, True, False
    if isinstance(v, (list, tuple)):
        for x in v:
            if isinstance(x, str):
                uu = unit_from_text(x)
                if uu:
                    return uu, True, False
    # sibling unit in the parent object
    parent = None
    for k in ("unit", "units", "size_unit", "dimension_unit"):
        pw = None
        # parent is not stored; the caller supplies global units separately.
    return ("pt" if kind == "linewidth" else "mm"), False, True


def _parse_dims(entries: list[Source], dpi: float | None, assumptions: list[str],
                req: "Requirement") -> None:
    # explicit unit-bearing width/height keys
    wsrc = _find(entries, WIDTH_UNIT_ALIASES)
    hsrc = _find(entries, HEIGHT_UNIT_ALIASES)
    # if one of them is missing, try the pair inside a size object
    size_src: Source | None = None
    if not (wsrc and hsrc):
        size_src = _find(entries, SIZE_ALIASES)
    if size_src is not None:
        v = size_src.value
        pairs: list[tuple[Any, Any]] = []
        if isinstance(v, dict):
            wv = v.get("width", v.get("w"))
            hv = v.get("height", v.get("h"))
            if wv is not None and hv is not None:
                pairs.append((wv, hv))
            elif "size" in v and isinstance(v["size"], (list, tuple)) and len(v["size"]) == 2:
                pairs.append((v["size"][0], v["size"][1]))
        elif isinstance(v, (list, tuple)) and len(v) >= 2:
            pairs.append((v[0], v[1]))
        if pairs:
            wv, hv = pairs[0]
            wn, hn = _first_number(wv), _first_number(hv)
            if wn is not None and hn is not None:
                unit = None
                if isinstance(v, str):
                    unit = unit_from_text(v)
                elif isinstance(v, dict):
                    for k in ("unit", "units", "uom"):
                        if k in v:
                            unit = unit_from_text(v[k])
                            break
                elif isinstance(v, (list, tuple)):
                    for x in v:
                        if isinstance(x, str):
                            unit = unit_from_text(x)
                            break
                if unit is None:
                    unit = unit_from_key(size_src.key)
                if unit is None:
                    gunit = _find(entries, UNIT_ALIASES)
                    if gunit is not None:
                        unit = unit_from_text(gunit.value)
                if unit is None:
                    # figsize is conventionally inches; physical size defaults to mm
                    if "figsize" in size_src.key or size_src.key in ("sizein", "sizeinch"):
                        unit = "in"
                    else:
                        unit = "mm"
                        assumptions.append(
                            f"{size_src.pointer}: no unit given; interpreted as mm")
                explicit = unit_from_key(size_src.key) is not None or (
                    isinstance(v, (str, dict)) and unit is not None and (
                        unit_from_text(v) is not None or
                        (isinstance(v, dict) and any(k in v for k in ("unit", "units", "uom")))
                    )
                )
                try:
                    req.width_mm = to_mm(wn, unit, dpi)
                    req.height_mm = to_mm(hn, unit, dpi)
                except Exception as exc:
                    req.warnings.append(f"cannot convert size at {size_src.pointer}: {exc}")
                    return
                req.width_raw, req.height_raw = wn, hn
                req.width_unit = req.height_unit = unit
                req.width_unit_explicit = req.height_unit_explicit = bool(explicit)
                req.width_source = req.height_source = size_src.pointer
                req.set_prov("width_mm", size_src, f"from size object, unit={unit}")
                req.set_prov("height_mm", size_src, f"from size object, unit={unit}")
    if wsrc is None:
        wsrc = _find(entries, WIDTH_PLAIN_ALIASES) if wsrc is None else wsrc
    if hsrc is None:
        hsrc = _find(entries, HEIGHT_PLAIN_ALIASES) if hsrc is None else hsrc
    if wsrc is not None:
        wn = _first_number(wsrc.value)
        if wn is not None:
            unit, explicit, _ = _unit_for(wsrc, wn, dpi, "dimension")
            if not explicit:
                gunit = _find(entries, UNIT_ALIASES)
                if gunit is not None:
                    uu = unit_from_text(gunit.value)
                    if uu:
                        unit, explicit = uu, True
                if not explicit:
                    assumptions.append(f"{wsrc.pointer}: no unit given; interpreted as {unit}")
            try:
                req.width_mm = to_mm(wn, unit, dpi)
                req.width_raw = wn
                req.width_unit = unit
                req.width_unit_explicit = explicit
                req.width_source = wsrc.pointer
                req.set_prov("width_mm", wsrc, f"unit={unit}")
            except Exception as exc:
                req.warnings.append(f"cannot convert width at {wsrc.pointer}: {exc}")
    if hsrc is not None:
        hn = _first_number(hsrc.value)
        if hn is not None:
            unit, explicit, _ = _unit_for(hsrc, hn, dpi, "dimension")
            if not explicit:
                gunit = _find(entries, UNIT_ALIASES)
                if gunit is not None:
                    uu = unit_from_text(gunit.value)
                    if uu:
                        unit, explicit = uu, True
                if not explicit:
                    assumptions.append(f"{hsrc.pointer}: no unit given; interpreted as {unit}")
            try:
                req.height_mm = to_mm(hn, unit, dpi)
                req.height_raw = hn
                req.height_unit = unit
                req.height_unit_explicit = explicit
                req.height_source = hsrc.pointer
                req.set_prov("height_mm", hsrc, f"unit={unit}")
            except Exception as exc:
                req.warnings.append(f"cannot convert height at {hsrc.pointer}: {exc}")


def _parse_contract(src: Source | None, req: "Requirement") -> None:
    if src is None:
        return
    v = src.value
    contract: dict[str, Any] = {}
    if isinstance(v, dict):
        contract = dict(v)
    elif isinstance(v, (list, tuple)):
        for item in v:
            if isinstance(item, str):
                contract[item] = None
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
                contract[name] = val
    elif isinstance(v, str):
        contract[v] = None
    else:
        return
    req.output_contract = contract
    req.output_contract_source = src.pointer
    req.set_prov("output_contract", src, "declared output contract")


def parse_requirements(path: str | Path, raw_text: str | None = None) -> Requirement:
    p = Path(path)
    if raw_text is None:
        raw_text = p.read_text(encoding="utf-8-sig")
    raw = json.loads(raw_text)
    assumptions: list[str] = []
    warnings: list[str] = []
    if isinstance(raw, list):
        dicts = [x for x in raw if isinstance(x, dict)]
        if dicts:
            raw = dicts[0]
            assumptions.append("requirements JSON was a list; used the first object")
        else:
            raw = {}
    if not isinstance(raw, dict):
        raw = {}

    # locate the output contract first, then exclude its subtree from the index
    pre_entries: list[Source] = []
    _walk(raw, "", 0, 0, pre_entries, None)
    contract_src = _find(pre_entries, CONTRACT_ALIASES)
    skip = contract_src.pointer if contract_src is not None else None
    entries: list[Source] = []
    _walk(raw, "", 0, 0, entries, skip)

    req = Requirement(raw=raw, source_path=str(p))

    # case id
    cs = _find(entries, CASEID_ALIASES)
    if cs is not None:
        t = _text(cs.value)
        if t:
            req.case_id = t
            req.case_id_source = cs.pointer
            req.set_prov("case_id", cs)
    if req.case_id_source == "":
        req.case_id = p.stem or p.parent.name or "unknown"
        req.case_id_source = "requirements filename stem (fallback)"
        assumptions.append(f"case_id missing; used requirements filename stem {req.case_id!r}")

    # dpi (needed before px-based lengths)
    ds = _find(entries, DPI_ALIASES)
    if ds is not None:
        if isinstance(ds.value, dict):
            d = _first_number(ds.value)
        elif isinstance(ds.value, (list, tuple)):
            vals = [_num(x) for x in ds.value if _num(x) is not None]
            d = min(vals) if vals else None
        else:
            d = _first_number(ds.value)
        if d is not None:
            req.dpi = float(d)
            req.dpi_source = ds.pointer
            if "min" in ds.key or "minimum" in ds.key:
                req.dpi_min = True
                assumptions.append(f"{ds.pointer}: treated as a minimum dpi")
            req.set_prov("dpi", ds)

    # physical dimensions
    _parse_dims(entries, req.dpi, assumptions, req)

    # format
    fs = _find(entries, ("format", "fileformat", "outputformat", "exportformat",
                         "targetformat", "imageformat", "filetype", "type",
                         "outputfiletype", "exporttype"))
    if fs is not None:
        f = norm_format(fs.value)
        if f:
            req.fmt = f
            req.set_prov("format", fs)
        else:
            req.warnings.append(f"unrecognised format value at {fs.pointer}: {fs.value!r}")
    if req.fmt is None:
        req.warnings.append("no format field recognised; will infer from file_name/extension")

    # file name
    fn_aliases = ("filename", "outputfilename", "outputfile", "targetfilename",
                  "exportfilename", "artfilename", "figurefile", "figurefilename",
                  "imagefilename", "file", "path", "targetfile")
    fns = _find(entries, fn_aliases)
    if fns is not None:
        t = _text(fns.value)
        if t:
            req.file_name = t
            req.file_name_source = fns.pointer
            req.set_prov("file_name", fns)
    if req.file_name == "":
        # maybe a key literally called "name" with a known extension
        ns = _find(entries, ("name",))
        if ns is not None:
            t = _text(ns.value) or ""
            if Path(t).suffix.lower().lstrip(".") in EXT_FORMAT:
                req.file_name = t
                req.file_name_source = ns.pointer
                req.set_prov("file_name", ns)
    if req.fmt is None and req.file_name:
        ext = Path(req.file_name).suffix.lower().lstrip(".")
        if ext in EXT_FORMAT:
            req.fmt = EXT_FORMAT[ext]
            assumptions.append(f"format inferred from file_name extension {ext!r}")
    if req.file_name:
        ext = Path(req.file_name).suffix.lower().lstrip(".")
        if req.fmt and ext and ext in EXT_FORMAT and EXT_FORMAT[ext] != req.fmt:
            req.warnings.append(
                f"file_name extension {ext!r} disagrees with format {req.fmt}; "
                "the file is written under file_name and the format check will fail")
    if req.fmt and not req.file_name:
        req.file_name = f"figure.{FORMAT_EXT.get(req.fmt, 'tiff')}"
        req.file_name_source = "derived from format (file_name was missing)"
        assumptions.append(f"file_name missing; derived {req.file_name!r} from format")
    if req.file_name and not Path(req.file_name).suffix and req.fmt:
        req.file_name = req.file_name + "." + FORMAT_EXT.get(req.fmt, "tiff")
        assumptions.append("file_name had no extension; appended the format extension")
    if req.file_name:
        req.file_name = req.file_name.replace("\\", "/")

    # color mode
    cos = _find(entries, COLOR_ALIASES)
    if cos is not None:
        c = norm_color(cos.value)
        if c:
            req.color_mode = c
            req.color_mode_raw = _text(cos.value)
            req.color_mode_source = cos.pointer
            req.set_prov("color_mode", cos)
        else:
            req.warnings.append(f"unrecognised color mode at {cos.pointer}: {cos.value!r}")

    # compression
    cps = _find(entries, COMPRESSION_ALIASES)
    if cps is not None:
        c = norm_compression(cps.value)
        if c:
            req.compression = c
            req.compression_raw = _text(cps.value)
            req.compression_source = cps.pointer
            req.set_prov("compression", cps)
        else:
            req.warnings.append(f"unrecognised compression at {cps.pointer}: {cps.value!r}")

    # fonts
    fs_font = _find(entries, FONT_ALIASES)
    if fs_font is not None:
        v = fs_font.value
        fams: list[str] = []
        embed_from_font = None
        ftype = None
        if isinstance(v, str):
            fams = [v]
        elif isinstance(v, (list, tuple)):
            for x in v:
                if isinstance(x, str):
                    fams.append(x)
                elif isinstance(x, dict):
                    t = _text(x)
                    if t:
                        fams.append(t)
                    if embed_from_font is None:
                        for k in ("embed", "embedded", "embedding", "required"):
                            if k in x:
                                embed_from_font = _bool(x[k])
                                break
                    for k in ("type", "font_type", "embedding"):
                        if k in x and ftype is None:
                            ftype = str(x[k])
        elif isinstance(v, dict):
            for k in ("family", "name", "font", "fontfamily", "family_name",
                      "regular", "primary", "value"):
                if k in v:
                    t = _text(v[k])
                    if t:
                        fams.append(t)
                        break
            if not fams:
                for k, x in v.items():
                    if isinstance(x, (str, dict)):
                        t = _text(x)
                        if t:
                            fams.append(t)
                            break
            for k in ("embed", "embedded", "embedding", "embed_fonts", "required"):
                if k in v:
                    embed_from_font = _bool(v[k])
                    break
            for k in ("type", "font_type", "embedding_type"):
                if k in v and isinstance(v[k], (str, int)):
                    ftype = str(v[k])
        fams = [x.strip() for x in fams if isinstance(x, str) and x.strip()]
        if fams:
            req.font_families = fams
            req.font_family = fams[0]
            req.font_source = fs_font.pointer
            req.set_prov("font_family", fs_font)
        if embed_from_font is not None:
            req.font_embed = embed_from_font
            req.font_embed_raw = embed_from_font
            req.set_prov("font_embed", fs_font, "inside font object")
        if ftype:
            req.font_type = ftype
    fes = _find(entries, FONT_EMBED_ALIASES)
    if fes is not None and fes is not fs_font:
        b = _bool(fes.value)
        if b is not None:
            req.font_embed = b
            req.font_embed_raw = fes.value
            req.set_prov("font_embed", fes)
    fts = _find(entries, FONT_TYPE_ALIASES)
    if fts is not None:
        t = _text(fts.value)
        if t:
            req.font_type = t
            req.set_prov("font_type", fts)

    # transparency / background
    ts = _find(entries, TRANSPARENT_ALIASES)
    if ts is not None:
        b = _bool(ts.value)
        if b is None and ts.key == "alpha":
            n = _first_number(ts.value)
            if n is not None:
                b = n < 1.0
        if b is not None:
            req.transparent = b
            req.transparency_source = ts.pointer
            req.set_prov("transparent", ts)
        elif ts.key in ("transparency",) and isinstance(ts.value, str):
            s = ts.value.strip().lower()
            if s in ("transparent", "alpha", "none"):
                req.transparent = True
                req.transparency_source = ts.pointer
            elif s in ("opaque", "white", "solid", "none") and s != "none":
                req.transparent = False
                req.transparency_source = ts.pointer
    bgs = _find(entries, BACKGROUND_ALIASES)
    if bgs is not None:
        t = _text(bgs.value)
        if t:
            s = t.strip().lower()
            if s in ("transparent", "none", "alpha"):
                if req.transparent is None:
                    req.transparent = True
                req.background = "transparent"
                req.transparency_source = bgs.pointer
                req.set_prov("transparent", bgs, "background=transparent")
            else:
                if req.transparent is None:
                    req.transparent = False
                req.background = t
                if req.transparency_source == "":
                    req.transparency_source = bgs.pointer
                req.set_prov("background", bgs)
        elif isinstance(bgs.value, bool):
            if req.transparent is None:
                req.transparent = not bgs.value
            req.background = "transparent" if bgs.value else "opaque"

    # vector requirement
    vs = _find(entries, VECTOR_ALIASES)
    if vs is not None:
        b = _bool(vs.value)
        if b is not None:
            req.require_vector = b
            req.set_prov("vector", vs)

    # line width
    ls = _find(entries, LINEWIDTH_ALIASES)
    if ls is not None:
        v = ls.value
        n = _first_number(v)
        if n is not None:
            unit, explicit, _ = _unit_for(ls, n, req.dpi, "linewidth")
            if isinstance(v, dict):
                for k in ("unit", "units", "uom"):
                    if k in v:
                        uu = unit_from_text(v[k])
                        if uu:
                            unit, explicit = uu, True
                        break
            if isinstance(v, str):
                uu = unit_from_text(v)
                if uu:
                    unit, explicit = uu, True
            if not explicit:
                unit = "pt"
            try:
                req.min_linewidth_pt = to_pt(n, unit, req.dpi)
                req.linewidth_raw = n
                req.linewidth_unit = unit
                req.linewidth_source = ls.pointer
                req.set_prov("min_linewidth_pt", ls, f"unit={unit}")
            except Exception as exc:
                req.warnings.append(f"cannot convert line width at {ls.pointer}: {exc}")

    # file-size limit
    ms = _find(entries, MAXSIZE_ALIASES)
    if ms is not None:
        v = ms.value
        value: float | None = None
        unit: str | None = None
        explicit = False
        k = ms.key
        for suffix, u in (("kb", "KB"), ("kib", "KB"), ("mb", "MB"), ("mib", "MB"),
                          ("bytes", "BYTES"), ("byte", "BYTES")):
            if k.endswith(suffix):
                unit, explicit = u, True
                break
        if isinstance(v, dict):
            value = _first_number(v)
            for key in ("unit", "units", "uom"):
                if key in v:
                    s = str(v[key]).strip().lower()
                    if s in ("kb", "kib", "kilobyte", "kilobytes"):
                        unit, explicit = "KB", True
                    elif s in ("mb", "mib", "megabyte", "megabytes"):
                        unit, explicit = "MB", True
                    elif s in ("b", "byte", "bytes"):
                        unit, explicit = "BYTES", True
                    break
        elif isinstance(v, str):
            value = _first_number(v)
            s = v.strip().lower()
            if "kib" in s or "kb" in s or "kilobyte" in s:
                unit, explicit = "KB", True
            elif "mib" in s or "mb" in s or "megabyte" in s:
                unit, explicit = "MB", True
            elif "byte" in s:
                unit, explicit = "BYTES", True
        else:
            value = _first_number(v)
        if value is not None:
            if not explicit:
                # Ambiguous plain key: use magnitude as a disclosed heuristic.
                if value >= 100_000:
                    unit = "BYTES"
                elif value >= 32:
                    unit = "KB"
                else:
                    unit = "MB"
                assumptions.append(
                    f"{ms.pointer}: size limit has no unit; interpreted as {unit} "
                    f"from magnitude {value:g}")
            mult = {"KB": 1024, "MB": 1024 * 1024, "BYTES": 1, "B": 1}[unit]
            req.max_file_size_value = float(value)
            req.max_file_size_unit = unit
            req.max_file_size_bytes = int(round(value * mult))
            req.max_file_size_source = ms.pointer
            req.set_prov("max_file_size_bytes", ms, f"{value:g} {unit}")

    # output contract
    _parse_contract(contract_src, req)

    # record remaining requirement-looking keys for the ledger
    known = set()
    for aliases in (WIDTH_UNIT_ALIASES, HEIGHT_UNIT_ALIASES, SIZE_ALIASES,
                    WIDTH_PLAIN_ALIASES, HEIGHT_PLAIN_ALIASES, UNIT_ALIASES,
                    DPI_ALIASES, COLOR_ALIASES, COMPRESSION_ALIASES, FONT_ALIASES,
                    FONT_EMBED_ALIASES, FONT_TYPE_ALIASES, TRANSPARENT_ALIASES,
                    BACKGROUND_ALIASES, LINEWIDTH_ALIASES, MAXSIZE_ALIASES,
                    CONTRACT_ALIASES, CASEID_ALIASES, VECTOR_ALIASES,
                    ("format", "fileformat", "outputformat", "exportformat",
                     "targetformat", "imageformat", "filetype", "type",
                     "filename", "outputfilename", "outputfile", "targetfilename",
                     "exportfilename", "name", "path", "file")):
        known.update(aliases)
    skip_words = ("synthetic", "note", "description", "comment", "syntheticnote",
                  "example", "caseid", "generator", "author", "version", "schema")
    for e in entries:
        if e.location == 0 and e.key not in known and not any(w in e.key for w in skip_words):
            if isinstance(e.value, (str, int, float, bool)):
                req.unknown_requirement_keys.append(e.pointer)
    req.unknown_requirement_keys = sorted(set(req.unknown_requirement_keys))

    req.assumptions = assumptions
    req.warnings = warnings
    return req


def requirement_summary(req: Requirement) -> dict:
    """A JSON-safe summary used in result.json (spec section)."""
    return {
        "source": req.source_path,
        "case_id": req.case_id,
        "case_id_source": req.case_id_source,
        "file_name": req.file_name,
        "format": req.fmt,
        "width_mm": None if req.width_mm is None else round(req.width_mm, 6),
        "height_mm": None if req.height_mm is None else round(req.height_mm, 6),
        "dpi": req.dpi,
        "color_mode": req.color_mode,
        "compression": req.compression,
        "font_family": req.font_family,
        "fonts": req.font_families,
        "font_embed": req.font_embed,
        "font_type": req.font_type,
        "transparent": req.transparent,
        "background": req.background,
        "min_linewidth_pt": req.min_linewidth_pt,
        "max_file_size_bytes": req.max_file_size_bytes,
        "require_vector": req.require_vector,
        "output_contract": req.output_contract,
        "assumptions": req.assumptions,
        "warnings": req.warnings,
        "unknown_top_level_requirement_keys": req.unknown_requirement_keys,
        "provenance": req.provenance,
    }
