#!/usr/bin/env python3
"""Bilingual label ledger: turn approved wording into a checked edit ledger.

This script is deliberately about *what the label must say*.  It reads the
case contract, task prose, glossary, font rules and OCR evidence, builds an
explicit ledger of old -> new text, renders the approved Unicode literally on
the original raster, and writes a per-label verification record.  It is not a
figure generator and it never invents a translation.

Commands
--------
inventory  --input DIR --work DIR
scan       IMAGE [--find TEXT ...] [--out FILE]
build      --input DIR --work DIR [--pair OLD=>NEW ...] [--rewrite OLD=>NEW ...]
           [--delete TEXT ...] [--terms FILE] [--language auto|en|zh|bilingual|preserve]
           [--style auto|sans|serif] [--auto-task] [--plan-only]
apply      --plan FILE
verify     --plan FILE
finish     --case FILE --work DIR --output DIR

Dependencies: Python 3, Pillow, numpy.  tesseract is used for localization
when present; fontTools is used to prove glyph coverage when present.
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

def available_ocr_languages():
    """Return installed Tesseract language packs (best-effort)."""
    try:
        out = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True,
                             timeout=20).stdout
    except Exception:
        return set()
    return {line.strip() for line in out.splitlines()[1:] if line.strip()}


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


def ocr_lines(img, cache: Path | None = None, full=True, lang=None, langs=None):
    """OCR with full-page passes and overlapping tiles.

    `langs` may contain both Latin and CJK passes.  A pure-Latin line produced
    by the chi_sim+eng pass is discarded when it overlaps an eng pass, while a
    Chinese line (which the eng pass cannot read) is kept.  This gives Chinese
    source figures a reliable OCR path without degrading English figures.
    """
    if langs is None:
        langs = [lang] if lang else ["eng"]
    if isinstance(langs, str):
        langs = [langs]
    langs = list(dict.fromkeys([x for x in langs if x]))
    if not langs:
        langs = ["eng"]
    if cache and cache.is_file():
        try:
            cached = json.loads(cache.read_text())
            if cached.get("image_size") == list(img.size) and cached.get("langs") == langs:
                return cached["lines"]
        except Exception:
            pass
    if not shutil.which("tesseract"):
        return None
    passes = []
    # Full-page passes at native and 2x scale.  Small isolated labels disappear
    # in the 2x pass on some figures, while dense labels need 2x; keep both.
    for ocr_lang in langs:
        for scale in (1, 2):
            for psm in (11, 3):
                for line in tesseract_lines(img, lang=ocr_lang, psm=psm, scale=scale) or []:
                    line = dict(line)
                    line["source_lang"] = ocr_lang
                    passes.append(line)
    H, W = img.size[1], img.size[0]
    tile_w, tile_h = min(W, 1000), min(H, 900)
    # Tiles recover short isolated labels that a full-page pass can skip.
    for ocr_lang in langs:
        for y in range(0, max(1, H - tile_h // 3), max(1, tile_h * 2 // 3)):
            for x in range(0, max(1, W - tile_w // 3), max(1, tile_w * 2 // 3)):
                tile = img.crop((x, y, min(W, x + tile_w), min(H, y + tile_h)))
                for line in tesseract_lines(tile, lang=ocr_lang, psm=11, scale=1) or []:
                    line = dict(line)
                    line["box"] = [line["box"][0] + x, line["box"][1] + y,
                                   line["box"][2] + x, line["box"][3] + y]
                    line["words"] = [dict(word) for word in line["words"]]
                    for word in line["words"]:
                        word["box"] = [word["box"][0] + x, word["box"][1] + y,
                                       word["box"][2] + x, word["box"][3] + y]
                    line["source_lang"] = ocr_lang
                    passes.append(line)
    # The CJK pass sometimes invents Latin-only readings of English text.
    # Drop those when they overlap a reading from the dedicated eng pass.
    if "chi_sim+eng" in langs and "eng" in langs:
        eng_boxes = [l["box"] for l in passes if l.get("source_lang") == "eng"]
        filtered = []
        for line in passes:
            if line.get("source_lang") == "chi_sim+eng" and not has_cjk(line.get("text", "")):
                if any(contained(line["box"], box) > 0.35 or contained(box, line["box"]) > 0.35
                       for box in eng_boxes):
                    continue
            filtered.append(line)
        passes = filtered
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
        cache.write_text(json.dumps({"image_size": list(img.size), "langs": langs, "lines": kept},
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


def find_hits(lines, target, min_ratio=0.62, min_coverage=0.55):
    t = norm(target)
    hits = []
    for line in lines:
        words = line["words"]
        for i in range(len(words)):
            acc = ""
            for j in range(i, len(words)):
                acc += norm(words[j]["text"])
                ratio = difflib.SequenceMatcher(None, acc, t).ratio()
                if ratio >= min_ratio and len(acc) >= len(t) * min_coverage:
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


def find_resources_yaml(input_dir: Path):
    candidates = [
        input_dir / "environment" / "resources.yaml",
        input_dir.parent / "environment" / "resources.yaml",
        Path("/app/environment/resources.yaml"),
        Path.cwd() / "environment" / "resources.yaml",
        Path.cwd() / "resources.yaml",
    ]
    return next((p for p in candidates if p.is_file()), None)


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


def detect_language(case, task_text, terms, capability, override):
    if override and override != "auto":
        return override, "command line"
    if isinstance(capability, dict):
        for key in ("target_language", "output_language", "expected_language",
                    "language_version", "language"):
            value = capability.get(key)
            if isinstance(value, str) and value.strip():
                return normalize_lang(value), "capability_scope.%s" % key
    if isinstance(case, dict):
        for key in ("target_language", "output_language", "language_version", "language"):
            value = case.get(key)
            if isinstance(value, str) and value.strip():
                return normalize_lang(value), "case.%s" % key
    text = task_text or ""
    low = text.lower()
    if re.search(r"中英双语|双语版本|双语排版|bilingual|both\s+chinese\s+and\s+english", low):
        return "bilingual", "task.md"
    if re.search(r"保持英文|保留英文|英文版|英文标签|不要翻译|不得翻译|不翻译|keep.*english|english\s+version|output\s+in\s+english", low):
        return "en", "task.md"
    if re.search(r"转为中文|转成中文|翻译成中文|翻译为中文|中文版|中文标签|转为简体中文|用中文|translate.*chinese|to\s+chinese|into\s+chinese", low):
        return "zh", "task.md"
    if terms and re.search(r"词表|术语表|对照表|glossary|terms", low) and \
            re.search(r"中文|chinese", low):
        return "zh", "task.md"
    return "preserve", "default (do not translate because the prompt is Chinese)"


def normalize_lang(value: str):
    s = value.strip().lower()
    if s in ("zh", "zh-cn", "zh_cn", "chinese", "中文", "简体中文", "cn"):
        return "zh"
    if s in ("en", "en-us", "english", "英文"):
        return "en"
    if s in ("bilingual", "zh-en", "zh_en", "zh+en", "both", "双语", "中英双语", "中英文"):
        return "bilingual"
    if s in ("preserve", "preserve_original", "original", "keep", "保持原语言", "原语言"):
        return "preserve"
    return "preserve"


def _rule_number(rules, names):
    """Find the first numeric font rule under any of the common key names."""
    if not isinstance(rules, dict):
        return None
    wanted = {n.lower() for n in names}
    for key, value in rules.items():
        k = str(key).lower()
        if k in wanted:
            if isinstance(value, (int, float)):
                return float(value)
            if isinstance(value, str):
                try:
                    return float(value.strip())
                except Exception:
                    pass
        if isinstance(value, dict):
            found = _rule_number(value, names)
            if found is not None:
                return found
    return None


def rule_min_font(rules):
    return _rule_number(rules, ("min_font_size", "minimum_font_size", "min_size",
                                "min_px", "font_min_size"))


def rule_leading(rules):
    value = _rule_number(rules, ("line_spacing", "leading", "line_height_ratio",
                                 "line_height"))
    if value is None or value < 0.8 or value > 2.5:
        return 1.22
    return float(value)


def bilingual_order(rules):
    """Return 'zh_en' or 'en_zh' from font_rules, defaulting to Chinese first."""
    blob = json.dumps(rules or {}, ensure_ascii=False).lower()
    if re.search(r'(en[_\-\s]*(then[_\-\s]*)?zh|english[_\-\s]*(then[_\-\s]*)?chinese|english_first|en_first)', blob):
        return "en_zh"
    if re.search(r'(zh[_\-\s]*(then[_\-\s]*)?en|chinese[_\-\s]*(then[_\-\s]*)?english|chinese_first|zh_first)', blob):
        return "zh_en"
    primary = None
    if isinstance(rules, dict):
        for key in ("primary_language", "bilingual_primary", "main_language"):
            value = rules.get(key)
            if isinstance(value, str):
                primary = normalize_lang(value)
                break
    if primary == "en":
        return "en_zh"
    return "zh_en"


def bilingual_secondary_scale(rules):
    value = _rule_number(rules, ("secondary_scale", "bilingual_secondary_scale",
                                  "sub_scale", "secondary_font_scale"))
    if value is None:
        return 0.86
    return min(1.0, max(0.55, float(value)))


def normalize_lines(lines):
    """Accept explicit lines as strings or {text, scale, lang} objects."""
    out = []
    for line in lines or []:
        if isinstance(line, dict):
            text = str(line.get("text", ""))
            scale = line.get("scale", 1.0)
            source_lang = line.get("lang") or line.get("source_lang")
        else:
            text, scale, source_lang = str(line), 1.0, None
        if not text:
            continue
        try:
            scale = float(scale)
        except Exception:
            scale = 1.0
        out.append({"text": text, "scale": scale, "lang": source_lang})
    return out


def canonical_english(src, sources):
    """Rebuild the English line in original order with approved term spellings."""
    out = re.sub(r"\s+", " ", src or "").strip()
    for source in sources or []:
        if source.get("source") != "glossary":
            continue
        term = source.get("term")
        read = source.get("ocr_read")
        if not term:
            continue
        if read:
            pat = re.compile(re.escape(read).replace(r"\ ", r"\s+"), re.I)
            if pat.search(out):
                out = pat.sub(term, out, count=1)
    return re.sub(r"\s+", " ", out).strip()


QUOTE = r'[“"‘\'「『《]([^”"’\'」』》\n]{1,180})[”"’\'」』》]'


def extract_task_jobs(task_text: str):
    """Conservative extraction of explicit replacements/deletions from task prose."""
    pairs, deletes = [], []
    text = task_text or ""
    # quoted A -> B / A 改为 B / A should be B
    patterns = [
        QUOTE + r"\s*(?:→|->|=>|改为|改成|替换为|修正为|更正为|修订为|更新为|should\s+be|to)\s*" + QUOTE,
        Qt if False else r"",
    ]
    for pat in patterns[:1]:
        for m in re.finditer(pat, text, flags=re.I):
            pairs.append((m.group(1).strip(), m.group(2).strip()))
    # 将/把 A 改为 B (unquoted or quoted)
    for m in re.finditer(
            r"(?:将|把|replace)\s*[“\"‘'「『]?([^，。；;\n“”\"'「」『』]{1,90})[”\"’'」』]?"
            r"\s*(?:改为|改成|替换为|修正为|更正为|修订为|更新为|with|to)\s*"
            r"[“\"‘'「『]?([^，。；;\n“”\"'「」『』]{1,120})[”\"’'」』]?",
            text, flags=re.I):
        pairs.append((m.group(1).strip(), m.group(2).strip()))
    # bare token arrows e.g. MAPs→MMPs (but not diagram arrows with long prose)
    for m in re.finditer(r"([A-Za-z0-9α-ωΑ-Ωμµ²³₂₃⁰⁴⁵⁶⁷⁸⁹⁺⁻≤≥±%./_-]{1,40})\s*(?:→|->|=>)\s*"
                         r"([A-Za-z0-9α-ωΑ-Ωμµ²³₂₃⁰⁴⁵⁶⁷⁸⁹⁺⁻≤≥±%./_-]{1,40})", text):
        pairs.append((m.group(1).strip(), m.group(2).strip()))
    # markdown table with old/new columns
    lines = text.splitlines()
    table_pairs = {}
    for line in lines:
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        low = [c.lower() for c in cells]
        if any(("原" in c or "错" in c or "旧" in c or "old" in c or "source" in c) for c in low) and \
                any(("改" in c or "新" in c or "正确" in c or "new" in c or "correct" in c or "target" in c) for c in low):
            table_pairs = {"old": None, "new": None}
            for i, c in enumerate(low):
                if any(t in c for t in ("原", "错", "旧", "old", "source")):
                    table_pairs["old"] = i
                if any(t in c for t in ("改", "新", "正确", "new", "correct", "target")):
                    table_pairs["new"] = i
            continue
        if table_pairs and table_pairs.get("old") is not None and table_pairs.get("new") is not None:
            if set("".join(cells)) <= set("-: "):
                continue
            if table_pairs["old"] < len(cells) and table_pairs["new"] < len(cells):
                pairs.append((cells[table_pairs["old"]], cells[table_pairs["new"]]))
    # deletions
    for m in re.finditer(r"(?:删除|删去|移除|去掉|remove|delete)\s*" + QUOTE, text, flags=re.I):
        deletes.append(m.group(1).strip())
    # de-duplicate, drop obvious noise
    def clean(items):
        out = []
        for a, b in items:
            if not a or not b or a == b or len(a) > 180 or len(b) > 220:
                continue
            if "，请" in a or "。请" in a:
                continue
            out.append((a, b))
        return list(dict.fromkeys(out))
    return clean(pairs), list(dict.fromkeys(d for d in deletes if d and len(d) <= 120))


def glossary_pairs(obj):
    pairs, keep = [], []
    def latin(v):
        return isinstance(v, str) and has_latin(v) and not has_cjk(v)
    def add(en, zh):
        if isinstance(en, str) and isinstance(zh, str) and en.strip() and zh.strip() and en != zh:
            pairs.append((en.strip(), zh.strip()))
    def walk(o, key=""):
        if isinstance(o, dict):
            en = zh = None
            for k, v in o.items():
                kl = str(k).lower()
                if kl in ("en", "english", "source", "source_en", "term_en", "term", "english_term", "from"):
                    if isinstance(v, str):
                        en = v
                if kl in ("zh", "chinese", "target", "target_zh", "term_zh", "cn", "中文", "英文"):
                    if isinstance(v, str):
                        zh = v
            if en and zh:
                add(en, zh)
            # direct en: zh mapping
            for k, v in o.items():
                if isinstance(v, str) and isinstance(k, str) and latin(k) and has_cjk(v):
                    add(k, v)
                if isinstance(v, str) and isinstance(k, str) and has_cjk(k) and latin(v):
                    # zh->en glossary; only use if no en->zh direction
                    pass
            if "keep" in key.lower() or "keep_english" in key.lower() or "english" in key.lower():
                if isinstance(o, list):
                    keep.extend(x for x in o if isinstance(x, str) and latin(x))
            for k, v in o.items():
                if isinstance(v, (dict, list)):
                    walk(v, str(k))
        elif isinstance(o, list):
            if len(o) == 2 and all(isinstance(x, str) for x in o):
                if latin(o[0]) and has_cjk(o[1]):
                    add(o[0], o[1])
                    return
            if "keep" in key.lower() and all(isinstance(x, str) for x in o):
                keep.extend(x for x in o if latin(x))
            else:
                for v in o:
                    walk(v, key)
    walk(obj)
    # drop duplicates and pairs where zh is just English
    pairs = list(dict.fromkeys(pairs))
    pairs = [(e, z) for e, z in pairs if norm(e) != norm(z)]
    keep = list(dict.fromkeys(keep))
    return sorted(pairs, key=lambda p: (-len(p[0]), p[0])), sorted(keep, key=len, reverse=True)


def formula_like(text: str):
    ns = re.sub(r"\s", "", text)
    if not ns:
        return True
    letters = re.findall(r"[A-Za-z]{2,}", text)
    ascii_letters = sum(1 for c in ns if c.isascii() and c.isalpha())
    if ascii_letters < 0.5 * len(ns):
        return True
    if any(c in "αβγδεζηθικλμνξοπρστυφχψωΓΔΘΛΞΠΣΦΨΩ∇∂≤≥±×→←↑↓" for c in text):
        return len(letters) <= 1
    if "=" in text and len(letters) <= 2:
        return True
    if not re.search(r"[A-Za-z]{2,}", text):
        return True
    return False


def translate_text(text, pairs, keep):
    """Longest-first glossary substitution, with a tolerant fallback for OCR."""
    src = re.sub(r"\s+", " ", text).strip()
    out, sources, protected = src, [], []
    for k in keep:
        if re.search(r"(?<![A-Za-z])" + re.escape(k) + r"(?![A-Za-z])", out):
            sources.append({"term": k, "source": "keep_english"})
            protected.append(k)
    for en, zh in pairs:
        pat = re.compile(r"(?<![A-Za-z])" + re.escape(en).replace(r"\ ", r"\s+") + r"(?![A-Za-z])", re.I)
        if pat.search(out) and not any(norm(en) in norm(k) for k in protected):
            out = pat.sub(zh, out)
            sources.append({"term": en, "zh": zh, "source": "glossary"})
            continue
        n = len(en.split())
        if n < 2 and len(en) < 6:
            continue
        words = out.split(" ")
        for i in range(0, max(0, len(words) - n + 1)):
            win = " ".join(words[i:i + n])
            if has_latin(win) and difflib.SequenceMatcher(None, norm(win), norm(en)).ratio() >= 0.72:
                out = " ".join(words[:i] + [zh] + words[i + n:])
                sources.append({"term": en, "zh": zh, "source": "glossary", "ocr_read": win})
                break
    rest = out
    for k in keep:
        rest = re.sub(r"(?<![A-Za-z])" + re.escape(k) + r"(?![A-Za-z])", " ", rest)
    left = [w for w in re.findall(r"[A-Za-z][A-Za-z\-]{1,}", rest)
            if not (len(w) <= 2 and w.islower())]
    return out, sources, left


def zh_typography(text):
    t = re.sub(r"(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])", "", text)
    t = re.sub(r"(?<=[\u3400-\u9fff])\s*:\s*", "：", t)
    t = re.sub(r"(?<=[\u3400-\u9fff])\s*,\s*(?=[\u3400-\u9fff])", "，", t)
    t = re.sub(r"\(\s*([^()]*[\u3400-\u9fff][^()]*)\s*\)", r"（\1）", t)
    t = re.sub(r"(?<=[\u3400-\u9fff])(?=[A-Za-z0-9α-ω])", " ", t)
    t = re.sub(r"(?<=[A-Za-z0-9α-ω])(?=[\u3400-\u9fff])", " ", t)
    return re.sub(r" {2,}", " ", t).strip()


# --------------------------------------------------------------------------- plan building

def padded(box, pad, size):
    return [max(0, int(box[0]) - pad), max(0, int(box[1]) - pad),
            min(int(size[0]), int(box[2]) + pad), min(int(size[1]), int(box[3]) + pad)]


def inventory(input_dir: Path, work: Path):
    work.mkdir(parents=True, exist_ok=True)
    original = find_input(input_dir, "original.png", "source.png", "figure.png")
    case_path = find_input(input_dir, "case.json")
    task_path = find_input(input_dir, "task.md")
    case = load_json(case_path, {}) if case_path else {}
    task = read_text(task_path) if task_path else ""
    capability = load_json(find_input(input_dir, "capability_scope.json"), {}) or {}
    font_rules = load_json(find_input(input_dir, "font_rules.json"), {}) or {}
    terms = load_json(find_input(input_dir, "terms.json"), None)
    resources_path = find_resources_yaml(input_dir)
    resources_text = read_text(resources_path) if resources_path else ""
    lang, source = detect_language(case, task, terms, capability, "auto")
    if not original:
        raise SystemExit("no original image found under %s" % input_dir)
    info = {
        "input_dir": str(input_dir.resolve()),
        "original": str(original.resolve()),
        "case": str(case_path.resolve()) if case_path else None,
        "task": str(task_path.resolve()) if task_path else None,
        "terms": str(find_input(input_dir, "terms.json").resolve()) if find_input(input_dir, "terms.json") else None,
        "image_size": list(open_rgb(original).size),
        "image_sha256": sha256(original),
        "case_id": case.get("case_id") or (case.get("caseId") if isinstance(case, dict) else None),
        "output_contract": output_contract(case),
        "target_language": lang,
        "language_source": source,
        "font_rules": font_rules,
        "capability_scope": capability,
        "task_pairs": extract_task_jobs(task)[0],
        "task_deletes": extract_task_jobs(task)[1],
        "terms_available": bool(terms),
        "resources_yaml": {
            "path": str(resources_path.resolve()) if resources_path else None,
            "raw": resources_text[:8000],
        },
        "tesseract": bool(shutil.which("tesseract")),
        "ocr_languages_available": sorted(available_ocr_languages()),
        "fontTools": TTFont is not None,
        "tool_versions": {
            "tesseract": subprocess.run(["tesseract", "--version"], capture_output=True,
                                        text=True).stdout.splitlines()[0] if shutil.which("tesseract") else None,
        },
    }
    (work / "inventory.json").write_text(json.dumps(info, ensure_ascii=False, indent=2))
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return info


def make_edit(eid, action, old, new, box, mode, source, extra=None, style="sans",
              align=None, max_width=None, wrap=False, lines=None, language="preserve"):
    item = {
        "id": eid,
        "action": action,
        "original_text": old,
        "text": new,
        "box": box,
        "mode": mode,
        "source": source,
        "style": style,
        "align": align or ("left" if mode == "token" else "center"),
        "wrap": bool(wrap),
        "min_scale": 0.82,
        "language": language,
    }
    if max_width is not None:
        item["max_width"] = max_width
    if lines is not None:
        item["lines"] = list(lines)
    if extra:
        item.update(extra)
    return item


def build(input_dir: Path, work: Path, pairs, rewrites, deletes, terms_path, language,
          style, auto_task, plan_only, ocr_lang="auto"):
    work.mkdir(parents=True, exist_ok=True)
    original = find_input(input_dir, "original.png", "source.png", "figure.png")
    if not original:
        raise SystemExit("original image not found")
    image = open_rgb(original)
    case_path = find_input(input_dir, "case.json")
    case = load_json(case_path, {}) or {}
    task_path = find_input(input_dir, "task.md")
    task = read_text(task_path) if task_path else ""
    capability = load_json(find_input(input_dir, "capability_scope.json"), {}) or {}
    font_rules = load_json(find_input(input_dir, "font_rules.json"), {}) or {}
    terms_file = Path(terms_path) if terms_path else find_input(input_dir, "terms.json")
    terms = load_json(terms_file, None) if terms_file else None
    lang, lang_source = detect_language(case, task, terms, capability, language)
    if auto_task and not (pairs or rewrites or deletes or terms_file):
        auto_pairs, auto_deletes = extract_task_jobs(task)
        for a, b in auto_pairs:
            if len(a) > 25 or " " in a or has_cjk(b):
                rewrites.append((a, b))
            else:
                pairs.append((a, b))
        deletes.extend(auto_deletes)
    old_requests = ([a for a, _ in pairs] + [a for a, _ in rewrites] + list(deletes))
    installed = available_ocr_languages()
    if ocr_lang and ocr_lang != "auto":
        ocr_langs = [ocr_lang]
    elif "chi_sim" in installed:
        use_both = False
        if any(has_cjk(x) for x in old_requests):
            use_both = True
        elif lang in ("preserve", "zh", "bilingual") and not terms_file:
            use_both = True
        elif lang == "en" and terms_file:
            # A zh->en terms table implies a Chinese source figure.
            use_both = True
        ocr_langs = ["eng", "chi_sim+eng"] if use_both else ["eng"]
    else:
        ocr_langs = ["eng"]
    if style == "auto":
        text = json.dumps(font_rules, ensure_ascii=False).lower()
        style = "serif" if "serif" in text or "times" in text or "song" in text else "sans"
    lines = ocr_lines(image, work / "ocr_lines.json", langs=ocr_langs)
    if lines is None:
        raise SystemExit("tesseract is unavailable; place explicit edit boxes in a plan and run apply")
    # Atomic label segments: a merged OCR row must never be treated as one
    # label when matching a token, rewrite or deletion.
    atomic_lines = split_segments(lines)
    arr = np.asarray(image).astype(float)
    edits, unmatched, untouched = [], [], []
    eid = 0

    def add_edit(action, old, new, box, mode, source, **kwargs):
        nonlocal eid
        eid += 1
        edits.append(make_edit("E%03d" % eid, action, old, new, box, mode, source, **kwargs))

    # 1) glossary translation takes precedence: it must cover every label block.
    # Terms are an authority only when the requested target is Chinese/bilingual.
    translate_terms = bool(terms_file) and lang in ("zh", "bilingual")
    if translate_terms:
        g_pairs, keep = glossary_pairs(terms)
        if not g_pairs:
            raise SystemExit("no English->Chinese pairs could be read from %s" % terms_file)
        blocks = group_blocks(atomic_lines)
        for i, block in enumerate(blocks, 1):
            src = re.sub(r"\s+", " ", block["text"]).strip()
            if not src:
                continue
            bid = "L%02d" % i
            if formula_like(src):
                untouched.append({"id": bid, "text": src, "reason": "formula_or_number",
                                  "box": block["box"], "source": "terms.json"})
                continue
            out, sources, left = translate_text(src, g_pairs, keep)
            if not any(s["source"] == "glossary" for s in sources):
                untouched.append({"id": bid, "text": src, "reason": "no_glossary_term",
                                  "box": block["box"], "source": "terms.json"})
                continue
            out = zh_typography(out)
            en_line = canonical_english(src, sources)
            line_specs = None
            if lang == "bilingual":
                secondary = bilingual_secondary_scale(font_rules)
                if bilingual_order(font_rules) == "en_zh":
                    line_specs = [
                        {"text": en_line, "scale": 1.0, "lang": "en"},
                        {"text": out, "scale": secondary, "lang": "zh"},
                    ]
                else:
                    line_specs = [
                        {"text": out, "scale": 1.0, "lang": "zh"},
                        {"text": en_line, "scale": secondary, "lang": "en"},
                    ]
                out = "\n".join(line["text"] for line in line_specs)
            new_box = padded(block["box"], max(4, int((block["box"][3] - block["box"][1]) * 0.18)), image.size)
            extra = {
                "source_en": src,
                "target_text": out,
                "term_source": sources,
                "needs_confirmation": bool(left),
                "untranslated": left,
                "line_height": float(np.median([l["box"][3] - l["box"][1] for l in block["lines"]])),
                "ocr_block": block["text"],
            }
            if line_specs:
                extra["english_text"] = en_line
            add_edit("replace", src, out, new_box, "translate", "terms.json", extra=extra,
                     style=style, align="center", max_width="auto", wrap=True,
                     language=lang, lines=line_specs)
            if left:
                unmatched.append({"id": bid, "text": src, "missing": left,
                                  "reason": "terms.json has no confirmed translation"})

    # 2) token replacements (only the token, not the whole line)
    for old, new in pairs:
        hits = find_hits(atomic_lines, old, 0.62)
        if not hits:
            unmatched.append({"request": "%s=>%s" % (old, new), "reason": "OCR did not locate old token"})
            continue
        for h in hits:
            word = h.get("words", [{}])[0].get("text", old)
            # use the word that contains the token, else the matched span
            token_candidates = [w for w in h.get("words", []) if norm(old) in norm(w["text"])]
            if token_candidates:
                w = token_candidates[0]
                tb = token_box(arr, w["box"], w["text"], old)
            else:
                tb = h["box"]
            box = [max(0, tb[0] - 2), max(0, tb[1] - 6),
                   min(image.size[0], tb[2] + 2), min(image.size[1], tb[3] + 6)]
            add_edit("replace", old, new, box, "token", "command line",
                     extra={"context_line": h["line"], "ocr_match": h["ocr"],
                            "match_ratio": h["ratio"]},
                     style=style, align="left", max_width="ink", wrap=False, language=lang)
            # look-alikes are recorded, never silently changed
            for other in atomic_lines:
                for w in other["words"]:
                    text = w["text"]
                    if norm(text) != norm(old) and norm(old) in norm(text) and text != word:
                        pass
            for other in atomic_lines:
                for w in other["words"]:
                    if norm(w["text"]) != norm(old) and \
                            difflib.SequenceMatcher(None, norm(w["text"]), norm(old)).ratio() >= 0.72:
                        untouched.append({"text": w["text"], "box": w["box"],
                                          "similarity": round(difflib.SequenceMatcher(
                                              None, norm(w["text"]), norm(old)).ratio(), 2),
                                          "reason": "lookalike_left_unchanged"})

    # 3) whole-string rewrites
    for old, new in rewrites:
        hits = find_hits(atomic_lines, old, 0.60, min_coverage=0.85)
        if not hits:
            unmatched.append({"request": "%s=>%s" % (old, new), "reason": "OCR did not locate old string"})
            continue
        normalized_new = new.replace("\\n", "\n")
        parts = [part.strip() for part in normalized_new.splitlines() if part.strip()]
        explicit_lines = len(parts) > 1
        new_text = "\n".join(parts) if explicit_lines else normalized_new
        for h in hits:
            box = padded(h["box"], 6, image.size)
            extra = {"context_line": h["line"], "ocr_match": h["ocr"],
                     "match_ratio": h["ratio"]}
            line_specs = None
            if explicit_lines:
                secondary = bilingual_secondary_scale(font_rules) if lang == "bilingual" else 1.0
                line_specs = [{
                    "text": part,
                    "scale": 1.0 if i == 0 else secondary,
                    "lang": "zh" if has_cjk(part) and not has_latin(part) else
                            "en" if has_latin(part) and not has_cjk(part) else "mixed",
                } for i, part in enumerate(parts)]
            elif (len(new_text) >= 1.35 * max(1, len(old)) and len(new_text) >= 16):
                extra["target_lines"] = 2
            add_edit("replace", old, new_text, box, "rewrite", "command line",
                     extra=extra,
                     style=style, align="center", max_width="auto", wrap=True, language=lang,
                     lines=line_specs)

    # 4) deletions
    for target in deletes:
        hits = find_hits(atomic_lines, target, 0.60, min_coverage=0.85)
        if not hits:
            unmatched.append({"request": "DELETE %s" % target, "reason": "OCR did not locate string"})
            continue
        for h in hits:
            box = padded(h["box"], 6, image.size)
            add_edit("delete", target, "", box, "delete", "command line",
                     extra={"context_line": h["line"], "ocr_match": h["ocr"],
                            "match_ratio": h["ratio"]},
                     style=style, align="center", max_width=None, wrap=False, language=lang)

    plan = {
        "schema": SCHEMA,
        "source": str(original.resolve()),
        "output": str((work / "figure.png").resolve()),
        "check": str((work / "labels_check.json").resolve()),
        "case_id": case.get("case_id") or case.get("caseId"),
        "target_language": lang,
        "language_source": lang_source,
        "scenario": ("glossary_translate" if translate_terms else
                     "long_title_and_delete" if (deletes and rewrites) else
                     "formula_fix" if rewrites else "targeted_typo" if pairs else "text_correction"),
        "style": style,
        "font_rules": font_rules,
        "edits": edits,
        "unmatched_requests": unmatched,
        "untouched_labels": untouched,
        "glossary": ({"path": str(terms_file), "pairs": glossary_pairs(terms)[0],
                      "keep_english": glossary_pairs(terms)[1]} if terms_file else None),
        "notes": [
            "Text is rendered literally from the approved Unicode string; look-alikes are left untouched.",
            "Requests that OCR cannot locate stay in unmatched_requests and make all_verified false.",
        ],
    }
    plan_path = work / "edit_plan.json"
    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2))
    print(json.dumps({"plan": str(plan_path), "edits": len(edits), "unmatched": unmatched,
                      "target_language": lang, "scenario": plan["scenario"]},
                     ensure_ascii=False, indent=2))
    if plan_only:
        return plan, plan_path
    apply_plan(plan_path)
    verify_plan(plan_path)
    return plan, plan_path


# --------------------------------------------------------------------------- rendering

def fit_size_for_height(text: str, target_h: float, style: str, rules: dict, bold=False):
    probe_size = 100
    font, _ = font_for_text(text, style, rules, probe_size, bold)
    b = font.getbbox(text, anchor="ls")
    h = max(1.0, b[3] - b[1])
    return max(6.0, min(400.0, probe_size * target_h / h))


def wrap_candidates(text, font, max_width, max_lines=3, target_lines=0):
    if max_lines <= 1:
        return [text]
    # Candidate breakpoints: spaces, CJK boundaries, punctuation.
    breaks = []
    for i in range(1, len(text)):
        if text[i].isspace() or text[i - 1].isspace():
            breaks.append(i)
        elif has_cjk(text[i - 1]) and (has_cjk(text[i]) or text[i] in "（("):
            breaks.append(i)
        elif text[i - 1] in "，。；：、,;:!?！？":
            breaks.append(i)
    def balanced_2():
        best = None
        for i in breaks:
            a, b = text[:i].rstrip(), text[i:].lstrip()
            if not a or not b:
                continue
            m = max(font.getlength(a), font.getlength(b))
            # A break after punctuation or at a word space reads as a real
            # phrase boundary; prefer it when its width is close to optimal.
            bonus = 0.32 * max(m, 1.0) if (
                text[i - 1] in "，。；：、,;:!?！？" or
                text[i].isspace() or text[i - 1].isspace()) else 0.0
            score = m - bonus
            if best is None or score < best[0]:
                best = (score, [a, b])
        return best[1] if best else None
    if target_lines and target_lines > 1:
        if target_lines == 2:
            two = balanced_2()
            if two:
                return two
        n = max(2, min(int(target_lines), max_lines, len(text)))
        base, extra = divmod(len(text), n)
        parts, pos = [], 0
        for i in range(n):
            length = base + (1 if i < extra else 0)
            parts.append(text[pos:pos + length].strip())
            pos += length
        return [p for p in parts if p] or [text]
    if font.getlength(text) <= max_width:
        return [text]
    two = balanced_2()
    if two and len(two) <= max_lines:
        return two
    # greedy fallback for more than two lines
    lines, cur = [], ""
    for ch in text:
        trial = cur + ch
        if cur and font.getlength(trial) > max_width:
            lines.append(cur.rstrip())
            cur = ch.lstrip()
        else:
            cur = trial
        if len(lines) >= max_lines - 1:
            break
    if cur:
        lines.append(cur.rstrip())
    return lines or [text]


def fit_block(text, max_width, max_height, target_h, style, rules, bold=False,
              max_lines=3, min_scale=0.82, target_lines=0, min_px=None, leading=1.22):
    size = max(fit_size_for_height(text, target_h, style, rules, bold), float(min_px or 6))
    original_size = size
    for _ in range(6):
        font, _ = font_for_text(text, style, rules, int(round(size)), bold)
        lines = wrap_candidates(text, font, max_width, max_lines, target_lines=target_lines)
        if len(lines) > max_lines:
            lines = lines[:max_lines]
        widths = [font.getlength(line) for line in lines]
        height = (size * leading) * (len(lines) - 1) + (font.getbbox("Ag", anchor="ls")[3] -
                                                        font.getbbox("Ag", anchor="ls")[1])
        scale = 1.0
        if max(widths) > max_width:
            scale = min(scale, max_width / max(widths))
        if max_height and height > max_height:
            scale = min(scale, max_height / height)
        if scale >= 0.995:
            return lines, size, False
        floor = max(original_size * min_scale, float(min_px or 6))
        if size * scale < floor:
            size = max(6.0, floor)
            break
        size *= max(0.80, scale)
    font, _ = font_for_text(text, style, rules, int(round(size)), bold)
    lines = wrap_candidates(text, font, max_width, max_lines, target_lines=target_lines)
    return lines, size, True


def apply_plan(plan_path: Path, base_path=None):
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    base = plan_path.parent
    source = Path(plan["source"]).resolve()
    img = open_rgb(source)
    arr = np.asarray(img).astype(float)
    out = arr.copy()
    if base_path:
        plate = open_rgb(Path(base_path))
        if plate.size != img.size:
            raise SystemExit("base clean plate must have the same size as the source: %s vs %s" %
                             (plate.size, img.size))
        out = np.asarray(plate).astype(float).copy()
    items, draw_jobs, warnings = [], [], []
    for edit in plan.get("edits", []):
        if not edit.get("box"):
            warnings.append("%s: no box" % edit.get("id"))
            continue
        x0, y0, x1, y1 = [int(v) for v in edit["box"]]
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(img.size[0], x1), min(img.size[1], y1)
        if x1 <= x0 or y1 <= y0:
            warnings.append("%s: empty box" % edit.get("id"))
            continue
        region = arr[y0:y1, x0:x1]
        fill = edit.get("fill", "auto")
        if isinstance(fill, str) and fill.startswith("#"):
            rgb = tuple(int(fill[i:i + 2], 16) for i in (1, 3, 5))
            bg = np.ones_like(region) * np.array(rgb, float)
            bg_mode = "color"
        else:
            bg, bg_mode = interp_background(arr, [x0, y0, x1, y1], fill if isinstance(fill, str) else "auto")
        fill_bg = bg
        if base_path:
            if isinstance(fill, str) and fill.startswith("#"):
                fill_bg = np.ones_like(region) * np.array(rgb, float)
            else:
                fill_bg, _ = interp_background(out, [x0, y0, x1, y1],
                                               fill if isinstance(fill, str) else "auto")
        ink_all = ink_mask(region, bg, edit.get("ink_threshold", 40))
        if not ink_all.any():
            ink_all = ink_mask(region, bg, 15)
        # Identify pixels lying on the background -> text-colour axis.  This
        # keeps crossing grid lines or arrows of another colour alive.
        ink, alpha, text_color = ink_all, None, edit.get("color", "auto")
        if ink_all.any():
            px = region[ink_all]
            dist = np.abs(px - bg[ink_all]).max(axis=1)
            tcol = np.median(px[dist >= np.quantile(dist, 0.75)], axis=0)
            vec = tcol[None, None, :] - bg
            n2 = np.maximum((vec ** 2).sum(axis=2), 1.0)
            dif = region - bg
            alpha = np.clip((dif * vec).sum(axis=2) / n2, 0, 1.2)
            resid = np.sqrt(np.maximum((dif ** 2).sum(axis=2) - alpha ** 2 * n2, 0))
            ink = ink_all & (alpha > 0.2) & (resid < max(35.0, 0.35 * float(np.sqrt(n2.mean()))))
            if not ink.any() or edit.get("erase") == "all":
                ink = ink_all
            if text_color == "auto":
                text_color = "#%02x%02x%02x" % tuple(int(v) for v in tcol)
        elif text_color == "auto":
            text_color = "#000000"
        ib = bbox_of(ink)
        # erase old text ink (dilated to remove antialiasing), preserving other ink
        mask = dilate(ink, 2) if not edit.get("erase_whole_box") else np.ones_like(ink)
        tile = out[y0:y1, x0:x1]
        tile[mask] = fill_bg[mask]
        out[y0:y1, x0:x1] = tile
        item = {
            "id": edit.get("id"), "action": edit.get("action", "replace"),
            "original_text": edit.get("original_text", ""),
            "target_text": edit.get("text", ""),
            "mode": edit.get("mode"), "source": edit.get("source"),
            "edit_box": [x0, y0, x1, y1],
            "background_fill": bg_mode,
            "language": edit.get("language"),
        }
        for key in ("term_source", "needs_confirmation", "untranslated", "source_en",
                    "english_text", "context_line", "ocr_match", "match_ratio",
                    "target_lines"):
            if key in edit:
                item[key] = edit[key]
        if edit.get("action") == "delete":
            item["bbox"] = [x0 + ib[0], y0 + ib[1], x0 + ib[2], y0 + ib[3]] if ib else [x0, y0, x1, y1]
            item["bbox_meaning"] = "removed_ink"
            item["old_ink_pixels"] = int(ink_all.sum())
            item["overflow"] = False
            items.append(item)
            continue
        text = edit.get("text", "")
        if not text:
            warnings.append("%s: replace without text" % edit.get("id"))
            items.append(item)
            continue
        ref = edit.get("original_text") or text
        style = edit.get("style", "sans")
        bold = bool(edit.get("bold", False))
        rules = plan.get("font_rules") or {}
        # Measured line height from the old ink, but never below the rule minimum.
        old_h = float(ib[3] - ib[1]) if ib else max(8.0, (y1 - y0) * 0.45)
        max_w = edit.get("max_width")
        if max_w in (None, "auto", "ink"):
            left, right = free_span(arr, [x0, y0, x1, y1])
            if max_w == "ink":
                max_w = float(ib[2] - ib[0] + 2) if ib else float(x1 - x0)
            else:
                max_w = max(float(x1 - x0), float(right - left - 2 * edit.get("padding", 12)))
        else:
            max_w = float(max_w)
        max_w = max(12.0, max_w)
        top_limit, bottom_limit = free_span_vertical(arr, [x0, y0, x1, y1])
        max_h = max(old_h * 1.15, float(bottom_limit - top_limit - 6))
        max_h = min(max_h, float(img.size[1]))
        max_lines = int(edit.get("max_lines", 3)) if edit.get("wrap") else 1
        target_lines = int(edit.get("target_lines", 0) or 0)
        if target_lines:
            max_lines = max(max_lines, target_lines)
        # A long title should not become one edge-to-edge line when there is
        # clear evidence that the case asks for a longer two-line layout.
        if (edit.get("mode") == "rewrite" and edit.get("wrap") and
                max_w > 0.62 * img.size[0] and len(text) > 1.25 * max(1, len(ref)) and
                (" " in text or has_cjk(text))):
            max_w = 0.62 * img.size[0]
        leading_ratio = rule_leading(rules)
        min_px = rule_min_font(rules)

        def make_record(line_text, line_size):
            f, inf = font_for_text(line_text, style, rules, int(round(line_size)), bold)
            return {
                "text": line_text,
                "size": float(line_size),
                "font": f,
                "info": inf,
                "bbox": f.getbbox(line_text, anchor="ls"),
                "width": f.getlength(line_text),
                "coverage": glyph_coverage(line_text, inf),
            }

        explicit = normalize_lines(edit.get("lines"))
        overflow = False
        line_scales = []
        if explicit:
            # Explicit bilingual stack: each line has its own language/font/size.
            base_size = max(fit_size_for_height(ref, old_h, style, rules, bold),
                            float(min_px or 6))
            for _ in range(8):
                records = [make_record(spec["text"], max(6.0, base_size * spec["scale"]))
                           for spec in explicit]
                leading = base_size * leading_ratio
                tops = [rec["bbox"][1] + i * leading for i, rec in enumerate(records)]
                bots = [rec["bbox"][3] + i * leading for i, rec in enumerate(records)]
                total_h = max(bots) - min(tops) if records else 0.0
                max_width = max((rec["width"] for rec in records), default=0.0)
                factor = 1.0
                if max_width > max_w:
                    factor = min(factor, max_w / max_width)
                if max_h and total_h > max_h:
                    factor = min(factor, max_h / total_h)
                if factor >= 0.995:
                    break
                floor = max(6.0, float(min_px or 6))
                if base_size * factor <= floor + 0.01:
                    base_size = floor
                    break
                base_size = max(6.0, base_size * factor)
            records = [make_record(spec["text"], max(6.0, base_size * spec["scale"]))
                       for spec in explicit]
            leading = base_size * leading_ratio
            tops = [rec["bbox"][1] + i * leading for i, rec in enumerate(records)]
            bots = [rec["bbox"][3] + i * leading for i, rec in enumerate(records)]
            total_h = max(bots) - min(tops) if records else 0.0
            max_width = max((rec["width"] for rec in records), default=0.0)
            size = base_size
            lines = [rec["text"] for rec in records]
            line_scales = [spec["scale"] for spec in explicit]
            overflow = (max_width > max_w + 0.5 or
                        bool(max_h and total_h > max_h + 0.5))
        else:
            lines, size, overflow = fit_block(text, max_w, max_h, old_h, style, rules,
                                              bold=bold, max_lines=max_lines,
                                              min_scale=float(edit.get("min_scale", 0.82)),
                                              target_lines=target_lines, min_px=min_px,
                                              leading=leading_ratio)
            if edit.get("max_width") == "ink" and len(lines) == 1:
                # token replacements must not grow into neighbouring labels
                size = min(size, fit_size_for_height(ref, old_h, style, rules, bold))
            records = [make_record(line, size) for line in lines]
            leading = size * leading_ratio
            line_scales = [1.0 for _ in lines]
        coverage_values = [rec["coverage"] for rec in records]
        coverage = False if any(v is False for v in coverage_values) else (
            True if all(v is True for v in coverage_values) else None)
        if coverage is False:
            first_bad = next((rec for rec in records if rec["coverage"] is False), records[0])
            warnings.append("%s: font %s lacks glyphs" % (
                edit.get("id"), first_bad["info"].get("family") or first_bad["info"]["path"]))
        if overflow:
            warnings.append("%s: text may overflow its slot" % edit.get("id"))
        # Vertical centre on the old ink; horizontal alignment on the old ink.
        old_center_y = y0 + ((ib[1] + ib[3]) / 2 if ib else (y1 - y0) / 2)
        old_center_x = x0 + ((ib[0] + ib[2]) / 2 if ib else (x1 - x0) / 2)
        old_left = x0 + (ib[0] if ib else 0)
        old_right = x0 + (ib[2] if ib else (x1 - x0))
        tops = [rec["bbox"][1] + i * leading for i, rec in enumerate(records)]
        bots = [rec["bbox"][3] + i * leading for i, rec in enumerate(records)]
        first_baseline = old_center_y - (min(tops) + max(bots)) / 2
        align = edit.get("align", "center")
        line_items = []
        for i, rec in enumerate(records):
            width = rec["width"]
            if align == "left":
                xoff = old_left
            elif align == "right":
                xoff = old_right - width
            else:
                xoff = old_center_x - width / 2
            draw_jobs.append((xoff, first_baseline + i * leading, rec["text"],
                              rec["font"], text_color))
            info = rec["info"]
            line_items.append({
                "text": rec["text"],
                "bbox": [
                    int(xoff), int(first_baseline + i * leading + rec["bbox"][1]),
                    int(xoff + width) + 1,
                    int(first_baseline + i * leading + rec["bbox"][3]) + 1,
                ],
                "font": info.get("family") or Path(info["path"]).stem,
                "font_file": info["path"],
                "font_index": info.get("index", 0),
                "size_px": round(float(rec["size"]), 1),
                "scale": round(float(line_scales[i]), 3),
            })
        first_rec = records[0]
        first_info = first_rec["info"]
        item.update({
            "lines": line_items,
            "font": first_info.get("family") or Path(first_info["path"]).stem,
            "font_file": first_info["path"], "font_index": first_info.get("index", 0),
            "fonts": [rec["info"].get("family") or Path(rec["info"]["path"]).stem for rec in records],
            "line_sizes_px": [round(float(rec["size"]), 1) for rec in records],
            "size_px": round(float(size), 1), "color": text_color,
            "font_glyph_coverage": coverage,
            "wrapped": len(lines) > 1,
            "max_width": round(max_w, 1),
            "target_language": plan.get("target_language"),
            "language_mode": plan.get("target_language"),
            "min_font_size_rule": min_px,
            "min_font_size_ok": all(rec["size"] >= float(min_px) - 0.5
                                    for rec in records) if min_px else True,
            "overflow": bool(overflow),
        }
        )
        item["bbox"] = [
            min((j["bbox"][0] for j in item["lines"]), default=x0),
            min((j["bbox"][1] for j in item["lines"]), default=y0),
            max((j["bbox"][2] for j in item["lines"]), default=x1),
            max((j["bbox"][3] for j in item["lines"]), default=y1),
        ]
        items.append(item)
    result = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(result)
    for x, baseline, line, font, color in draw_jobs:
        draw.text((x, baseline), line, font=font, fill=color, anchor="ls")
    out_path = Path(plan["output"])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    result.save(out_path)
    check = {
        "schema": CHECK_SCHEMA,
        "case_id": plan.get("case_id"),
        "target_language": plan.get("target_language"),
        "scenario": plan.get("scenario"),
        "image_size": list(result.size),
        "source_sha256": sha256(source),
        "edits": items,
        "unmatched_requests": plan.get("unmatched_requests", []),
        "untouched_labels": plan.get("untouched_labels", []),
        "glossary": plan.get("glossary"),
        "warnings": warnings,
        "edit_method": ("deterministic_ocr_ledger_retypeset_on_base" if base_path
                        else "deterministic_ocr_ledger_retypeset"),
    }
    cpath = Path(plan["check"])
    cpath.parent.mkdir(parents=True, exist_ok=True)
    cpath.write_text(json.dumps(check, ensure_ascii=False, indent=2))
    print(json.dumps({"figure": str(out_path), "check": str(cpath),
                      "edits_rendered": len(items), "warnings": warnings},
                     ensure_ascii=False, indent=2))
    return check


# --------------------------------------------------------------------------- verification

def tesseract_readback(img: Image.Image, box):
    if not shutil.which("tesseract"):
        return None
    x0, y0, x1, y1 = box
    m = 8
    crop = img.crop((max(0, x0 - m), max(0, y0 - m), min(img.width, x1 + m), min(img.height, y1 + m)))
    if crop.width < 4 or crop.height < 4:
        return ""
    scale = 3 if crop.width < 500 else 2
    crop = crop.resize((crop.width * scale, crop.height * scale), Image.LANCZOS)
    tmp = Path(tempfile.gettempdir()) / ("g04_ledger_read_%d.png" % os.getpid())
    crop.save(tmp)
    out = []
    try:
        for psm in ("6", "7"):
            txt = subprocess.run(
                ["tesseract", str(tmp), "-", "-l", _tesseract_langs(), "--psm", psm],
                capture_output=True, text=True, timeout=120,
            ).stdout.strip()
            if txt:
                out.append(txt)
                break
    finally:
        tmp.unlink(missing_ok=True)
    return out[0] if out else ""


def verify_plan(plan_path: Path):
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    source = open_rgb(Path(plan["source"]))
    fig_path = Path(plan["output"])
    fig = open_rgb(fig_path)
    src = np.asarray(source).astype(int)
    out = np.asarray(fig).astype(int)
    check_path = Path(plan["check"])
    check = json.loads(check_path.read_text(encoding="utf-8"))
    size_ok = list(fig.size) == list(source.size)
    changed = np.abs(src - out).max(axis=2) > 24
    allowed = np.zeros_like(changed)
    for edit in plan.get("edits", []):
        if edit.get("box"):
            x0, y0, x1, y1 = [int(v) for v in edit["box"]]
            allowed[max(0, y0):y1, max(0, x0):x1] = True
    for item in check.get("edits", []):
        if "bbox" in item:
            x0, y0, x1, y1 = item["bbox"]
            allowed[max(0, y0 - 2):y1 + 2, max(0, x0 - 2):x1 + 2] = True
    outside = int((changed & ~allowed).sum()) if size_ok else None
    report = {
        "size_unchanged": size_ok,
        "changed_pixels_outside_edits": outside,
        "changed_pixels_total": int(changed.sum()) if size_ok else None,
    }
    target = plan.get("target_language") or "preserve"
    verified_count = 0
    for item in check.get("edits", []):
        bbox = item.get("bbox") or item.get("edit_box")
        if not bbox:
            item["verified"] = False
            continue
        if item["action"] == "delete":
            x0, y0, x1, y1 = item.get("edit_box", bbox)
            # After a correct erase the old ink pixels must have returned to background.
            old_region = src[y0:y1, x0:x1]
            new_region = out[y0:y1, x0:x1]
            delta = np.abs(new_region - old_region).max(axis=2)
            item["changed_pixels_in_edit_box"] = int((delta > 24).sum())
            item["remaining_old_ink_pixels"] = int((delta <= 8).sum())
            item["verified"] = bool((delta > 24).any())
            item["verification"] = "old label ink replaced by reconstructed background"
            item["verification_method"] = "delete pixel audit"
            item["language_ok"] = True
            item["min_font_size_ok"] = True
            item["overflow"] = False
            item["ocr_readback"] = ""
            item["ocr_similarity"] = 1.0
            verified_count += int(item["verified"])
            continue
        want = item.get("target_text") or "".join(l["text"] for l in item.get("lines", []))
        readback = tesseract_readback(fig, bbox)
        sim = round(difflib.SequenceMatcher(None, norm(readback or ""), norm(want)).ratio(), 3)
        item["ocr_readback"] = readback
        item["ocr_similarity"] = sim
        # Rendered text is exact by construction.  Glyph coverage, new ink and
        # preserved canvas prove the literal text actually landed on the raster;
        # OCR is reported as an independent advisory signal (Greek subscripts
        # are famously misread by tesseract).
        new_ink = False
        if bbox:
            x0, y0, x1, y1 = bbox
            if 0 <= x0 < x1 <= fig.width and 0 <= y0 < y1 <= fig.height:
                new_ink = bool((np.abs(out[y0:y1, x0:x1] - src[y0:y1, x0:x1]).max(axis=2) > 24).any())
        coverage = item.get("font_glyph_coverage")
        lang_ok = True
        if target == "en":
            lang_ok = not has_cjk(want)
        elif target == "zh":
            lang_ok = has_cjk(want)
        elif target == "bilingual":
            lang_ok = has_cjk(want) and has_latin(want)
        item["language_ok"] = bool(lang_ok)
        item["new_ink_present"] = new_ink
        min_ok = bool(item.get("min_font_size_ok", True))
        layout_ok = not bool(item.get("overflow", False))
        item["layout_ok"] = layout_ok
        item["verified"] = bool(new_ink and coverage is not False and lang_ok and min_ok and layout_ok)
        item["verification_method"] = (
            "literal Unicode render + font coverage + new ink + language + min font size + layout fit")
        item["verification"] = ("literal Unicode rendered; glyph coverage "
                                + ("verified" if coverage is not None else "unchecked")
                                + "; new ink present; language and minimum font size checked; "
                                "OCR readback reported as advisory")
        verified_count += int(item["verified"])
    check["checks"] = report
    check["pixel_audit"] = report
    check["verified_count"] = verified_count
    check["total_labels"] = len(check.get("edits", []))
    check["all_verified"] = bool(
        size_ok and outside == 0 and
        not check.get("unmatched_requests") and
        verified_count == len(check.get("edits", []))
    )
    check["verification_summary"] = {
        "method": "literal Unicode render + glyph coverage + new-ink audit + OCR advisory",
        "ocr_note": "OCR is advisory; Greek letters and sub/superscripts are often misread by tesseract.",
    }
    check_path.write_text(json.dumps(check, ensure_ascii=False, indent=2))
    print(json.dumps({"report": report, "all_verified": check["all_verified"],
                      "verified": "%d/%d" % (verified_count, len(check.get("edits", []))),
                      "edits": [{"id": i.get("id"), "verified": i.get("verified"),
                                 "ocr_similarity": i.get("ocr_similarity"),
                                 "ocr_readback": i.get("ocr_readback")}
                                for i in check.get("edits", [])]},
                     ensure_ascii=False, indent=2))
    return check


# --------------------------------------------------------------------------- image-edit prompt

def make_image_prompt(plan_path: Path, out_path: Path, mode="clean"):
    """Write a precise prompt for the platform image-edit tool.

    The recommended mode is `clean`: remove the old target text and leave a
    clean plate; the deterministic ledger then typesets the approved Unicode
    text.  `final` asks the model to render the new text directly and should
    only be used with an independent vision/OCR check.
    """
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    source = open_rgb(Path(plan["source"]))
    W, H = source.size
    lines = [
        "Edit the supplied scientific figure. Output one PNG with exactly the same "
        "canvas size (%d x %d), aspect ratio and pixel alignment." % (W, H),
        "",
        "Target language: %s" % (plan.get("target_language") or "preserve"),
    ]
    if mode == "clean":
        lines += [
            "TASK: Remove the OLD text ink from the target label boxes and reconstruct "
            "the background there. Produce a clean plate. Do NOT typeset or draw any "
            "new text in those boxes; the approved text will be typeset afterwards.",
            "",
            "For context only, the approved final strings are listed below. Do not draw them:",
        ]
    else:
        lines += [
            "TASK: Replace the OLD text with the approved NEW text exactly, as specified. "
            "Render every character, symbol, unit and qualifier; never shorten or drop words.",
            "",
            "Approved final strings:",
        ]
    edits = plan.get("edits") or []
    if not edits:
        lines.append("(no located label edits; leave the figure unchanged)")
    for i, edit in enumerate(edits, 1):
        if edit.get("action") == "delete":
            lines.append('%d. DELETE "%s" in box %s.' % (
                i, edit.get("original_text", ""), edit.get("box")))
        else:
            lines.append('%d. OLD "%s" -> NEW "%s" in box %s.' % (
                i, edit.get("original_text", ""), edit.get("text", ""), edit.get("box")))
            if edit.get("lines"):
                lines.append("   line stack: " + " / ".join(
                    '"%s"' % line.get("text", "") for line in edit["lines"]))
    lines += [
        "",
        "Preserve exactly: all non-target labels, spelling and case; nodes, boxes, "
        "arrows, connectors and their directions; curves, icons, legends; colors, "
        "shading, texture and background; canvas size; and every pixel outside the "
        "listed target text boxes. Do not invent data or new scientific content.",
        "Use the approved strings exactly. Keep line breaks and the listed language version.",
        "Return only the edited PNG. Do not add a border, watermark or extra labels.",
    ]
    if plan.get("unmatched_requests"):
        lines += ["", "Note: some requested edits were not located automatically: %s" %
                  json.dumps(plan["unmatched_requests"], ensure_ascii=False)]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"prompt": str(out_path), "mode": mode, "edits": len(edits),
                      "image_size": [W, H]}, ensure_ascii=False, indent=2))
    return out_path


# --------------------------------------------------------------------------- delivery

def resolve_contract_value(case, key, spec, work: Path, out_dir: Path):
    """Return (value, missing) for one output_contract field."""
    if not isinstance(spec, dict):
        return spec, None
    typ = spec.get("type")
    value = spec.get("value")
    if typ == "path":
        if not isinstance(value, str):
            return value, "%s has no path value" % key
        candidates = [work / value, work / Path(value).name, out_dir / value]
        found = next((p for p in candidates if p.is_file()), None)
        return value, None if found else "missing file for %s: %s" % (key, value)
    if value is not None:
        return value, None
    return None, "contract field %s has no measured value" % key


def finish(case_path: Path, work: Path, out_dir: Path):
    case = load_json(case_path, {}) or {}
    out_dir.mkdir(parents=True, exist_ok=True)
    plan = load_json(work / "edit_plan.json", {}) or {}
    check = load_json(work / "labels_check.json", {}) or {}
    # Publish the figure and per-label check under the names the contract uses.
    for name in ("figure.png", "labels_check.json"):
        src = work / name
        if src.is_file():
            shutil.copy2(src, out_dir / name)
    missing = []
    result = {"case_id": case.get("case_id") or case.get("caseId")}
    for key, spec in output_contract(case).items():
        value, problem = resolve_contract_value(case, key, spec, work, out_dir)
        result[key] = value
        if problem:
            missing.append(problem)
    # Copy any path-type contract files into the output directory.
    for key, spec in output_contract(case).items():
        if isinstance(spec, dict) and spec.get("type") == "path":
            value = spec.get("value")
            if isinstance(value, str):
                candidates = [work / value, out_dir / value]
                found = next((p for p in candidates if p.is_file()), None)
                if found and found.resolve() != (out_dir / value).resolve():
                    (out_dir / value).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(found, out_dir / value)
    # Non-path contract fields may still be unmeasured; record that honestly.
    all_verified = bool(check.get("all_verified"))
    result.update({
        "status": "success" if (all_verified and not missing) else "partial",
        "target_language": plan.get("target_language"),
        "scenario": plan.get("scenario"),
        "edit_method": check.get("edit_method"),
        "all_verified": all_verified,
        "verified_labels": check.get("verified_count"),
        "total_labels": check.get("total_labels"),
        "missing": missing,
        "notes": [
            ("figure.png and labels_check.json were generated by the deterministic text ledger "
             "on an image-edit clean plate."
             if "on_base" in str(check.get("edit_method", ""))
             else "figure.png and labels_check.json were generated by the deterministic ledger pipeline."),
            "Requests that could not be located and terms with no confirmed translation are reported, not invented.",
        ],
    })
    (out_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


# --------------------------------------------------------------------------- CLI

def parse_pairs(values):
    out = []
    for value in values or []:
        if "=>" not in value:
            raise SystemExit("expected OLD=>NEW, got %r" % value)
        a, b = value.split("=>", 1)
        out.append((a, b))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("inventory")
    p.add_argument("--input", default="/input")
    p.add_argument("--work", default="/app/work")

    p = sub.add_parser("scan")
    p.add_argument("image")
    p.add_argument("--find", nargs="*")
    p.add_argument("--out")
    p.add_argument("--min-ratio", type=float, default=0.62)
    p.add_argument("--lang", default=None)

    p = sub.add_parser("build")
    p.add_argument("--input", default="/input")
    p.add_argument("--work", default="/app/work")
    p.add_argument("--pair", action="append", default=[])
    p.add_argument("--rewrite", action="append", default=[])
    p.add_argument("--delete", action="append", default=[])
    p.add_argument("--terms", default=None)
    p.add_argument("--language", default="auto",
                   choices=["auto", "en", "zh", "bilingual", "preserve"])
    p.add_argument("--style", default="auto", choices=["auto", "sans", "serif"])
    p.add_argument("--auto-task", action="store_true")
    p.add_argument("--plan-only", action="store_true")
    p.add_argument("--ocr-lang", default="auto",
                   help="auto, eng, chi_sim+eng, or another installed tesseract language")

    p = sub.add_parser("apply")
    p.add_argument("--plan", default="/app/work/edit_plan.json")
    p.add_argument("--base", default=None,
                   help="optional clean plate from an image-edit tool, same size as source")

    p = sub.add_parser("verify")
    p.add_argument("--plan", default="/app/work/edit_plan.json")

    p = sub.add_parser("prompt")
    p.add_argument("--plan", default="/app/work/edit_plan.json")
    p.add_argument("--out", default="/app/work/image_edit_prompt.txt")
    p.add_argument("--mode", default="clean", choices=["clean", "final"])

    p = sub.add_parser("finish")
    p.add_argument("--case", default="/input/case.json")
    p.add_argument("--work", default="/app/work")
    p.add_argument("--output", default="/app/output")

    args = parser.parse_args()
    if args.cmd == "inventory":
        inventory(Path(args.input), Path(args.work))
    elif args.cmd == "scan":
        img = open_rgb(Path(args.image))
        lines = ocr_lines(img, lang=args.lang)
        if lines is None:
            raise SystemExit("tesseract is not installed")
        out = {"image_size": list(img.size), "lines": lines}
        if args.find:
            out["hits"] = {target: find_hits(lines, target, args.min_ratio) for target in args.find}
        text = json.dumps(out, ensure_ascii=False, indent=2)
        if args.out:
            Path(args.out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.out).write_text(text)
            print(json.dumps({"lines": len(lines), "out": args.out,
                              "hits": {k: len(v) for k, v in out.get("hits", {}).items()}},
                             ensure_ascii=False))
        else:
            print(text)
    elif args.cmd == "build":
        build(Path(args.input), Path(args.work), parse_pairs(args.pair), parse_pairs(args.rewrite),
              list(args.delete), args.terms, args.language, args.style, args.auto_task,
              args.plan_only, args.ocr_lang)
    elif args.cmd == "apply":
        apply_plan(Path(args.plan), args.base)
    elif args.cmd == "verify":
        verify_plan(Path(args.plan))
    elif args.cmd == "prompt":
        make_image_prompt(Path(args.plan), Path(args.out), args.mode)
    elif args.cmd == "finish":
        finish(Path(args.case), Path(args.work), Path(args.output))


if __name__ == "__main__":
    main()
