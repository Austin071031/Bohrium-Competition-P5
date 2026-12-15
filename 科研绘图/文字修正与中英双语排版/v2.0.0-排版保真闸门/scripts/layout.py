#!/usr/bin/env python3
"""Label render/preserve: typeset approved copy and audit the untouched pixels.

This script is deliberately about *how the approved label is rendered*.  It
does not read task prose or decide terminology.  The calling agent supplies a
plan with approved text, line order, slots and protected regions; this script
measures real font glyphs, wraps and shrinks to fit, reconstructs the old text
background, renders each label on the original canvas, and audits the result:
changed pixels outside the declared edit regions, protected graphics, overlap,
residual old ink, glyph coverage, minimum size and language version.

Commands
--------
skeleton IMAGE --plan FILE [--case FILE] [--font-rules FILE] [--lang eng]
resolve  --map MAP.json --plan FILE [--style sans|serif] [--language LANG]
render   --plan FILE [--base CLEAN_PLATE.png] [--output FILE] [--check FILE]
audit    --plan FILE [--figure FILE] [--check FILE] [--out REPORT.json]
compose  --plan FILE --candidate CANDIDATE.png --out BASE.png [--mode masked|full]
finish   --case FILE --plan FILE --output DIR

Dependencies: Python 3, Pillow, numpy.  tesseract is used for OCR skeleton and
advisory readback when present; fontTools proves glyph coverage when present.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from functools import lru_cache
from pathlib import Path

try:
    import numpy as np
except Exception as exc:  # pragma: no cover
    raise SystemExit("numpy is required (pip install numpy): %s" % exc)
try:
    from PIL import Image, ImageDraw, ImageFont
except Exception as exc:  # pragma: no cover
    raise SystemExit("Pillow is required (pip install Pillow): %s" % exc)

try:
    from fontTools.ttLib import TTFont
except Exception:  # pragma: no cover - optional
    TTFont = None

SCHEMA = "bilingual-label-ledger/1"
CHECK_SCHEMA = "bilingual-label-ledger/labels-check/1"
CJK_RE = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
GREEK_FOLD = str.maketrans({
    "α": "a", "β": "b", "γ": "g", "δ": "d", "ε": "e", "ζ": "z", "η": "n",
    "θ": "o", "ι": "i", "κ": "k", "λ": "l", "μ": "u", "ν": "v", "ξ": "x",
    "ο": "o", "π": "p", "ρ": "p", "σ": "s", "ς": "s", "τ": "t", "υ": "u",
    "φ": "f", "χ": "x", "ψ": "w", "ω": "w", "Α": "A", "Β": "B", "Γ": "G",
    "Δ": "D", "Ε": "E", "Ζ": "Z", "Η": "N", "Θ": "O", "Ι": "I", "Κ": "K",
    "Λ": "L", "Μ": "U", "Ν": "V", "Ξ": "X", "Ο": "O", "Π": "P", "Ρ": "P",
    "Σ": "S", "Τ": "T", "Υ": "U", "Φ": "F", "Χ": "X", "Ψ": "W", "Ω": "W",
})
SUBSCRIPT_FOLD = str.maketrans("₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎", "0123456789+-=()")
SUPERSCRIPT_FOLD = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾", "0123456789+-=()")


# --------------------------------------------------------------------------- text

def norm(text: str) -> str:
    """Comparison-only normalisation; never used as the rendered text."""
    s = unicodedata.normalize("NFKC", text or "")
    s = s.translate(SUBSCRIPT_FOLD).translate(SUPERSCRIPT_FOLD).translate(GREEK_FOLD)
    s = s.replace("−", "-").replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", "", s).lower()


def has_cjk(text: str) -> bool:
    return bool(CJK_RE.search(text or ""))


def has_latin(text: str) -> bool:
    return bool(re.search(r"[A-Za-z]", text or ""))


def lang_profile(text: str) -> str:
    cjk, latin = has_cjk(text), has_latin(text)
    if cjk and latin:
        return "mixed"
    if cjk:
        return "zh"
    if latin:
        return "en"
    return "formula"


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return ""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# --------------------------------------------------------------------------- fonts

KNOWN_FONT_FILES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/arphic/uming.ttc",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/System/Library/Fonts/Supplemental/Songti.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
]


def _fc_match(name: str):
    if not shutil.which("fc-match"):
        return None
    try:
        out = subprocess.run(
            ["fc-match", "-f", "%{file}|%{index}|%{family}\n", name],
            capture_output=True, text=True, timeout=20,
        ).stdout.strip()
    except Exception:
        return None
    if not out:
        return None
    bits = out.split("|")
    path = bits[0]
    index = int(bits[1]) if len(bits) > 1 and bits[1].isdigit() else 0
    return {"path": path, "index": index, "family": bits[2] if len(bits) > 2 else name}


def _fc_list_fonts():
    if not shutil.which("fc-list"):
        return []
    try:
        out = subprocess.run(["fc-list", "-f", "%{file}|%{index}|%{family}\n"],
                             capture_output=True, text=True, timeout=30).stdout
    except Exception:
        return []
    found = []
    for line in out.splitlines():
        bits = line.split("|")
        if not bits or not bits[0]:
            continue
        index = int(bits[1]) if len(bits) > 1 and bits[1].isdigit() else 0
        found.append({"path": bits[0], "index": index, "family": bits[2] if len(bits) > 2 else ""})
    return found


@lru_cache(maxsize=1)
def font_catalog():
    seen, out = set(), []
    for item in _fc_list_fonts():
        key = (item["path"], item["index"])
        if key not in seen and Path(item["path"]).is_file():
            seen.add(key)
            out.append(item)
    for path in KNOWN_FONT_FILES:
        if Path(path).is_file() and (path, 0) not in seen:
            seen.add((path, 0))
            out.append({"path": path, "index": 0, "family": Path(path).stem})
    return out


@lru_cache(maxsize=256)
def cmap_for(path: str, index: int = 0):
    if TTFont is None:
        return None
    try:
        with TTFont(path, fontNumber=index, lazy=True) as tt:
            return frozenset(code for code, glyph in (tt.getBestCmap() or {}).items()
                             if glyph != ".notdef")
    except Exception:
        return None


def _covers(text: str, font):
    cmap = cmap_for(font["path"], font.get("index", 0))
    if cmap is None:
        return None
    return all(ord(ch) in cmap for ch in text if ch not in "\n\r\t")


def _rules_names(rules):
    names = []
    def walk(obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                k = str(key).lower()
                if any(t in k for t in ("font", "family", "typeface", "face", "cjk", "latin")):
                    if isinstance(value, str):
                        names.append(value)
                    elif isinstance(value, (list, tuple)):
                        names.extend(str(v) for v in value)
                    elif isinstance(value, dict):
                        walk(value)
        elif isinstance(obj, list):
            for value in obj:
                walk(value)
    walk(rules)
    # values that are generic style words are useful hints, not font file names
    return [n for n in names if n and len(n) <= 80]


def _ordered_candidates(text: str, style: str, rules, bold: bool):
    want_cjk = has_cjk(text)
    names = _rules_names(rules)
    explicit = []
    for name in names:
        hit = _fc_match(name)
        if hit:
            explicit.append(hit)
    known = []
    for path in KNOWN_FONT_FILES:
        if Path(path).is_file():
            known.append({"path": path, "index": 0, "family": Path(path).stem})
    all_fonts = explicit + known + font_catalog()

    def score(font):
        family = (font.get("family") or "").lower()
        path = font["path"].lower()
        s = 0
        if want_cjk:
            if any(t in family or t in path for t in ("cjk", "heiti", "songti", "ming", "wqy", "uming", "ukai")):
                s -= 60
            if "arial unicode" in path:
                s -= 45
        else:
            if any(t in family or t in path for t in ("arial", "liberation sans", "dejavu sans", "helvetica")):
                s -= 30
        if style == "serif":
            if any(t in family or t in path for t in ("serif", "song", "times", "uming")):
                s -= 25
        else:
            if any(t in family or t in path for t in ("sans", "arial", "heiti", "helvetica")):
                s -= 20
        if bold:
            if any(t in family or t in path for t in ("bold", "heavy", "demi", "medium")):
                s -= 8
        else:
            if any(t in family or t in path for t in ("bold", "heavy")):
                s += 8
        return s

    seen, ordered = set(), []
    for font in sorted(all_fonts, key=score):
        key = (font["path"], font.get("index", 0))
        if key not in seen:
            seen.add(key)
            ordered.append(font)
    return ordered


@lru_cache(maxsize=512)
def choose_font(text: str, style: str = "sans", rules_json: str = "{}", bold: bool = False):
    import json as _json
    rules = _json.loads(rules_json or "{}")
    ordered = _ordered_candidates(text, style, rules, bold)
    checked = []
    for font in ordered:
        coverage = _covers(text, font)
        checked.append((font, coverage))
        if coverage is True:
            return font
    # Without fontTools we cannot prove coverage; return the best-ranked existing
    # candidate and let verify report coverage_checked=false.
    if TTFont is None and ordered:
        return ordered[0]
    # choose the candidate with the smallest missing set
    best, best_missing = None, None
    for font, coverage in checked[:80]:
        cmap = cmap_for(font["path"], font.get("index", 0))
        if cmap is None:
            continue
        missing = {ord(ch) for ch in text if ch not in "\n\r\t" and ord(ch) not in cmap}
        if best is None or len(missing) < len(best_missing):
            best, best_missing = font, missing
    if best is not None:
        return best
    raise SystemExit("no usable font found for: %r" % text)


@lru_cache(maxsize=1024)
def load_font(path: str, size: int, index: int = 0):
    return ImageFont.truetype(path, size=size, index=index)


def font_for_text(text: str, style: str, rules: dict, size: int, bold: bool = False):
    rules_json = json.dumps(rules, ensure_ascii=False, sort_keys=True)
    info = choose_font(text, style, rules_json, bold)
    return load_font(info["path"], int(round(size)), info.get("index", 0)), info


def glyph_coverage(text: str, info: dict):
    if TTFont is None:
        return None
    cmap = cmap_for(info["path"], info.get("index", 0))
    if cmap is None:
        return None
    return all(ord(ch) in cmap for ch in text if ch not in "\n\r\t")


# --------------------------------------------------------------------------- image helpers

def open_rgb(path: Path) -> Image.Image:
    with Image.open(path) as im:
        if getattr(im, "n_frames", 1) != 1:
            raise SystemExit("multi-frame images are not supported: %s" % path)
        return im.convert("RGB")


def interp_background(arr, box, mode="auto"):
    x0, y0, x1, y1 = box
    H, W = arr.shape[:2]
    top = arr[max(0, y0 - 3):y0, x0:x1].mean(axis=0) if y0 > 0 else arr[y0, x0:x1]
    bot = arr[y1:min(H, y1 + 3), x0:x1].mean(axis=0) if y1 < H else arr[y1 - 1, x0:x1]
    lef = arr[y0:y1, max(0, x0 - 3):x0].mean(axis=1) if x0 > 0 else arr[y0:y1, x0]
    rig = arr[y0:y1, x1:min(W, x1 + 3)].mean(axis=1) if x1 < W else arr[y0:y1, x1 - 1]
    h, w = y1 - y0, x1 - x0
    tv = np.linspace(0, 1, h)[:, None, None]
    th = np.linspace(0, 1, w)[None, :, None]
    vert = top[None] * (1 - tv) + bot[None] * tv
    horz = lef[:, None] * (1 - th) + rig[:, None] * th
    if mode == "vertical":
        return vert, "vertical"
    if mode == "horizontal":
        return horz, "horizontal"
    def rough(v):
        return float(np.abs(np.diff(v, n=2, axis=0)).max(axis=-1).mean()) if len(v) > 2 else 0.0
    rv = rough(top) + rough(bot)
    rh = rough(lef) + rough(rig)
    thr = 30
    if rv <= rh:
        bg, name = vert.copy(), "vertical"
        dl = np.abs(lef - vert[:, 0]).max(axis=1) > thr
        dr = np.abs(rig - vert[:, -1]).max(axis=1) > thr
        same = np.abs(lef - rig).max(axis=1) < thr
        rows = dl & dr & same
        if rows.any():
            bg[rows] = horz[rows]
            name += "+row-continuation"
    else:
        bg, name = horz.copy(), "horizontal"
        dt = np.abs(top - horz[0]).max(axis=1) > thr
        db = np.abs(bot - horz[-1]).max(axis=1) > thr
        same = np.abs(top - bot).max(axis=1) < thr
        cols = dt & db & same
        if cols.any():
            bg[:, cols] = vert[:, cols]
            name += "+column-continuation"
    return bg, name


def ink_mask(region, bg, thr=40):
    return np.abs(region.astype(float) - bg).max(axis=2) > thr


def dilate(mask, radius=2):
    out = mask.copy()
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            if dx or dy:
                out |= np.roll(np.roll(mask, dy, 0), dx, 1)
    return out


def bbox_of(mask):
    ys, xs = np.nonzero(mask)
    if not len(xs):
        return None
    return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]


def free_span(arr, box, thr=50):
    x0, y0, x1, y1 = box
    H, W = arr.shape[:2]
    rows = [max(0, min(H - 1, r)) for r in
            ((y0 + y1) // 2, y0 + (y1 - y0) // 4, y1 - (y1 - y0) // 4)]
    lefts, rights = [], []
    for row in rows:
        ref = arr[row, max(0, x0 - 3)]
        x = x0 - 1
        while x > 0 and np.abs(arr[row, x] - ref).max() < thr:
            ref = 0.9 * ref + 0.1 * arr[row, x]
            x -= 1
        lefts.append(x)
        ref = arr[row, min(W - 1, x1 + 2)]
        x = x1
        while x < W - 1 and np.abs(arr[row, x] - ref).max() < thr:
            ref = 0.9 * ref + 0.1 * arr[row, x]
            x += 1
        rights.append(x)
    return max(lefts), min(rights)


def free_span_vertical(arr, box, thr=50):
    x0, y0, x1, y1 = box
    H, W = arr.shape[:2]
    cols = [max(0, min(W - 1, c)) for c in
            ((x0 + x1) // 2, x0 + (x1 - x0) // 4, x1 - (x1 - x0) // 4)]
    tops, bots = [], []
    for col in cols:
        ref = arr[max(0, y0 - 3), col]
        y = y0 - 1
        while y > 0 and np.abs(arr[y, col] - ref).max() < thr:
            ref = 0.9 * ref + 0.1 * arr[y, col]
            y -= 1
        tops.append(y)
        ref = arr[min(H - 1, y1 + 2), col]
        y = y1
        while y < H - 1 and np.abs(arr[y, col] - ref).max() < thr:
            ref = 0.9 * ref + 0.1 * arr[y, col]
            y += 1
        bots.append(y)
    return max(tops), min(bots)


# --------------------------------------------------------------------------- OCR

def _tesseract_langs():
    try:
        out = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True,
                             timeout=20).stdout
    except Exception:
        return "eng"
    return "chi_sim+eng" if "chi_sim" in out.split() else "eng"


def tesseract_lines(img: Image.Image, lang=None, psm=11, scale=2):
    if not shutil.which("tesseract"):
        return None
    lang = lang or _tesseract_langs()
    tmp = Path(tempfile.gettempdir()) / ("g04_ledger_ocr_%d.png" % os.getpid())
    gray = img.convert("L")
    if scale != 1:
        gray = gray.resize((gray.width * scale, gray.height * scale), Image.LANCZOS)
    gray.save(tmp)
    try:
        tsv = subprocess.run(
            ["tesseract", str(tmp), "-", "-l", lang, "--psm", str(psm),
             "-c", "tessedit_create_tsv=1"],
            capture_output=True, text=True, timeout=300,
        ).stdout
    finally:
        tmp.unlink(missing_ok=True)
    lines = {}
    for row in tsv.splitlines()[1:]:
        cols = row.split("\t")
        if len(cols) < 12 or not cols[11].strip():
            continue
        try:
            conf = float(cols[10])
        except Exception:
            continue
        if conf < 0:
            continue
        key = (cols[2], cols[3], cols[4])
        x, y, w, h = (int(int(v) / scale) for v in cols[6:10])
        line = lines.setdefault(key, {"words": []})
        line["words"].append({"text": cols[11], "box": [x, y, x + w, y + h], "conf": conf})
    out = []
    for line in lines.values():
        words = line["words"]
        text = ""
        for word in words:
            if text and not (has_cjk(text[-1]) and has_cjk(word["text"][0])):
                text += " "
            text += word["text"]
        out.append({
            "text": text,
            "box": [min(w["box"][0] for w in words), min(w["box"][1] for w in words),
                    max(w["box"][2] for w in words), max(w["box"][3] for w in words)],
            "conf": round(sum(w["conf"] for w in words) / len(words), 1),
            "words": words,
        })
    out.sort(key=lambda l: (l["box"][1] // 20, l["box"][0]))
    return out


def contained(inner, outer):
    ix = max(0, min(inner[2], outer[2]) - max(inner[0], outer[0]))
    iy = max(0, min(inner[3], outer[3]) - max(inner[1], outer[1]))
    area = max(1, (inner[2] - inner[0]) * (inner[3] - inner[1]))
    return ix * iy / area


def ocr_lines(img, cache: Path | None = None, full=True, lang=None):
    """OCR with full-page passes; overlapping tiles are added only when needed."""
    lang = lang or "eng"
    if cache and cache.is_file():
        try:
            cached = json.loads(cache.read_text())
            if cached.get("image_size") == list(img.size) and cached.get("lang") == lang:
                return cached["lines"]
        except Exception:
            pass
    if not shutil.which("tesseract"):
        return None
    passes = []
    # Full-page passes at native and 2x scale.  Small isolated labels disappear
    # in the 2x pass on some figures, while dense labels need 2x; keep both.
    for scale in (1, 2):
        for psm in (11, 3):
            for line in tesseract_lines(img, lang=lang, psm=psm, scale=scale) or []:
                passes.append(line)
    H, W = img.size[1], img.size[0]
    tile_w, tile_h = min(W, 1000), min(H, 900)
    # Tiles recover short isolated labels that a full-page pass can skip.
    for y in range(0, max(1, H - tile_h // 3), max(1, tile_h * 2 // 3)):
        for x in range(0, max(1, W - tile_w // 3), max(1, tile_w * 2 // 3)):
            tile = img.crop((x, y, min(W, x + tile_w), min(H, y + tile_h)))
            for line in tesseract_lines(tile, lang=lang, psm=11, scale=1) or []:
                line["box"] = [line["box"][0] + x, line["box"][1] + y,
                               line["box"][2] + x, line["box"][3] + y]
                for word in line["words"]:
                    word["box"] = [word["box"][0] + x, word["box"][1] + y,
                                   word["box"][2] + x, word["box"][3] + y]
                passes.append(line)
    passes = [l for l in passes if l["conf"] >= 30 and re.search(r"\w", l["text"])]
    passes.sort(key=lambda l: -l["conf"])
    kept = []
    for line in passes:
        duplicate = False
        for other in kept:
            if contained(line["box"], other["box"]) > 0.5 or contained(other["box"], line["box"]) > 0.5:
                a = max(1, (line["box"][2] - line["box"][0]) * (line["box"][3] - line["box"][1]))
                b = max(1, (other["box"][2] - other["box"][0]) * (other["box"][3] - other["box"][1]))
                ratio = max(a, b) / min(a, b)
                # identical-scale duplicates of one label; a large merged line that
                # contains a small label is kept for now and disambiguated later.
                if ratio <= 1.8:
                    duplicate = True
                    break
        if not duplicate:
            kept.append(line)
    kept.sort(key=lambda l: (l["box"][1] // 20, l["box"][0]))
    if cache:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"image_size": list(img.size), "lang": lang, "lines": kept},
                                    ensure_ascii=False))
    return kept


def split_segments(lines):
    """Split a merged OCR line at large horizontal gaps and trim symbol-only ends.

    Tesseract often returns a whole flow-chart row as one line, including box
    borders and arrow glyphs.  Translating that as one string would move the
    borders and lose the label boundaries.  Word geometry restores the labels.
    """
    segments = []
    for line in lines:
        words = line.get("words") or []
        if not words:
            segments.append(line)
            continue
        heights = sorted(max(1, w["box"][3] - w["box"][1]) for w in words)
        med_h = heights[len(heights) // 2]
        gap_limit = max(18.0, 0.95 * med_h)
        groups = [[words[0]]]
        for prev, word in zip(words, words[1:]):
            gap = word["box"][0] - prev["box"][2]
            if gap > gap_limit:
                groups.append([word])
            else:
                groups[-1].append(word)
        for group in groups:
            # trim leading/trailing tokens that have no letter or digit (box edges, arrows)
            def alnumish(w):
                return bool(re.search(r"[A-Za-z0-9\u3400-\u9fff]", w["text"]))
            while group and not alnumish(group[0]):
                group = group[1:]
            while group and not alnumish(group[-1]):
                group = group[:-1]
            if not group:
                continue
            if not any(bool(re.search(r"[A-Za-z0-9\u3400-\u9fff]", w["text"])) for w in group):
                continue
            text = ""
            for word in group:
                if text and not (has_cjk(text[-1]) and has_cjk(word["text"][0])):
                    text += " "
                text += word["text"]
            segments.append({
                "text": text,
                "box": [min(w["box"][0] for w in group), min(w["box"][1] for w in group),
                        max(w["box"][2] for w in group), max(w["box"][3] for w in group)],
                "conf": round(sum(w["conf"] for w in group) / len(group), 1),
                "words": group,
                "from_line": line.get("text"),
            })
    segments.sort(key=lambda l: (l["box"][1] // 20, l["box"][0]))
    return dedupe_segments(segments)


def dedupe_segments(segments):
    """Choose atomic labels: drop merged rows, fragments and low-confidence OCR noise."""
    def area(box):
        return max(1, (box[2] - box[0]) * (box[3] - box[1]))
    segments = [s for s in segments if len(norm(s.get("text", ""))) >= 2]
    # A line that contains two or more other labels is a merged flow-chart row.
    drop = set()
    for i, seg in enumerate(segments):
        inside = 0
        for j, other in enumerate(segments):
            if i == j:
                continue
            if area(other["box"]) < 0.8 * area(seg["box"]) and \
                    contained(other["box"], seg["box"]) > 0.6:
                inside += 1
        if inside >= 2:
            drop.add(i)
    remaining = [s for i, s in enumerate(segments) if i not in drop]
    # Prefer confident, complete labels over overlapping fragments.
    def score(seg):
        return float(seg.get("conf", 0)) + 0.8 * len(norm(seg.get("text", "")))
    kept = []
    for seg in sorted(remaining, key=score, reverse=True):
        overlap = False
        for other in kept:
            inter_w = max(0, min(seg["box"][2], other["box"][2]) - max(seg["box"][0], other["box"][0]))
            inter_h = max(0, min(seg["box"][3], other["box"][3]) - max(seg["box"][1], other["box"][1]))
            inter = inter_w * inter_h
            if inter / max(1, min(area(seg["box"]), area(other["box"]))) > 0.35:
                overlap = True
                break
        if not overlap:
            kept.append(seg)
    kept.sort(key=lambda l: (l["box"][1] // 20, l["box"][0]))
    return kept


def find_hits(lines, target, min_ratio=0.62):
    t = norm(target)
    hits = []
    for line in lines:
        words = line["words"]
        for i in range(len(words)):
            acc = ""
            for j in range(i, len(words)):
                acc += norm(words[j]["text"])
                ratio = difflib.SequenceMatcher(None, acc, t).ratio()
                if ratio >= min_ratio and len(acc) >= len(t) * 0.55:
                    hits.append({
                        "ocr": " ".join(w["text"] for w in words[i:j + 1]),
                        "ratio": round(ratio, 2),
                        "box": [min(w["box"][0] for w in words[i:j + 1]),
                                min(w["box"][1] for w in words[i:j + 1]),
                                max(w["box"][2] for w in words[i:j + 1]),
                                max(w["box"][3] for w in words[i:j + 1])],
                        "line": line["text"],
                        "words": words[i:j + 1],
                    })
                if len(acc) > len(t) * 1.8:
                    break
    hits.sort(key=lambda h: -h["ratio"])
    kept = []
    for hit in hits:
        b = hit["box"]
        if not any(not (b[2] < k["box"][0] or k["box"][2] < b[0] or
                        b[3] < k["box"][1] or k["box"][3] < b[1]) for k in kept):
            kept.append(hit)
    return kept


def group_blocks(lines):
    """Merge OCR lines that sit inside one label box (stacked, centre aligned)."""
    blocks = []
    for line in sorted(lines, key=lambda l: (l["box"][1], l["box"][0])):
        x0, y0, x1, y1 = line["box"]
        h = max(1, y1 - y0)
        cx = (x0 + x1) / 2
        for block in blocks:
            bx0, by0, bx1, by1 = block["box"]
            last = block["lines"][-1]["box"]
            if (0 <= y0 - last[3] < 0.9 * h and
                    abs(cx - (bx0 + bx1) / 2) < 0.25 * max(bx1 - bx0, x1 - x0) and
                    abs(h - (last[3] - last[1])) < 0.35 * h):
                block["lines"].append(line)
                block["box"] = [min(bx0, x0), min(by0, y0), max(bx1, x1), max(by1, y1)]
                break
        else:
            blocks.append({"lines": [line], "box": list(line["box"])})
    for block in blocks:
        block["text"] = " ".join(l["text"] for l in block["lines"])
    blocks.sort(key=lambda b: (b["box"][1] // 20, b["box"][0]))
    return blocks


def token_box(arr, word_box, word, token):
    """Approximate the token's sub-box inside an OCR word box."""
    x0, y0, x1, y1 = word_box
    idx = word.lower().find(token.lower())
    if idx < 0:
        return list(word_box)
    try:
        info = choose_font(word, "sans", "{}", False)
        probe = load_font(info["path"], 40, info.get("index", 0))
        total = max(1.0, probe.getlength(word))
        a = x0 + (x1 - x0) * probe.getlength(word[:idx]) / total
        b = x0 + (x1 - x0) * probe.getlength(word[:idx + len(token)]) / total
    except Exception:
        a = x0 + (x1 - x0) * idx / max(1, len(word))
        b = x0 + (x1 - x0) * (idx + len(token)) / max(1, len(word))
    # snap to empty ink columns so that a token is not cut at a stroke
    try:
        region = arr[y0:y1, x0:x1]
        bg, _ = interp_background(arr, word_box, "auto")
        ink = ink_mask(region, bg).sum(axis=0)
        gaps = [x0 + k for k, v in enumerate(ink) if v == 0]
        def snap(value, default):
            near = [g for g in gaps if abs(g - value) <= 8]
            return min(near, key=lambda g: abs(g - value)) if near else default
        a = x0 if idx == 0 else snap(a, int(a))
        b = x1 if idx + len(token) >= len(word) else snap(b, int(b))
    except Exception:
        pass
    return [int(a), y0, int(b), y1]


# --------------------------------------------------------------------------- source files

def load_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def find_input(input_dir: Path, *names):
    for name in names:
        for candidate in (input_dir / name, input_dir / "input" / name):
            if candidate.is_file():
                return candidate
    return None


def output_contract(case: dict):
    return case.get("output_contract") or case.get("outputContract") or {}


def contract_paths(case: dict):
    out = {}
    for key, spec in output_contract(case).items():
        if isinstance(spec, dict):
            out[key] = spec.get("value", key)
        else:
            out[key] = spec
    return out


# --------------------------------------------------------------------------- v2: layout and preservation

PLAN_SCHEMA = "label-render-preserve/1"
CHECK_SCHEMA = "label-render-preserve/labels-check/1"


def padded_box(box, pad, size):
    return [max(0, int(box[0]) - pad), max(0, int(box[1]) - pad),
            min(int(size[0]), int(box[2]) + pad), min(int(size[1]), int(box[3]) + pad)]


def resolve_rel(value, base: Path):
    p = Path(value)
    return p if p.is_absolute() else (base / p).resolve()


def load_json_file(path: Path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def normalize_line(line):
    if isinstance(line, dict):
        return {"text": str(line.get("text", "")), "scale": float(line.get("scale", 1.0))}
    return {"text": str(line), "scale": 1.0}


# ---- mixed-script measurement: Latin runs and CJK runs use their own faces

def split_runs(text):
    runs, current, role = [], "", None
    for ch in text:
        new_role = "cjk" if has_cjk(ch) else "latin"
        if role is not None and new_role != role:
            runs.append((role, current))
            current = ""
        role = new_role
        current += ch
    if current:
        runs.append((role, current))
    return runs


def mixed_runs(text, style, rules, size, bold=False):
    """Return [(text, font, info, bbox, coverage)] for a line at one size."""
    rules_json = json.dumps(rules, ensure_ascii=False, sort_keys=True)
    out = []
    for role, chunk in split_runs(text):
        info = choose_font(chunk, style, rules_json, bold)
        font = load_font(info["path"], max(1, int(round(size))), info.get("index", 0))
        bb = font.getbbox(chunk, anchor="ls")
        out.append((chunk, font, info, bb, glyph_coverage(chunk, info)))
    return out


def measure_mixed(text, style, rules, size, bold=False):
    runs = mixed_runs(text, style, rules, size, bold)
    width = sum(run[1].getlength(run[0]) for run in runs)
    if not runs:
        return 0.0, 0.0, 0.0
    top = min(run[3][1] for run in runs)
    bottom = max(run[3][3] for run in runs)
    return float(width), float(top), float(bottom)


def draw_mixed(draw, x, baseline, text, style, rules, size, bold, color):
    cursor = x
    for chunk, font, _info, _bb, _coverage in mixed_runs(text, style, rules, size, bold):
        draw.text((cursor, baseline), chunk, font=font, fill=color, anchor="ls")
        cursor += font.getlength(chunk)


def fit_size_mixed(old_text, target_h, style, rules, bold=False):
    probe = 100.0
    _w, top, bottom = measure_mixed(old_text or "Ag", style, rules, probe, bold)
    h = max(1.0, bottom - top)
    return max(6.0, min(500.0, probe * target_h / h))


def protected_breaks(text, no_break):
    """Character indices inside a no-break phrase (never split there)."""
    blocked = set()
    for phrase in no_break or []:
        if not phrase:
            continue
        start = text.find(phrase)
        while start >= 0:
            blocked.update(range(start + 1, start + len(phrase)))
            start = text.find(phrase, start + 1)
    return blocked


def break_positions(text, no_break):
    blocked = protected_breaks(text, no_break)
    positions = []
    for i in range(1, len(text)):
        if i in blocked:
            continue
        if text[i].isspace() or text[i - 1].isspace():
            positions.append(i)
        elif has_cjk(text[i - 1]) and (has_cjk(text[i]) or text[i] in "（("):
            positions.append(i)
        elif text[i - 1] in "，。；：、,;:!?！？":
            positions.append(i)
    return positions


def split_lines_at(text, cuts, measure):
    parts, prev = [], 0
    for cut in cuts:
        parts.append(text[prev:cut].strip())
        prev = cut
    parts.append(text[prev:].strip())
    return [part for part in parts if part]


def balanced_split(text, k, measure, no_break):
    """Exactly k lines, minimising the widest line. Returns None if impossible."""
    if k <= 1:
        return [text.strip()]
    positions = break_positions(text, no_break)
    if len(positions) < k - 1:
        return None
    bounds = [0] + positions + [len(text)]
    n = len(bounds)
    # dp[line][end] = (max_width, previous_index)
    inf = float("inf")
    dp = [[None] * n for _ in range(k + 1)]
    for end in range(1, n):
        width = measure(text[bounds[0]:bounds[end]].strip())
        dp[1][end] = (width, 0)
    for line in range(2, k + 1):
        for end in range(line, n):
            best = None
            for prev in range(line - 1, end):
                if dp[line - 1][prev] is None:
                    continue
                width = measure(text[bounds[prev]:bounds[end]].strip())
                value = max(dp[line - 1][prev][0], width)
                if best is None or value < best[0]:
                    best = (value, prev)
            dp[line][end] = best
    if dp[k][n - 1] is None:
        return None
    cuts, end = [], n - 1
    for line in range(k, 1, -1):
        prev = dp[line][end][1]
        cuts.append(bounds[prev])
        end = prev
    cuts = sorted(cuts)
    parts = split_lines_at(text, cuts, measure)
    return parts if len(parts) == k else None


def wrap_or_split(text, size, slot_width, style, rules, bold, max_lines, target_lines,
                  explicit_lines, no_break):
    measure = lambda s: measure_mixed(s, style, rules, size, bold)[0]
    if explicit_lines:
        return explicit_lines
    if max_lines <= 1 and not target_lines:
        return [{"text": text, "scale": 1.0}]
    if target_lines and target_lines > 1:
        parts = balanced_split(text, target_lines, measure, no_break)
        if parts:
            return [{"text": part, "scale": 1.0} for part in parts]
    if measure(text) <= slot_width:
        return [{"text": text, "scale": 1.0}]
    for k in range(2, max(2, max_lines) + 1):
        parts = balanced_split(text, k, measure, no_break)
        if parts and max(measure(p) for p in parts) <= slot_width:
            return [{"text": part, "scale": 1.0} for part in parts]
        if k >= max_lines:
            break
    parts = balanced_split(text, max(2, max_lines), measure, no_break) if max_lines > 1 else None
    if parts:
        return [{"text": part, "scale": 1.0} for part in parts]
    return [{"text": text, "scale": 1.0}]


def line_block_metrics(lines, size, style, rules, bold, leading=1.22):
    metrics = []
    for line in lines:
        text, scale = line["text"], line.get("scale", 1.0)
        width, top, bottom = measure_mixed(text, style, rules, size * scale, bold)
        metrics.append({"text": text, "scale": scale, "width": width,
                        "top": top, "bottom": bottom,
                        "height": bottom - top, "size": size * scale})
    gap = size * leading
    tops = [m["top"] + i * gap for i, m in enumerate(metrics)]
    bottoms = [m["bottom"] + i * gap for i, m in enumerate(metrics)]
    total_height = max(bottoms) - min(tops) if metrics else 0.0
    return metrics, gap, min(tops), max(bottoms), total_height


def parse_min_font(plan):
    value = plan.get("min_font_size")
    if value is None:
        rules = plan.get("font_rules") or {}
        for key in ("min_font_size", "min_font_size_px", "minimum_font_size", "min_px"):
            if key in rules:
                value = rules[key]
                break
    try:
        return float(value) if value is not None else 8.0
    except Exception:
        return 8.0


def infer_lines(edit, plan, font_rules):
    if edit.get("lines"):
        return [normalize_line(line) for line in edit["lines"]]
    text = edit.get("text")
    if isinstance(text, str) and "\n" in text:
        return [{"text": part, "scale": 1.0} for part in text.splitlines() if part.strip()]
    zh, en = edit.get("zh"), edit.get("en")
    if isinstance(zh, str) and isinstance(en, str):
        order = str(font_rules.get("bilingual_order", "zh_then_en")).lower()
        pairs = [(zh, 1.0), (en, 0.86)]
        if order.startswith("en") or "en_then" in order or "en_first" in order:
            pairs = [(en, 1.0), (zh, 0.86)]
        return [{"text": t, "scale": s} for t, s in pairs if t]
    if isinstance(text, str) and text:
        return [{"text": text, "scale": 1.0}]
    return []


# ---- OCR skeleton and map resolution

def cmd_skeleton(args):
    image_path = Path(args.image)
    work = Path(args.plan).parent
    image = open_rgb(image_path)
    lines = ocr_lines(image, work / "ocr_lines.json", lang=args.lang)
    if lines is None:
        raise SystemExit("tesseract is unavailable; write plan.json manually (box coordinates are required)")
    segments = split_segments(lines)
    plan = {
        "schema": PLAN_SCHEMA,
        "source": str(image_path.resolve()),
        "output": str(Path(args.output).resolve()),
        "check": str(Path(args.check).resolve()),
        "case_id": load_json_file(Path(args.case)).get("case_id") if args.case and load_json_file(Path(args.case)) else None,
        "target_language": args.language,
        "style": args.style,
        "min_font_size": args.min_font_size,
        "font_rules": load_json_file(Path(args.font_rules), {}) if args.font_rules else {},
        "protect": [],
        "edits": [],
    }
    for index, segment in enumerate(segments, 1):
        plan["edits"].append({
            "id": "L%02d" % index,
            "action": "replace",
            "mode": "rewrite",
            "old_text": segment["text"],
            "text": None,
            "box": padded_box(segment["box"], 6, image.size),
            "align": "center",
            "max_lines": 2,
            "min_scale": 0.80,
            "slot": None,
            "lang": None,
            "ocr": {"text": segment["text"], "box": segment["box"], "conf": segment["conf"]},
            "notes": "Set text to the approved replacement; text=null keeps this label unchanged.",
        })
    save_json(Path(args.plan), plan)
    print(json.dumps({"plan": args.plan, "labels": len(plan["edits"]),
                      "labels_preview": [{"id": e["id"], "ocr": e["old_text"], "box": e["box"]}
                                         for e in plan["edits"]]},
                     ensure_ascii=False, indent=2))


def resolve_map(map_path: Path, plan_path: Path, style_override=None, lang_override=None):
    raw = load_json_file(map_path, None)
    if raw is None:
        raise SystemExit("cannot read map file: %s" % map_path)
    if isinstance(raw, dict):
        entries = raw.get("labels", raw.get("edits", []))
        meta = raw
    else:
        entries = raw
        meta = {}
    plan = load_json_file(plan_path, None)
    if plan is None:
        plan = {}
    plan.setdefault("schema", PLAN_SCHEMA)
    for key in ("source", "output", "check", "case_id", "target_language", "style",
                "min_font_size", "font_rules", "protect"):
        if key in meta:
            plan[key] = meta[key]
    plan.setdefault("source", meta.get("source", "/input/original.png"))
    plan.setdefault("output", "/app/work/figure.png")
    plan.setdefault("check", "/app/work/labels_check.json")
    plan.setdefault("target_language", meta.get("target_language", "preserve"))
    plan.setdefault("style", meta.get("style", "sans"))
    plan.setdefault("font_rules", meta.get("font_rules", {}))
    plan.setdefault("protect", meta.get("protect", []))
    if style_override:
        plan["style"] = style_override
    if lang_override:
        plan["target_language"] = lang_override
    plan["edits"] = []
    plan["unmatched"] = []
    source_path = resolve_rel(plan["source"], plan_path.parent)
    if not source_path.is_file():
        raise SystemExit("source image not found: %s" % source_path)
    image = open_rgb(source_path)
    plan["image_size"] = list(image.size)
    plan_work = plan_path.parent
    lines = None
    needs_ocr = any(not entry.get("box") for entry in entries)
    if needs_ocr:
        lines = ocr_lines(image, plan_work / "ocr_lines.json", lang=metadata_lang(meta))
        if lines is None:
            raise SystemExit("tesseract is unavailable and some map entries have no box")
    arr = np.asarray(image).astype(float)
    id_counter = 0

    def next_id():
        nonlocal id_counter
        id_counter += 1
        return "T%03d" % id_counter

    def append_edit(entry, old, new, box, mode, hit=None):
        eid = entry.get("id") or next_id()
        if any(existing.get("id") == eid for existing in plan["edits"]):
            eid = next_id()
        item = {
            "id": eid,
            "action": entry.get("action", "replace"),
            "mode": mode,
            "old_text": old,
            "source": str(map_path),
        }
        if entry.get("action") == "delete":
            item["action"] = "delete"
            item["text"] = ""
        else:
            if "lines" in entry:
                item["lines"] = [normalize_line(line) for line in entry["lines"]]
            elif "zh" in entry or "en" in entry:
                if "zh" in entry:
                    item["zh"] = entry["zh"]
                if "en" in entry:
                    item["en"] = entry["en"]
            elif "text" in entry or "new" in entry:
                item["text"] = entry.get("text", entry.get("new", ""))
        for key in ("slot", "align", "max_lines", "target_lines", "min_scale",
                    "style", "bold", "lang", "no_break", "leading", "background",
                    "size_px", "padding", "max_width", "center_x", "roi"):
            if key in entry:
                item[key] = entry[key]
        item["box"] = [max(0, int(box[0])), max(0, int(box[1])),
                       min(image.size[0], int(box[2])), min(image.size[1], int(box[3]))]
        if hit:
            item["ocr"] = {"text": hit.get("ocr"), "match_ratio": hit.get("ratio"),
                           "line": hit.get("line")}
        return item

    for entry in entries:
        action = entry.get("action", "replace")
        old = entry.get("old", entry.get("original_text", entry.get("old_text", "")))
        new = entry.get("new", entry.get("text", entry.get("new_text", "")))
        mode = entry.get("mode")
        if not mode:
            mode = "token" if action == "replace" and old and " " not in old and len(old) <= 24 else "rewrite"
        provided_box = entry.get("box")
        if provided_box:
            hits = [{"box": provided_box, "ocr": entry.get("old", old), "ratio": 1.0, "line": None}]
        else:
            target = old
            if not target and not action == "delete":
                plan["unmatched"].append({"entry": entry, "reason": "no old text and no box"})
                continue
            if mode == "token":
                hits = []
                for line in lines or []:
                    for word in line["words"]:
                        if norm(old) in norm(word["text"]):
                            tb = token_box(arr, word["box"], word["text"], old)
                            hits.append({"box": tb, "ocr": word["text"], "ratio": 1.0,
                                         "line": line["text"]})
                    # a single token may not be a word in OCR; fall back to phrase search
                if not hits:
                    hits = find_hits(lines or [], old, 0.55)
            else:
                hits = find_hits(lines or [], target, 0.55)
        if not hits:
            plan["unmatched"].append({"old": old, "new": new, "mode": mode,
                                      "reason": "OCR could not locate; add box from skeleton plan"})
            # keep a placeholder so the operator can fill the coordinates
            plan["edits"].append({
                "id": entry.get("id") or next_id(),
                "action": action, "mode": mode, "old_text": old,
                "text": new, "box": None, "source": str(map_path),
                "lang": entry.get("lang"), "slot": entry.get("slot"),
            })
            continue
        # token replacements may occur more than once; rewrites/deletions default to the best hit
        if entry.get("all", mode == "token"):
            use = hits
        else:
            use = hits[:1]
        for hit in use:
            box = hit["box"]
            if mode == "token":
                box = [box[0] - 2, box[1] - 6, box[2] + 2, box[3] + 6]
            else:
                box = padded_box(box, 6, image.size)
            item = append_edit(entry, old, new, box, mode, hit)
            item["extra"] = {"mode": mode}
            # token items never wrap; rewrites may wrap if requested.
            if mode == "token":
                item.setdefault("max_lines", 1)
                item.setdefault("align", "left")
                item.setdefault("max_width", "ink")
            else:
                item.setdefault("align", "center")
                item.setdefault("max_lines", 2)
            plan["edits"].append(item)
    save_json(plan_path, plan)
    print(json.dumps({"plan": str(plan_path), "edits": len(plan["edits"]),
                      "unmatched": plan["unmatched"]}, ensure_ascii=False, indent=2))


def metadata_lang(meta):
    if isinstance(meta, dict):
        if meta.get("ocr_lang"):
            return meta["ocr_lang"]
        source = str(meta.get("source", ""))
        target = str(meta.get("target_language", ""))
        if target in ("zh", "bilingual") or any(has_cjk(str(v)) for v in meta.values() if isinstance(v, str)):
            return "eng"
    return "eng"


# ---- layout engine

def cmd_render(args):
    plan_path = Path(args.plan)
    plan = load_json_file(plan_path, None)
    if plan is None:
        raise SystemExit("cannot read plan: %s" % plan_path)
    source = resolve_rel(plan["source"], plan_path.parent)
    original = open_rgb(source)
    if args.base:
        canvas = open_rgb(resolve_rel(args.base, plan_path.parent))
        if canvas.size != original.size:
            raise SystemExit("base candidate size differs from original")
    else:
        canvas = original.copy()
    src = np.asarray(original).astype(float)
    base = np.asarray(canvas).astype(float)
    out = base.copy()
    style = plan.get("style", "sans")
    rules = plan.get("font_rules") or {}
    min_px = parse_min_font(plan)
    fig_jobs, items, kept, problems = [], [], [], []
    for edit in plan.get("edits", []):
        eid = edit.get("id")
        action = edit.get("action", "replace")
        if action not in ("replace", "delete"):
            kept.append({"id": eid, "reason": "unknown_action_%s" % action})
            continue
        if action == "replace" and not (edit.get("text") or edit.get("lines") or
                                        (edit.get("zh") and edit.get("en"))):
            kept.append({"id": eid, "old_text": edit.get("old_text"), "reason": "text_null_kept"})
            continue
        if not edit.get("box"):
            problems.append({"id": eid, "problem": "no edit box"})
            continue
        x0, y0, x1, y1 = [int(v) for v in edit["box"]]
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(original.size[0], x1), min(original.size[1], y1)
        if x1 <= x0 or y1 <= y0:
            problems.append({"id": eid, "problem": "empty edit box"})
            continue
        old_region = src[y0:y1, x0:x1]
        work_region = base[y0:y1, x0:x1]
        # estimate the local background from the original for the ink mask
        bg_est, bg_mode = interp_background(src, [x0, y0, x1, y1], "auto")
        ink_all = ink_mask(old_region, bg_est, edit.get("ink_threshold", 40))
        if not ink_all.any():
            ink_all = ink_mask(old_region, bg_est, 15)
        ink, alpha, color = ink_all, None, edit.get("color", "auto")
        if ink_all.any():
            px = old_region[ink_all]
            dist = np.abs(px - bg_est[ink_all]).max(axis=1)
            tcol = np.median(px[dist >= np.quantile(dist, 0.75)], axis=0)
            vec = tcol[None, None, :] - bg_est
            n2 = np.maximum((vec ** 2).sum(axis=2), 1.0)
            dif = old_region - bg_est
            alpha = np.clip((dif * vec).sum(axis=2) / n2, 0, 1.2)
            resid = np.sqrt(np.maximum((dif ** 2).sum(axis=2) - alpha ** 2 * n2, 0))
            ink = ink_all & (alpha > 0.2) & (resid < max(35.0, 0.35 * float(np.sqrt(n2.mean()))))
            if not ink.any() or edit.get("erase") == "all":
                ink = ink_all
            if color == "auto":
                color = "#%02x%02x%02x" % tuple(int(v) for v in tcol)
        elif color == "auto":
            color = "#000000"
        ib = bbox_of(ink)
        # Reconstruct the background.  A clean-plate candidate can be supplied
        # as --base; otherwise use local interpolation from the image border.
        fill_kind = "auto"
        bg_fill, fill_kind = interp_background(base, [x0, y0, x1, y1], "auto")
        background = edit.get("background")
        if isinstance(background, dict):
            kind = background.get("kind")
            if kind == "solid":
                pixels = np.concatenate([fill_bg.reshape(-1, 3) for fill_bg in (bg_fill,)], axis=0)
                # sample the border ring of the base region
                border = np.concatenate([
                    base[max(0, y0 - 2):y0, x0:x1].reshape(-1, 3),
                    base[y1:min(original.size[1], y1 + 2), x0:x1].reshape(-1, 3),
                    base[y0:y1, max(0, x0 - 2):x0].reshape(-1, 3),
                    base[y0:y1, x1:min(original.size[0], x1 + 2)].reshape(-1, 3),
                ], axis=0)
                if len(border):
                    color_bg = np.median(border, axis=0)
                    bg_fill = np.ones_like(bg_fill) * color_bg
                    fill_kind = "solid"
            elif kind == "patch":
                patch_path = (plan_path.parent / background["path"]).resolve()
                patch = open_rgb(patch_path)
                context = background.get("context_box")
                if context and patch.size == (context[2] - context[0], context[3] - context[1]):
                    patch_arr = np.asarray(patch).astype(float)
                    px0, py0 = x0 - context[0], y0 - context[1]
                    bg_fill = patch_arr[py0:py0 + (y1 - y0), px0:px0 + (x1 - x0)]
                    fill_kind = "patch"
                else:
                    problems.append({"id": eid, "problem": "patch size/context mismatch"})
        mask = dilate(ink, 2) if not edit.get("erase_whole_box") else np.ones_like(ink)
        tile = out[y0:y1, x0:x1]
        tile[mask] = bg_fill[mask]
        out[y0:y1, x0:x1] = tile
        item = {"id": eid, "action": action, "old_text": edit.get("old_text", ""),
                "edit_box": [x0, y0, x1, y1], "background_fill": fill_kind,
                "language": edit.get("lang") or plan.get("target_language"),
                "source": edit.get("source")}
        if action == "delete":
            item["text"] = ""
            item["bbox"] = [x0 + ib[0], y0 + ib[1], x0 + ib[2], y0 + ib[3]] if ib else [x0, y0, x1, y1]
            item["old_ink_pixels"] = int(ink_all.sum())
            item["lines"] = []
            item["fit"] = True
            item["slot"] = None
            items.append(item)
            continue
        # Determine the lines to typeset.
        lines = infer_lines(edit, plan, rules)
        if not lines:
            problems.append({"id": eid, "problem": "replace with no renderable text"})
            continue
        slot = edit.get("slot")
        if not slot:
            left, right = free_span(src, [x0, y0, x1, y1])
            top, bottom = free_span_vertical(src, [x0, y0, x1, y1])
            slot = [left, top, right, bottom]
        slot = [max(0, int(v)) for v in slot]
        slot[2] = min(original.size[0], slot[2])
        slot[3] = min(original.size[1], slot[3])
        if slot[2] <= slot[0] or slot[3] <= slot[1]:
            slot = [x0, y0, x1, y1]
        old_h = float(ib[3] - ib[1]) if ib else max(8.0, (y1 - y0) * 0.5)
        old_text = edit.get("old_text") or "Ag"
        style_here = edit.get("style", style)
        bold = bool(edit.get("bold", False))
        original_size = float(edit.get("size_px") or fit_size_mixed(old_text, old_h, style_here, rules, bold))
        original_size = max(original_size, min_px)
        size = original_size
        floor_size = max(min_px, original_size * float(edit.get("min_scale", 0.80)))
        max_lines = int(edit.get("max_lines", 1 if edit.get("mode") == "token" else 2))
        target_lines = edit.get("target_lines")
        explicit_lines = [normalize_line(line) for line in edit["lines"]] if edit.get("lines") else None
        no_break = edit.get("no_break") or []
        fit = False
        final_lines = lines
        final_metrics = []
        for _ in range(9):
            final_lines = wrap_or_split(edit.get("text") or "", size, slot[2] - slot[0] - 2,
                                         style_here, rules, bold, max_lines,
                                         target_lines, explicit_lines, no_break)
            if explicit_lines:
                final_lines = explicit_lines
            final_metrics, gap, top_min, bottom_max, total_h = line_block_metrics(
                final_lines, size, style_here, rules, bold, float(edit.get("leading", 1.22)))
            max_w = max((m["width"] for m in final_metrics), default=0.0)
            fit = max_w <= (slot[2] - slot[0]) + 1 and total_h <= (slot[3] - slot[1]) + 1
            if fit:
                break
            scale = 1.0
            if max_w > slot[2] - slot[0]:
                scale = min(scale, (slot[2] - slot[0]) / max_w)
            if total_h > slot[3] - slot[1]:
                scale = min(scale, (slot[3] - slot[1]) / total_h)
            new_size = max(floor_size, size * max(0.75, scale))
            if new_size >= size - 0.05:
                size = floor_size
                break
            size = new_size
        # final geometry: centre on the old ink, then check the slot.
        final_lines = wrap_or_split(edit.get("text") or "", size, slot[2] - slot[0] - 2,
                                     style_here, rules, bold, max_lines,
                                     target_lines, explicit_lines, no_break)
        if explicit_lines:
            final_lines = explicit_lines
        final_metrics, gap, top_min, bottom_max, total_h = line_block_metrics(
            final_lines, size, style_here, rules, bold, float(edit.get("leading", 1.22)))
        max_w = max((m["width"] for m in final_metrics), default=0.0)
        fit = max_w <= (slot[2] - slot[0]) + 1 and total_h <= (slot[3] - slot[1]) + 1
        old_center_x = x0 + ((ib[0] + ib[2]) / 2 if ib else (x1 - x0) / 2)
        old_center_y = y0 + ((ib[1] + ib[3]) / 2 if ib else (y1 - y0) / 2)
        old_left = x0 + (ib[0] if ib else 0)
        old_right = x0 + (ib[2] if ib else (x1 - x0))
        align = edit.get("align", "center")
        first_baseline = old_center_y - (top_min + bottom_max) / 2
        placed = []
        for i, (line, metric) in enumerate(zip(final_lines, final_metrics)):
            text = line["text"]
            width, _t, _b = measure_mixed(text, style_here, rules, size * line.get("scale", 1.0), bold)
            if align == "left":
                xoff = old_left
            elif align == "right":
                xoff = old_right - width
            else:
                xoff = old_center_x - width / 2
            baseline = first_baseline + i * gap
            placed.append({"x": xoff, "baseline": baseline, "text": text, "width": width,
                           "top": baseline + metric["top"], "bottom": baseline + metric["bottom"],
                           "scale": line.get("scale", 1.0)})
        # If the centred block lands just outside the declared slot, move it
        # into the slot instead of shrinking or clipping it.  This matters for
        # titles near the top edge and for labels close to a box border.
        if placed:
            left_min = min(p["x"] for p in placed)
            right_max = max(p["x"] + p["width"] for p in placed)
            top_block = min(p["top"] for p in placed)
            bottom_block = max(p["bottom"] for p in placed)
            dx = 0.0
            if left_min < slot[0]:
                dx = slot[0] - left_min
            if right_max + dx > slot[2]:
                dx -= (right_max + dx - slot[2])
            dy = 0.0
            if top_block < slot[1]:
                dy = slot[1] - top_block
            if bottom_block + dy > slot[3]:
                dy -= (bottom_block + dy - slot[3])
            if right_max - left_min <= slot[2] - slot[0] + 1:
                for p in placed:
                    p["x"] += dx
                    p["top"] += dy
                    p["bottom"] += dy
                    p["baseline"] += dy
        line_items = []
        for p in placed:
            fig_jobs.append((p["x"], p["baseline"], p["text"], style_here, rules,
                             size * p["scale"], bold, color))
            run_info = []
            for chunk, _font, info, _bb, cov in mixed_runs(
                    p["text"], style_here, rules, size * p["scale"], bold):
                run_info.append({
                    "text": chunk,
                    "font_family": info.get("family") or Path(info["path"]).stem,
                    "font_file": info["path"],
                    "font_index": info.get("index", 0),
                    "glyph_coverage": cov,
                })
            line_items.append({
                "text": p["text"], "scale": p["scale"],
                "runs": run_info,
                "bbox": [int(p["x"]), int(p["top"]), int(p["x"] + p["width"]) + 1, int(p["bottom"]) + 1],
            })
        item.update({
            "text": edit.get("text", ""),
            "lines": line_items,
            "slot": slot,
            "size_px": round(size, 1),
            "min_size_px": round(size * min((m["scale"] for m in final_metrics), default=1.0), 1),
            "color": color,
            "style": style_here,
            "fit": fit,
            "wrapped": len(final_lines) > 1,
            "target_lines": target_lines,
        })
        item["bbox"] = [
            min((j["bbox"][0] for j in line_items), default=x0),
            min((j["bbox"][1] for j in line_items), default=y0),
            max((j["bbox"][2] for j in line_items), default=x1),
            max((j["bbox"][3] for j in line_items), default=y1),
        ]
        if ib:
            item["old_text_bbox"] = [x0 + ib[0], y0 + ib[1], x0 + ib[2], y0 + ib[3]]
        item["old_ink_pixels"] = int(ink_all.sum())
        items.append(item)
    # Draw after all backgrounds have been cleared.  Drawing inside the loop
    # would let a later deletion erase text drawn by an earlier edit.
    result = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(result)
    for xoff, baseline, text, style_here, rules, size, bold, color in fig_jobs:
        draw_mixed(draw, xoff, baseline, text, style_here, rules, size, bold, color)
    out_path = resolve_rel(args.output or plan["output"], plan_path.parent)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    result.save(out_path)
    check = {
        "schema": CHECK_SCHEMA,
        "case_id": plan.get("case_id"),
        "target_language": plan.get("target_language"),
        "case_type": "synthetic" if "SYNTH" in str(plan.get("case_id")) else "case",
        "image_size": list(result.size),
        "source_sha256": sha256(source),
        "edits": items,
        "kept": kept,
        "problems": problems,
        "protected_boxes": plan.get("protect", []),
        "min_font_size": min_px,
        "unmatched": plan.get("unmatched", []),
        "edit_method": "label_render_preserve_typeset",
        "warnings": [p.get("problem") for p in problems],
    }
    check_path = resolve_rel(args.check or plan["check"], plan_path.parent)
    save_json(check_path, check)
    print(json.dumps({"figure": str(out_path), "check": str(check_path),
                      "rendered": len(items), "kept": len(kept),
                      "problems": problems, "fit": {i["id"]: i.get("fit") for i in items}},
                     ensure_ascii=False, indent=2))


def tesseract_readback2(img, box):
    if not shutil.which("tesseract"):
        return None
    x0, y0, x1, y1 = box
    margin = 8
    crop = img.crop((max(0, x0 - margin), max(0, y0 - margin),
                     min(img.width, x1 + margin), min(img.height, y1 + margin)))
    if crop.width < 4 or crop.height < 4:
        return ""
    scale = 3 if crop.width < 500 else 2
    crop = crop.resize((crop.width * scale, crop.height * scale), Image.LANCZOS)
    tmp = Path(tempfile.gettempdir()) / ("g04_layout_read_%d.png" % os.getpid())
    crop.save(tmp)
    text = ""
    try:
        for psm in ("6", "7"):
            text = subprocess.run(
                ["tesseract", str(tmp), "-", "-l", _tesseract_langs(), "--psm", psm],
                capture_output=True, text=True, timeout=120,
            ).stdout.strip()
            if text:
                break
    finally:
        tmp.unlink(missing_ok=True)
    return text


def intersect(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def cmd_audit(args):
    plan_path = Path(args.plan)
    plan = load_json_file(plan_path, None)
    if plan is None:
        raise SystemExit("cannot read plan: %s" % plan_path)
    original = open_rgb(resolve_rel(plan["source"], plan_path.parent))
    figure_path = resolve_rel(args.figure or plan["output"], plan_path.parent)
    figure = open_rgb(figure_path)
    check_path = resolve_rel(args.check or plan["check"], plan_path.parent)
    check = load_json_file(check_path, None)
    if check is None:
        raise SystemExit("render first: %s" % check_path)
    src = np.asarray(original).astype(int)
    out = np.asarray(figure).astype(int)
    size_ok = list(figure.size) == list(original.size)
    changed = np.abs(src - out).max(axis=2) > 24
    allowed = np.zeros_like(changed)
    for edit in plan.get("edits", []):
        if edit.get("box"):
            x0, y0, x1, y1 = [int(v) for v in edit["box"]]
            allowed[max(0, y0):y1, max(0, x0):x1] = True
    for item in check.get("edits", []):
        if item.get("bbox"):
            x0, y0, x1, y1 = item["bbox"]
            allowed[max(0, y0 - 3):min(original.size[1], y1 + 3),
                    max(0, x0 - 3):min(original.size[0], x1 + 3)] = True
    outside = int((changed & ~allowed).sum()) if size_ok else None
    protect_boxes = [list(map(int, b)) for b in plan.get("protect", [])]
    protect_changed = {}
    for i, b in enumerate(protect_boxes):
        x0, y0, x1, y1 = b
        protect_changed[i] = int(changed[max(0, y0):y1, max(0, x0):x1].sum())
    # per-label geometry and residual old ink
    label_boxes = [item.get("bbox") for item in check.get("edits", []) if item.get("bbox")]
    for item in check.get("edits", []):
        verified = []
        bbox = item.get("bbox")
        if item.get("action") == "delete":
            item["fit"] = True
            item["language_ok"] = True
            item["glyph_coverage"] = True
            verified.append(True)
        else:
            if bbox and item.get("slot"):
                s = item["slot"]
                fits = bbox[0] >= s[0] - 1 and bbox[1] >= s[1] - 1 and \
                    bbox[2] <= s[2] + 1 and bbox[3] <= s[3] + 1
                item["fit"] = bool(item.get("fit")) and fits
            else:
                item["fit"] = bool(item.get("fit"))
            verified.append(item["fit"])
            # protect boxes and other labels
            if bbox:
                protect_overlap = [(i, int(intersect(bbox, b)))
                                   for i, b in enumerate(protect_boxes)
                                   if intersect(bbox, b) > 0]
                item["protect_overlap"] = protect_overlap
                verified.append(not protect_overlap)
                label_overlap = []
                for other in label_boxes:
                    if other is bbox or other == bbox:
                        continue
                    area = intersect(bbox, other)
                    if area > 12:
                        label_overlap.append({"other": other, "area": area})
                item["label_overlap"] = label_overlap
                verified.append(not label_overlap)
            # language
            lang = item.get("language") or plan.get("target_language") or "preserve"
            text = " ".join(line.get("text", "") for line in item.get("lines", [])) or item.get("text", "")
            if lang == "en":
                lang_ok = not has_cjk(text)
            elif lang == "zh":
                lang_ok = has_cjk(text)
            elif lang == "bilingual":
                lang_ok = has_cjk(text) and has_latin(text)
            else:
                lang_ok = True
            item["language_ok"] = bool(lang_ok)
            verified.append(lang_ok)
            # glyph coverage
            coverage = True
            for line in item.get("lines", []):
                for _chunk, _font, _info, _bb, cov in mixed_runs(
                        line.get("text", ""), item.get("style", plan.get("style", "sans")),
                        plan.get("font_rules") or {}, item.get("size_px", 12) * line.get("scale", 1.0)):
                    if cov is False:
                        coverage = False
            item["glyph_coverage"] = coverage
            verified.append(coverage)
            # minimum primary font size
            min_px = parse_min_font(plan)
            item["min_font_size_ok"] = item.get("size_px", 0) >= min_px - 0.5
            verified.append(item["min_font_size_ok"])
        # OCR readback is advisory
        if bbox:
            readback = tesseract_readback2(figure, bbox)
            want = " ".join(line.get("text", "") for line in item.get("lines", [])) or item.get("text", "")
            sim = round(difflib.SequenceMatcher(None, norm(readback or ""), norm(want)).ratio(), 3)
            item["ocr_readback"] = readback
            item["ocr_similarity"] = sim
        item["verified"] = bool(all(verified))
    # Residual old ink: an old-ink pixel that is unchanged and outside the new text box.
    # check["edits"] omits intentionally kept labels, so match by id, not by position.
    check_by_id = {item.get("id"): item for item in check.get("edits", [])}
    for edit in plan.get("edits", []):
        item = check_by_id.get(edit.get("id"))
        if item is None or not edit.get("box"):
            continue
        x0, y0, x1, y1 = [int(v) for v in edit["box"]]
        old_region = src[y0:y1, x0:x1].astype(float)
        bg, _ = interp_background(src.astype(float), [x0, y0, x1, y1], "auto")
        old_ink = ink_mask(old_region, bg)
        unchanged = np.abs(out[y0:y1, x0:x1] - src[y0:y1, x0:x1]).max(axis=2) <= 8
        residual = old_ink & unchanged
        if item.get("bbox"):
            bx0, by0, bx1, by1 = item["bbox"]
            local = np.zeros_like(old_ink)
            local[max(0, by0 - y0):min(y1 - y0, by1 - y0),
                  max(0, bx0 - x0):min(x1 - x0, bx1 - x0)] = True
            residual &= ~local
        item["old_ink_pixels"] = int(old_ink.sum())
        item["residual_old_ink_pixels"] = int(residual.sum())
        item["residual_old_ink_ratio"] = round(float(residual.sum()) / max(1, int(old_ink.sum())), 4)
        if item.get("verified"):
            # A small number of same-colour edge pixels can legitimately sit
            # under new glyphs; outside the new text box the ratio must be tiny.
            item["verified"] = bool(item.get("verified") and item["residual_old_ink_ratio"] <= 0.12)
    verified_count = sum(1 for item in check.get("edits", []) if item.get("verified"))
    total = len(check.get("edits", []))
    all_ok = bool(size_ok and outside == 0 and all(v == 0 for v in protect_changed.values())
                  and verified_count == total and not check.get("problems")
                  and not check.get("unmatched")
                  and not check.get("kept"))
    # kept OCR labels are allowed when the plan says they are intentionally unchanged
    if check.get("kept"):
        # only labels with reason text_null_kept are intentional; unknown actions are not
        all_ok = bool(size_ok and outside == 0 and all(v == 0 for v in protect_changed.values())
                      and verified_count == total and not check.get("problems")
                      and not check.get("unmatched")
                      and all(k.get("reason") == "text_null_kept" for k in check["kept"]))
    check["checks"] = {
        "size_unchanged": size_ok,
        "changed_pixels_outside_edits": outside,
        "changed_pixels_total": int(changed.sum()) if size_ok else None,
        "protected_boxes": protect_boxes,
        "protected_changed_pixels": protect_changed,
    }
    check["all_verified"] = all_ok
    check["verified_count"] = verified_count
    check["total_labels"] = total
    check["verification_summary"] = {
        "method": "exact Unicode render + slot/fit geometry + protect-box pixel audit + residual old-ink audit + OCR advisory",
        "ocr_note": "OCR is advisory; Greek letters and sub/superscripts are often misread by tesseract.",
    }
    save_json(check_path, check)
    if args.out:
        save_json(Path(args.out), {"checks": check["checks"], "verified": verified_count,
                                  "total": total, "all_verified": all_ok,
                                  "items": [{k: i.get(k) for k in (
                                      "id", "action", "fit", "language_ok", "glyph_coverage",
                                      "min_font_size_ok", "protect_overlap", "label_overlap",
                                      "residual_old_ink_ratio", "verified", "ocr_similarity")}
                                      for i in check.get("edits", [])]})
    print(json.dumps({"checks": check["checks"], "verified": "%d/%d" % (verified_count, total),
                      "all_verified": all_ok,
                      "items": [{k: i.get(k) for k in (
                          "id", "fit", "language_ok", "glyph_coverage", "protect_overlap",
                          "label_overlap", "residual_old_ink_ratio", "verified", "ocr_similarity")}
                          for i in check.get("edits", [])]},
                     ensure_ascii=False, indent=2))
    return check


def cmd_compose(args):
    plan_path = Path(args.plan)
    plan = load_json_file(plan_path, None)
    if plan is None:
        raise SystemExit("cannot read plan: %s" % plan_path)
    original = open_rgb(resolve_rel(plan["source"], plan_path.parent))
    candidate = open_rgb(resolve_rel(args.candidate, plan_path.parent))
    if candidate.size != original.size:
        raise SystemExit("candidate size differs from original")
    src = np.asarray(original).astype(np.uint8)
    cand = np.asarray(candidate).astype(np.uint8)
    out = src.copy()
    if args.mode == "full":
        out = cand.copy()
    else:
        for edit in plan.get("edits", []):
            box = edit.get("roi") or edit.get("box")
            if not box:
                continue
            x0, y0, x1, y1 = [int(v) for v in box]
            x0, y0 = max(0, x0), max(0, y0)
            x1, y1 = min(original.size[0], x1), min(original.size[1], y1)
            if x1 > x0 and y1 > y0:
                out[y0:y1, x0:x1] = cand[y0:y1, x0:x1]
    # Protected regions always come back from the original.
    for b in plan.get("protect", []):
        x0, y0, x1, y1 = [int(v) for v in b]
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(original.size[0], x1), min(original.size[1], y1)
        if x1 > x0 and y1 > y0:
            out[y0:y1, x0:x1] = src[y0:y1, x0:x1]
    result = Image.fromarray(out)
    dest = resolve_rel(args.out, plan_path.parent)
    dest.parent.mkdir(parents=True, exist_ok=True)
    result.save(dest)
    print(json.dumps({"composed": str(dest), "mode": args.mode,
                      "candidate": str(args.candidate), "size": list(result.size)},
                     ensure_ascii=False, indent=2))


def resolve_contract_value2(case, key, spec, work: Path, out_dir: Path):
    if not isinstance(spec, dict):
        return spec, None
    typ = spec.get("type")
    value = spec.get("value")
    if typ == "path":
        if not isinstance(value, str):
            return value, "%s has no path value" % key
        found = next((p for p in (work / value, work / Path(value).name, out_dir / value) if p.is_file()), None)
        return value, None if found else "missing file for %s: %s" % (key, value)
    if value is not None:
        return value, None
    return None, "contract field %s has no measured value" % key


def cmd_finish(args):
    case_path = Path(args.case)
    case = load_json_file(case_path, {}) or {}
    work = Path(args.plan).parent
    plan = load_json_file(Path(args.plan), {}) or {}
    check = load_json_file(work / "labels_check.json", {}) or {}
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in ("figure.png", "labels_check.json"):
        src = work / name
        if src.is_file():
            shutil.copy2(src, out_dir / name)
    missing = []
    res = {"case_id": case.get("case_id") or case.get("caseId") or plan.get("case_id")}
    for key, spec in output_contract(case).items():
        value, problem = resolve_contract_value2(case, key, spec, work, out_dir)
        res[key] = value
        if problem:
            missing.append(problem)
    for key, spec in output_contract(case).items():
        if isinstance(spec, dict) and spec.get("type") == "path":
            value = spec.get("value")
            if isinstance(value, str):
                found = next((p for p in (work / value, out_dir / value) if p.is_file()), None)
                if found and found.resolve() != (out_dir / value).resolve():
                    (out_dir / value).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(found, out_dir / value)
    all_ok = bool(check.get("all_verified"))
    res.update({
        "status": "success" if (all_ok and not missing) else "partial",
        "target_language": plan.get("target_language"),
        "edit_method": check.get("edit_method"),
        "all_verified": all_ok,
        "verified_labels": check.get("verified_count"),
        "total_labels": check.get("total_labels"),
        "missing": missing,
        "notes": [
            "figure.png and labels_check.json were generated by the plan-driven render/audit pipeline.",
            "Protected regions and non-target graphics are checked against the original pixels.",
        ],
    })
    (out_dir / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return res


# --------------------------------------------------------------------------- CLI

def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("skeleton")
    p.add_argument("image")
    p.add_argument("--plan", default="/app/work/skeleton_plan.json")
    p.add_argument("--output", default="/app/work/figure.png")
    p.add_argument("--check", default="/app/work/labels_check.json")
    p.add_argument("--case", default=None)
    p.add_argument("--font-rules", default=None)
    p.add_argument("--language", default="preserve")
    p.add_argument("--style", default="sans", choices=["sans", "serif"])
    p.add_argument("--lang", default="eng")
    p.add_argument("--min-font-size", type=float, default=8.0)

    p = sub.add_parser("resolve")
    p.add_argument("--map", required=True)
    p.add_argument("--plan", default="/app/work/plan.json")
    p.add_argument("--style", default=None, choices=["sans", "serif"])
    p.add_argument("--language", default=None)

    p = sub.add_parser("render")
    p.add_argument("--plan", default="/app/work/plan.json")
    p.add_argument("--base", default=None)
    p.add_argument("--output", default=None)
    p.add_argument("--check", default=None)

    p = sub.add_parser("audit")
    p.add_argument("--plan", default="/app/work/plan.json")
    p.add_argument("--figure", default=None)
    p.add_argument("--check", default=None)
    p.add_argument("--out", default=None)

    p = sub.add_parser("compose")
    p.add_argument("--plan", default="/app/work/plan.json")
    p.add_argument("--candidate", required=True)
    p.add_argument("--out", default="/app/work/base.png")
    p.add_argument("--mode", default="masked", choices=["masked", "full"])

    p = sub.add_parser("finish")
    p.add_argument("--case", default="/input/case.json")
    p.add_argument("--plan", default="/app/work/plan.json")
    p.add_argument("--output", default="/app/output")

    args = parser.parse_args()
    if args.cmd == "skeleton":
        cmd_skeleton(args)
    elif args.cmd == "resolve":
        resolve_map(Path(args.map), Path(args.plan), args.style, args.language)
    elif args.cmd == "render":
        cmd_render(args)
    elif args.cmd == "audit":
        cmd_audit(args)
    elif args.cmd == "compose":
        cmd_compose(args)
    elif args.cmd == "finish":
        cmd_finish(args)


if __name__ == "__main__":
    main()
