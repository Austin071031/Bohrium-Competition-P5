#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Apply a supplied presentation template without inventing scientific content.

v1.3.0 content compilation: prepare extracts every material and lands a full
autopilot fallback deck early; the Agent reads the real sources and writes a
slide_plan.json; compile validates the plan (schema + verbatim numbers +
resolved evidence + figure registry) and compiles it byte-faithfully into the
template. Rejected plans never overwrite the fallback deck (exit 2).

Python 3.9+, standard library only. Reads /input at run time. examples/mini is
not a case and is never copied into a deck.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import posixpath
import re
import shutil
import struct
import subprocess
import tempfile
import time
import zipfile
import zlib
from pathlib import Path

SKILL_VERSION = "1.3.0"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
C_NS = "http://schemas.openxmlformats.org/drawingml/2006/chart"
EMU = 12700
BODY_FLOOR = 1400
TITLE_FLOOR = 2000
CHROME = {"ftr", "dt", "sldNum", "hdr"}
TITLE_PH = {"title", "ctrTitle"}
BODY_PH = {"body", "subTitle", "obj"}
NUM_RE = re.compile(r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][+-]?\d+)?")
FIG_RE = re.compile(r"(?:图|表|Figure|Table|Fig\.?)\s*([0-9]+)", re.I)
PH_RE = re.compile(
    r"click to add|click to edit|单击此处|点击此处|点击添加|添加标题|添加文本|添加副标题|"
    r"在此输入|在此处|标题文本|正文文本|lorem ipsum|placeholder|待填写|示例文字|"
    r"your title|your text|title here|text here|请输入|内容标题|内容文本|\{\{.+?\}\}",
    re.I,
)
BLOCK_RE = re.compile(
    r"<p:(sp|pic|graphicFrame|cxnSp)\b[^>]*>|</p:(sp|pic|graphicFrame|cxnSp)>"
)
SKIP_NAMES = {"case.json", "task.json", "task.md", "instruction.md", "TASK.md", "SKILL.md"}


def skill_root() -> Path:
    return Path(__file__).resolve().parents[1]


def read_text(path: Path) -> str:
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_json(path: Path, obj: object) -> None:
    write_text(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def load_json(path: Path) -> object:
    return json.loads(read_text(path))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def esc(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def which(names: list[str]) -> str | None:
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    return None


def is_example(path: Path) -> bool:
    if "examples" in path.parts or path.name.startswith("EXAMPLE"):
        return True
    try:
        head = path.read_text(encoding="utf-8", errors="ignore")[:400]
    except OSError:
        return False
    return "EXAMPLE ONLY" in head or "不是正式案例" in head


def iter_files(root: Path) -> list[Path]:
    files = []
    for path in root.rglob("*"):
        if path.is_file() and not is_example(path) and "__pycache__" not in path.parts:
            files.append(path)
    files.sort(key=lambda item: item.as_posix())
    return files


def find_named(root: Path, names: tuple[str, ...]) -> Path | None:
    for name in names:
        path = root / name
        if path.is_file():
            return path
    found = [path for name in names for path in root.rglob(name) if path.is_file() and not is_example(path)]
    found.sort(key=lambda path: (len(path.relative_to(root).parts), path.as_posix()))
    return found[0] if found else None


def ensure_dir(preferred: Path, fallback: Path) -> Path:
    try:
        preferred.mkdir(parents=True, exist_ok=True)
        probe = preferred / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return preferred
    except OSError:
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def find_input(explicit: str | None) -> Path:
    if explicit:
        path = Path(explicit)
        if not path.is_dir():
            raise SystemExit(f"输入目录不存在：{path}")
        return path
    for candidate in (Path("/input"), Path("/app/input"), Path("input")):
        if candidate.is_dir():
            return candidate
    raise SystemExit("没有找到输入目录。请传入 --input，或提供 /input。")


def as_int(value: object) -> int | None:
    if isinstance(value, bool) or value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    match = re.search(r"\d+", str(value))
    return int(match.group(0)) if match else None


def case_id_of(case: dict) -> str:
    for key in ("case_id", "caseId", "id"):
        value = case.get(key)
        if isinstance(value, str) and value.strip() and value.strip() not in {"案例标识"}:
            return value.strip()
    return ""


def language_of(case: dict, task: str) -> str:
    raw = str(case.get("language") or case.get("lang") or "").lower()
    if raw.startswith("en"):
        return "en"
    if raw.startswith("zh") or raw in {"cn", "chinese"}:
        return "zh"
    if re.search(r"\benglish\b|英文", task, re.I) and "中文" not in task:
        return "en"
    return "zh"


def slide_bounds(case: dict, task: str) -> dict[str, int | None]:
    exact = None
    low = None
    high = None
    for key in ("slide_count", "slides", "n_slides", "page_count", "pages"):
        exact = as_int(case.get(key))
        if exact:
            break
    for key in ("min_slides", "min_pages"):
        low = as_int(case.get(key))
        if low:
            break
    for key in ("max_slides", "max_pages"):
        high = as_int(case.get(key))
        if high:
            break
    span = re.search(r"(\d+)\s*[-–~到至]\s*(\d+)\s*(?:页|张|slides?)", task, re.I)
    if span:
        low = low or int(span.group(1))
        high = high or int(span.group(2))
    most = re.search(r"(?:不超过|最多|至多|at most|no more than)\s*(\d+)", task, re.I)
    if most:
        high = high or int(most.group(1))
    least = re.search(r"(?:至少|不少于|at least)\s*(\d+)", task, re.I)
    if least:
        low = low or int(least.group(1))
    if exact is None and low and high and low == high:
        exact = low
    if exact is None and not span and not most and not least:
        one = re.search(r"(\d+)\s*(?:页|张)\b", task) or re.search(r"\b(\d+)\s+slides?\b", task, re.I)
        if one:
            exact = int(one.group(1))
    if exact:
        exact = max(1, min(exact, 40))
    if high:
        high = max(1, min(high, 40))
    if low:
        low = max(1, min(low, 40))
    return {"exact": exact, "min": low, "max": high}


def brief_of(case: dict, task: str, slide_count_requested: int | None) -> dict[str, object]:
    """Read audience and duration as design references for the plan author.

    v1.3.0: the brief is recorded in slides.json/result.json and handed to the
    Agent, but it never deletes or moves lines that physically fit on a page.
    The former per-slide line cap (cap_page_lines) was removed: it pushed
    fitting evidence into notes and lost page-level substance.
    """
    minutes = as_int(case.get("minutes"))
    if minutes is None:
        minutes = as_int(case.get("duration"))
    if minutes is None:
        match = re.search(r"(\d+(?:\.\d+)?)\s*(?:分钟|min(?:ute)?s?)", task, re.I)
        if match:
            try:
                minutes = int(round(float(match.group(1))))
            except ValueError:
                minutes = None
    haystack = " ".join([
        str(case.get("audience") or ""),
        str(case.get("listeners") or ""),
        task,
    ])
    audience = None
    if re.search(r"科普|非专业|公众|大众|public\b|lay(?:man|people)?|general audience", haystack, re.I):
        audience = "lay"
    elif re.search(r"组会|同行|专家|评审|expert\b|peer\b", haystack, re.I):
        audience = "expert"
    return {
        "audience": audience,
        "minutes": minutes,
        "slide_count_requested": slide_count_requested,
    }


def null_brief() -> dict[str, object]:
    return {"audience": None, "minutes": None, "slide_count_requested": None}


def read_zip(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def write_zip(path: Path, parts: dict[str, bytes]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    names = sorted(parts)
    if "[Content_Types].xml" in names:
        names.remove("[Content_Types].xml")
        names.insert(0, "[Content_Types].xml")
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in names:
            # Fixed timestamp: the same plan must compile to byte-identical decks.
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            archive.writestr(info, parts[name])


def xml_of(parts: dict[str, bytes], name: str) -> str:
    return parts.get(name, b"").decode("utf-8", "replace")


def parse_rels(xml: str) -> list[dict[str, str]]:
    rels = []
    for match in re.finditer(r"<Relationship\b([^>]*)/?>", xml):
        rels.append(dict(re.findall(r'([A-Za-z]+)="([^"]*)"', match.group(1))))
    return rels


def rels_xml(rels: list[tuple[str, str, str]]) -> str:
    body = "".join(
        f'<Relationship Id="{rid}" Type="{rel_type}" Target="{target}"/>'
        for rid, rel_type, target in rels
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{REL_NS}">{body}</Relationships>'
    )


def resolve_target(owner: str, target: str) -> str:
    """Resolve a relationship target. Targets are relative to the part, not the _rels file."""
    if target.startswith("/"):
        return target.lstrip("/")
    base = posixpath.dirname(owner)
    if posixpath.basename(base) == "_rels":
        base = posixpath.dirname(base)
    return posixpath.normpath(posixpath.join(base, target))


def iter_blocks(xml: str) -> list[tuple[int, int, str, str]]:
    stack: list[tuple[str, int]] = []
    found = []
    for match in BLOCK_RE.finditer(xml):
        if match.group(0).startswith("</"):
            name = match.group(2)
            while stack and stack[-1][0] != name:
                stack.pop()
            if not stack:
                continue
            _, start = stack.pop()
            if not stack:
                found.append((start, match.end(), xml[start:match.end()], name))
        else:
            stack.append((match.group(1), match.start()))
    return found


def ph_info(block: str) -> dict[str, str] | None:
    match = re.search(r"<p:ph\b([^>]*)/?>", block)
    if not match:
        return None
    attrs = dict(re.findall(r'([A-Za-z]+)="([^"]*)"', match.group(1)))
    attrs.setdefault("type", "body")
    return attrs


def _attr(tag: str, name: str) -> int | None:
    match = re.search(rf'\b{name}="(-?\d+)"', tag)
    return int(match.group(1)) if match else None


def xfrm_of(block: str) -> tuple[int, int, int, int] | None:
    off = re.search(r"<a:off\b[^>]*/?>", block)
    ext = re.search(r"<a:ext\b[^>]*/?>", block)
    if not off or not ext:
        return None
    x, y = _attr(off.group(0), "x"), _attr(off.group(0), "y")
    cx, cy = _attr(ext.group(0), "cx"), _attr(ext.group(0), "cy")
    if None in (x, y, cx, cy):
        return None
    return x, y, cx, cy


def set_xfrm(block: str, box: tuple[int, int, int, int]) -> str:
    x, y, cx, cy = box
    if "<a:xfrm" not in block:
        return block
    def repl_off(match: re.Match[str]) -> str:
        tag = match.group(0)
        tag = re.sub(r'\bx="-?\d+"', f'x="{x}"', tag)
        tag = re.sub(r'\by="-?\d+"', f'y="{y}"', tag)
        return tag
    def repl_ext(match: re.Match[str]) -> str:
        tag = match.group(0)
        tag = re.sub(r'\bcx="\d+"', f'cx="{cx}"', tag)
        tag = re.sub(r'\bcy="\d+"', f'cy="{cy}"', tag)
        return tag
    block = re.sub(r"<a:off\b[^>]*/>", repl_off, block, count=1)
    block = re.sub(r"<a:ext\b[^>]*/>", repl_ext, block, count=1)
    return block


def insets_of(block: str) -> tuple[int, int, int, int]:
    body = re.search(r"<a:bodyPr\b([^>]*)/?>", block)
    attrs = dict(re.findall(r'([A-Za-z]+)="([^"]*)"', body.group(1))) if body else {}
    def num(key: str, default: int) -> int:
        try:
            return int(attrs[key])
        except (KeyError, ValueError):
            return default
    return num("lIns", 91440), num("tIns", 45720), num("rIns", 91440), num("bIns", 45720)


def font_size_of(block: str, default: int) -> int:
    match = re.search(r'\bsz="(\d+)"', block)
    return int(match.group(1)) if match else default


def paragraph_lines(block: str, skip_placeholder: bool = False) -> list[str]:
    lines = []
    for para in re.findall(r"<a:p\b[^>]*>.*?</a:p>", block, flags=re.S):
        parts = re.findall(r"<a:t(?:\s[^>]*)?>(.*?)</a:t>", para, flags=re.S)
        line = "".join(html.unescape(part) for part in parts).strip()
        if line and not (skip_placeholder and PH_RE.search(line)):
            lines.append(line)
    return lines


def set_run_size(paragraph: str, size: int | None) -> str:
    if size is None:
        return paragraph
    if re.search(r"<a:rPr\b[^>]*\bsz=\"\d+\"", paragraph):
        return re.sub(r'(<a:rPr\b[^>]*\bsz=")\d+(")', rf"\g<1>{size}\g<2>", paragraph, count=1)
    if "<a:rPr" in paragraph:
        return paragraph.replace("<a:rPr", f'<a:rPr sz="{size}"', 1)
    return paragraph.replace("<a:r>", f'<a:r><a:rPr sz="{size}"/>', 1)


def set_paragraph_text(paragraph: str, text: str, size: int | None) -> str:
    paragraph = set_run_size(paragraph, size)
    matches = list(re.finditer(r"(<a:t(?:\s[^>]*)?>)(.*?)(</a:t>)", paragraph, flags=re.S))
    if not matches:
        return paragraph.replace("</a:p>", f"<a:r><a:t>{esc(text)}</a:t></a:r></a:p>", 1)
    pieces = []
    last = 0
    first = True
    for match in matches:
        pieces.append(paragraph[last:match.start()])
        pieces.append(match.group(1) + (esc(text) if first else "") + match.group(3))
        first = False
        last = match.end()
    pieces.append(paragraph[last:])
    return "".join(pieces)


def set_paragraph_spacing(paragraph: str, factor: float) -> str:
    spacing = f'<a:lnSpc><a:spcPct val="{int(round(factor * 100000))}"/></a:lnSpc>'
    paragraph = re.sub(r"<a:lnSpc\b[^>]*/>", "", paragraph)
    paragraph = re.sub(r"<a:lnSpc\b.*?</a:lnSpc>", "", paragraph, flags=re.S)
    open_tag = re.search(r"<a:pPr\b[^>]*>", paragraph)
    if open_tag:
        return paragraph[:open_tag.end()] + spacing + paragraph[open_tag.end():]
    self_closed = re.search(r"<a:pPr\b[^>]*/>", paragraph)
    if self_closed:
        return paragraph[:self_closed.start()] + self_closed.group(0)[:-2] + f">{spacing}</a:pPr>" + paragraph[self_closed.end():]
    start = re.search(r"<a:p\b[^>]*>", paragraph)
    if start:
        return paragraph[:start.end()] + f"<a:pPr>{spacing}</a:pPr>" + paragraph[start.end():]
    return paragraph


def set_shape_lines(block: str, lines: list[str], size: int | None, ln_spc: float | None = None) -> str:
    if "AlternateContent" in block:
        # shortcut: Choice/Fallback pairs stay intact, upgrade when a template stores the only copy of a claim inside AlternateContent
        match = re.search(r"(<a:t(?:\s[^>]*)?>)(.*?)(</a:t>)", block, flags=re.S)
        if not match:
            return block
        shown = " ".join(lines)
        return block[:match.start()] + match.group(1) + esc(shown) + match.group(3) + block[match.end():]
    paras = list(re.finditer(r"<a:p\b[^>]*>.*?</a:p>", block, flags=re.S))
    if not paras:
        return block
    proto = paras[0].group(0)
    built = [set_paragraph_text(proto, line, size) for line in (lines or [""])]
    if ln_spc is not None:
        built = [set_paragraph_spacing(para, ln_spc) for para in built]
    return block[:paras[0].start()] + "".join(built) + block[paras[-1].end():]


def char_width(ch: str, size: int) -> float:
    em = size / 100 * EMU
    return em if ord(ch) > 127 else em * 0.55


def text_fits(lines: list[str], box: tuple[int, int, int, int] | None, insets: tuple[int, int, int, int], size: int, line_h_factor: float = 1.35) -> bool:
    if box is None:
        return True
    _, _, cx, cy = box
    left, top, right, bottom = insets
    width = cx - left - right
    height = cy - top - bottom
    if width <= 0 or height <= 0:
        return True
    line_h = size / 100 * EMU * line_h_factor
    used = 0.0
    for line in lines:
        if line == "":
            used += line_h
            continue
        rows = 1
        acc = 0.0
        for ch in line:
            width_ch = char_width(ch, size)
            if acc + width_ch > width and acc > 0:
                rows += 1
                acc = width_ch
            else:
                acc += width_ch
        used += rows * line_h
    return used <= height + line_h * 0.05


def fit_lines(lines: list[str], box: tuple[int, int, int, int] | None, insets: tuple[int, int, int, int], original: int, floor: int) -> tuple[list[str], list[str], int | None, bool, float]:
    # Stage 1: keep the original size and tighten line spacing before shrinking the font.
    for factor in (1.35, 1.20, 1.05):
        if text_fits(lines, box, insets, original, factor):
            return lines, [], None, False, factor
    # Stage 2: shrink the font (90%, then 80%), never below floor, at default spacing.
    ladder = []
    for mult in (0.9, 0.8):
        size = max(floor, int(original * mult))
        if size not in ladder:
            ladder.append(size)
    if floor not in ladder:
        ladder.append(floor)
    for size in ladder:
        if text_fits(lines, box, insets, size, 1.35):
            return lines, [], None if size == original else size, False, 1.35
    # Stage 3: keep the lines that fit and overflow the rest to notes.
    chosen = ladder[-1]
    kept: list[str] = []
    for index in range(1, len(lines) + 1):
        if text_fits(lines[:index], box, insets, chosen, 1.35):
            kept = lines[:index]
        else:
            break
    unresolved = False
    if not kept and lines:
        kept = lines[:1]
        unresolved = True
    return kept, lines[len(kept):], None if chosen == original else chosen, unresolved, 1.35


def contain(box: tuple[int, int, int, int], width: int, height: int) -> tuple[int, int, int, int]:
    x, y, bw, bh = box
    if width <= 0 or height <= 0 or bw <= 0 or bh <= 0:
        return box
    scale = min(bw / width, bh / height)
    fitted_w = max(1, int(width * scale))
    fitted_h = max(1, int(height * scale))
    return x + (bw - fitted_w) // 2, y + (bh - fitted_h) // 2, fitted_w, fitted_h


def image_size(data: bytes) -> tuple[int, int] | None:
    if data.startswith(b"\x89PNG") and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if data.startswith(b"\xff\xd8"):
        index = 2
        while index + 8 < len(data):
            if data[index] != 0xFF:
                break
            marker = data[index + 1]
            size = struct.unpack(">H", data[index + 2:index + 4])[0]
            if marker in {0xC0, 0xC1, 0xC2} and index + 9 <= len(data):
                height, width = struct.unpack(">HH", data[index + 5:index + 9])
                return width, height
            index += 2 + size
    return None


def rel_luminance(hex_color: str) -> float:
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    def linear(channel: float) -> float:
        return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
    red, green, blue = (linear(channel) for channel in channels)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(foreground: str, background: str) -> float:
    light = max(rel_luminance(foreground), rel_luminance(background))
    dark = min(rel_luminance(foreground), rel_luminance(background))
    return (light + 0.05) / (dark + 0.05)


def readable_pair(colors: dict[str, str]) -> tuple[str, str, float]:
    foreground = colors.get("dk1", "102040")
    background = colors.get("lt1", "F7F5F2")
    best = (foreground, background, contrast_ratio(foreground, background))
    for fg_key, bg_key in (("dk1", "lt1"), ("dk2", "lt1"), ("lt1", "dk1"), ("dk1", "lt2")):
        fg = colors.get(fg_key)
        bg = colors.get(bg_key)
        if not fg or not bg or len(fg) != 6 or len(bg) != 6:
            continue
        ratio = contrast_ratio(fg, bg)
        if ratio > best[2]:
            best = (fg, bg, ratio)
    return best


def number_in_text(token: str, text: str) -> bool:
    needle = token.replace(",", "")
    haystack = text.replace(",", "")
    return re.search(r"(?<![\d.])" + re.escape(needle) + r"(?![\d.])", haystack) is not None


def visible_numbers(text: str) -> list[str]:
    return NUM_RE.findall(text)


def slide_names(parts: dict[str, bytes]) -> list[str]:
    presentation = xml_of(parts, "ppt/presentation.xml")
    rels = {item.get("Id"): item.get("Target", "") for item in parse_rels(xml_of(parts, "ppt/_rels/presentation.xml.rels"))}
    names = []
    for match in re.finditer(r"<p:sldId\b[^>]*/>", presentation):
        rid = re.search(r'\br:id="(rId\d+)"', match.group(0))
        if not rid:
            continue
        target = rels.get(rid.group(1), "")
        if "slide" not in target:
            continue
        names.append(target if target.startswith("ppt/") else "ppt/" + target.lstrip("./"))
    if names:
        return names
    found = [name for name in parts if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)]
    return sorted(found, key=lambda name: int(re.search(r"(\d+)", name).group(1)))


def layout_target(parts: dict[str, bytes], slide_name: str) -> str | None:
    number = re.search(r"slide(\d+)\.xml", slide_name)
    if not number:
        return None
    rel_name = f"ppt/slides/_rels/slide{number.group(1)}.xml.rels"
    for rel in parse_rels(xml_of(parts, rel_name)):
        if rel.get("Type", "").endswith("/slideLayout"):
            return resolve_target(rel_name, rel.get("Target", ""))
    return None


def theme_facts(parts: dict[str, bytes]) -> dict[str, object]:
    themes = [name for name in parts if name.startswith("ppt/theme/") and name.endswith(".xml")]
    fonts: dict[str, str] = {}
    colors: dict[str, str] = {}
    for name in themes:
        xml = xml_of(parts, name)
        major = re.search(r"<a:majorFont>(.*?)</a:majorFont>", xml, flags=re.S)
        minor = re.search(r"<a:minorFont>(.*?)</a:minorFont>", xml, flags=re.S)
        for label, block in (("major", major.group(1) if major else ""), ("minor", minor.group(1) if minor else "")):
            latin = re.search(r'<a:latin[^>]*typeface="([^"]*)"', block)
            east = re.search(r'<a:ea[^>]*typeface="([^"]*)"', block)
            if latin:
                fonts[f"{label}_latin"] = latin.group(1)
            if east:
                fonts[f"{label}_ea"] = east.group(1)
        scheme = re.search(r"<a:clrScheme\b[^>]*>(.*?)</a:clrScheme>", xml, flags=re.S)
        if scheme:
            for color in re.finditer(r"<a:(dk1|lt1|dk2|lt2|accent\d|hlink|folHlink)>.*?<a:srgbClr val=\"([0-9A-Fa-f]{6})\"", scheme.group(1), flags=re.S):
                colors[color.group(1)] = color.group(2).upper()
    presentation = xml_of(parts, "ppt/presentation.xml")
    tag = re.search(r"<p:sldSz\b[^>]*/?>", presentation)
    size = None
    if tag:
        cx = re.search(r'\bcx="(\d+)"', tag.group(0))
        cy = re.search(r'\bcy="(\d+)"', tag.group(0))
        if cx and cy:
            size = [int(cx.group(1)), int(cy.group(1))]
    layouts = []
    for name in sorted(item for item in parts if re.fullmatch(r"ppt/slideLayouts/slideLayout\d+\.xml", item)):
        xml = xml_of(parts, name)
        title = re.search(r'<p:cSld[^>]*name="([^"]*)"', xml)
        phs = []
        for _, _, block, _ in iter_blocks(xml):
            info = ph_info(block)
            if info:
                phs.append({"type": info.get("type", "body"), "idx": info.get("idx", ""), "box": xfrm_of(block)})
        layouts.append({"part": name, "name": title.group(1) if title else "", "placeholders": phs})
    masters = []
    for name in sorted(item for item in parts if re.fullmatch(r"ppt/slideMasters/slideMaster\d+\.xml", item)):
        xml = xml_of(parts, name)
        title = re.search(r'<p:cSld[^>]*name="([^"]*)"', xml)
        masters.append({"part": name, "name": title.group(1) if title else ""})
    return {
        "themes": themes,
        "fonts": fonts,
        "colors": colors,
        "size": size,
        "layouts": layouts,
        "masters": masters,
        "theme_sha256": {name: sha256_bytes(parts[name]) for name in themes},
        "master_sha256": {item["part"]: sha256_bytes(parts[item["part"]]) for item in masters},
        "layout_sha256": {item["part"]: sha256_bytes(parts[item["part"]]) for item in layouts},
    }


def installed_font(name: str) -> bool | None:
    binary = which(["fc-list"])
    if not binary or not name:
        return None
    proc = subprocess.run([binary, name, "family"], capture_output=True, text=True, check=False)
    return name.lower() in proc.stdout.lower()


def split_sentences(text: str) -> list[tuple[str, str]]:
    rows = []
    page = ""
    for line_no, raw in enumerate(text.splitlines(), start=1):
        marker = re.fullmatch(r"\[\[page (\d+)\]\]", raw.strip())
        if marker:
            page = marker.group(1)
            continue
        line = re.sub(r"^#+\s*", "", raw).strip()
        if not line:
            continue
        bits = re.split(r"(?<=[。！？；])\s*", line)
        for bit in bits:
            for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])", bit):
                sentence = sentence.strip(" \t-•")
                if len(sentence) < 12 or PH_RE.search(sentence):
                    continue
                locator = f"p{page}:L{line_no}" if page else f"L{line_no}"
                rows.append((locator, sentence))
    return rows


def file_text(path: Path) -> tuple[str, str]:
    suffix = path.suffix.lower()
    if suffix in {".md", ".txt", ".csv", ".tsv"}:
        return read_text(path), "text"
    if suffix == ".json" and path.name not in SKIP_NAMES:
        return read_text(path), "json"
    if suffix == ".docx":
        try:
            with zipfile.ZipFile(path) as archive:
                root = archive.read("word/document.xml").decode("utf-8", "replace")
            lines = re.findall(r"<w:t(?:\s[^>]*)?>(.*?)</w:t>", root)
            return html.unescape("".join(lines)), "docx"
        except (zipfile.BadZipFile, KeyError, OSError) as exc:
            return "", f"docx 读取失败：{exc}"
    if suffix == ".pdf":
        binary = which(["pdftotext"])
        if not binary:
            return "", "没有 pdftotext，PDF 未抽出文字。"
        proc = subprocess.run([binary, "-layout", str(path), "-"], capture_output=True, check=False)
        text = proc.stdout.decode("utf-8", "replace")
        if text.strip():
            pages = text.split("\f")
            marked = []
            for index, page in enumerate(pages, start=1):
                marked.append(f"[[page {index}]]")
                marked.append(page)
            return "\n".join(marked), "pdftotext"
        ocr = which(["tesseract"])
        render = which(["pdftoppm"])
        if not ocr or not render:
            return "", "PDF 没有文本层，且不能 OCR。"
        # v1.3.0: OCR every page, not just the first three, under a 120 s budget.
        deadline = time.monotonic() + 120
        with tempfile.TemporaryDirectory() as tmp:
            prefix = str(Path(tmp) / "page")
            try:
                subprocess.run(
                    [render, "-png", "-r", "150", str(path), prefix],
                    check=False, capture_output=True, timeout=max(5, int(deadline - time.monotonic())),
                )
            except subprocess.TimeoutExpired:
                return "", "ocr-render-timeout：扫描 PDF 渲染超时，未抽出文字。"
            pages = sorted(Path(tmp).glob("page*.png"))
            chunks = []
            done = 0
            for image in pages:
                remaining = deadline - time.monotonic()
                if remaining <= 1:
                    break
                try:
                    got = subprocess.run(
                        [ocr, str(image), "stdout", "-l", "chi_sim+eng"],
                        capture_output=True, check=False, timeout=max(1, int(remaining)),
                    )
                except subprocess.TimeoutExpired:
                    break
                done += 1
                chunks.append(f"[[page {done}]]")
                chunks.append(got.stdout.decode("utf-8", "replace"))
        if done == len(pages) and pages:
            return "\n".join(chunks), "ocr-all-pages"
        return "\n".join(chunks), f"ocr-all-pages-timeout({done}/{len(pages)})"
    return "", ""


def collect_sources(input_dir: Path) -> tuple[list[dict], list[str], list[dict], list[dict], list[tuple[str, str]]]:
    """Return (sentence rows, gaps, images, extraction notes, per-file texts).

    v1.3.0 also returns the full marked-up text of every material so prepare
    can write source_text.md and the corpus without extracting PDFs twice.
    """
    rows: list[dict] = []
    gaps: list[str] = []
    images: list[dict] = []
    extracts: list[dict] = []
    texts: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for path in iter_files(input_dir):
        rel = path.relative_to(input_dir).as_posix()
        if path.name in SKIP_NAMES or path.suffix.lower() in {".pptx", ".potx"}:
            continue
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".tif", ".tiff", ".bmp", ".emf", ".wmf", ".svg"}:
            images.append({"path": rel, "abs": str(path), "bytes": path.stat().st_size, "suffix": path.suffix.lower()})
            continue
        text, note = file_text(path)
        extracts.append({"path": rel, "extractor": note or "text", "chars": len(text)})
        if path.suffix.lower() == ".pdf" and not text.strip():
            gaps.append(f"{rel}：{note or '未抽出文字'}")
            continue
        if not text and note:
            gaps.append(f"{rel}：{note}")
            continue
        texts.append((rel, text))
        for locator, sentence in split_sentences(text):
            key = (rel, sentence)
            if key in seen:
                continue
            seen.add(key)
            rows.append({
                "path": rel,
                "locator": locator,
                "quote": sentence,
                "figures": FIG_RE.findall(sentence),
            })
    for image in images:
        label = re.search(r"(?:fig(?:ure)?|表|图|table)[^\d]*(\d+)", Path(image["path"]).stem, re.I)
        image["figure"] = label.group(1) if label else ""
    return rows, gaps, images, extracts, texts


def classify_role(text: str) -> str:
    if FIG_RE.search(text):
        return "figure"
    if re.search(r"局限|限制|不足|不能外推|limitation", text, re.I):
        return "limit"
    if re.search(r"方法|纳入|排除|随机|步骤|Materials and Methods|\bMethods?\b", text, re.I):
        return "method"
    if re.search(r"结论|因此|表明|conclusion", text, re.I) and not NUM_RE.search(text):
        return "close"
    if re.search(r"问题|目的|旨在|背景|objective|\bquestion\b", text, re.I):
        return "question"
    if NUM_RE.search(text) or re.search(r"结果|\bResults?\b", text, re.I):
        return "result"
    return "question"


def paper_title(case: dict, rows: list[dict]) -> str:
    raw = case.get("title") or case.get("paper_title")
    if isinstance(raw, str) and raw.strip():
        return raw.strip()
    for row in rows:
        if len(row["quote"]) <= 40:
            return row["quote"]
    return rows[0]["quote"][:40] if rows else "未命名材料"


def match_source(text: str, rows: list[dict]) -> list[dict]:
    hits = []
    compact = re.sub(r"\s+", "", text)
    for row in rows:
        quote = re.sub(r"\s+", "", row["quote"])
        if compact and (compact in quote or quote in compact):
            hits.append(row)
            continue
        numbers = visible_numbers(text)
        if numbers and all(number_in_text(token, row["quote"]) for token in numbers) and len(compact) > 8:
            if compact[:8] in quote or any(token in row["quote"] for token in FIG_RE.findall(text)):
                hits.append(row)
    return hits


def plans_from_sources(case: dict, task: str, rows: list[dict], images: list[dict]) -> list[dict]:
    labels = {
        "zh": {"question": "问题", "method": "方法", "result": "结果", "figure": "图表", "limit": "限制", "close": "结论"},
        "en": {"question": "Question", "method": "Methods", "result": "Results", "figure": "Figure", "limit": "Limits", "close": "Conclusion"},
    }[language_of(case, task)]
    groups: dict[str, list[dict]] = {key: [] for key in labels}
    used_images = set()
    for row in rows:
        role = classify_role(row["quote"])
        if role not in groups:
            role = "question"
        item = dict(row)
        item["role"] = role
        groups[role].append(item)
    for image in images:
        if not image.get("figure"):
            continue
        for row in groups["figure"]:
            if image["figure"] in row["figures"] and "image" not in row:
                row["image"] = image
                used_images.add(image["path"])
                break
    plans = [{
        "role": "title",
        "title": paper_title(case, rows),
        "lines": [],
        "notes": [],
        "evidence": [],
        "images": [],
        "charts": [],
        "tables": [],
    }]
    def add(role: str, items: list[dict]) -> None:
        bucket: list[dict] = []
        for item in items:
            bucket.append(item)
            if len(bucket) == 3:
                plans.append(plan_from_items(role, labels[role], bucket))
                bucket = []
        if bucket:
            plans.append(plan_from_items(role, labels[role], bucket))
    for role in ("question", "method", "result", "figure", "limit", "close"):
        add(role, groups[role])
    if len(plans) == 1 and rows:
        plans.append(plan_from_items("question", labels["question"], [dict(rows[0], role="question")]))
    return plans


def plan_from_items(role: str, title: str, items: list[dict]) -> dict:
    lines = []
    notes = []
    evidence = []
    images = []
    for item in items:
        lines.append(re.sub(r"\s+", " ", item["quote"]).strip())
        notes.append(f"{item['quote']} [{item['path']}:{item['locator']}]")
        evidence.append({"quote": item["quote"], "path": item["path"], "locator": item["locator"]})
        if item.get("image") and item["image"]["path"] not in {image["path"] for image in images}:
            images.append(item["image"])
    return {
        "role": role,
        "title": title,
        "lines": lines,
        "notes": notes,
        "evidence": evidence,
        "images": images,
        "charts": [],
        "tables": [],
    }


def deck_plans(parts: dict[str, bytes], source: str) -> list[dict]:
    plans = []
    for index, name in enumerate(slide_names(parts), start=1):
        xml = xml_of(parts, name)
        title: list[str] = []
        lines: list[str] = []
        for _, _, block, kind in iter_blocks(xml):
            if kind != "sp":
                continue
            info = ph_info(block)
            if info and info.get("type") in CHROME:
                continue
            text = paragraph_lines(block, skip_placeholder=True)
            if not text:
                continue
            if info and info.get("type") in TITLE_PH:
                title.extend(text)
            elif not title and not lines:
                title.extend(text[:1])
                lines.extend(text[1:])
            else:
                lines.extend(text)
        images = slide_media(parts, name)
        charts = []
        tables = []
        rel_name = rel_path(name)
        rels = parse_rels(xml_of(parts, rel_name))
        for _, _, block, kind in iter_blocks(xml):
            if kind == "graphicFrame" and "chart" in block:
                charts.append({"xml": block, "rels": rels, "owner": rel_name})
            elif kind == "graphicFrame" and "<a:tbl" in block:
                tables.append({"xml": block})
        blob = "\n".join(title + lines).strip()
        if not blob:
            continue
        if images or charts or FIG_RE.search(blob):
            role = "figure"
        elif not lines and not images:
            role = "title"
        else:
            role = "content"
        plans.append({
            "role": role,
            "title": title[0] if title else lines[0][:40],
            "lines": lines if title else lines[1:],
            "notes": [f"起始稿第 {index} 页 [{source}:slide {index}]"],
            "evidence": [{"quote": line, "path": source, "locator": f"slide {index}"} for line in ([title[0]] if title else []) + lines],
            "images": images,
            "charts": charts,
            "tables": tables,
            "source_parts": parts,
        })
    return plans


def rel_path(slide_name: str) -> str:
    number = re.search(r"slide(\d+)\.xml", slide_name)
    return f"ppt/slides/_rels/slide{number.group(1)}.xml.rels" if number else ""


def slide_media(parts: dict[str, bytes], slide_name: str) -> list[dict]:
    media = []
    for rel in parse_rels(xml_of(parts, rel_path(slide_name))):
        if not rel.get("Type", "").endswith("/image"):
            continue
        if rel.get("TargetMode") == "External":
            continue
        target = resolve_target(rel_path(slide_name), rel.get("Target", ""))
        data = parts.get(target)
        if not data:
            continue
        media.append({
            "path": target,
            "abs": "",
            "bytes": len(data),
            "data": data,
            "suffix": Path(target).suffix.lower(),
            "figure": "",
        })
    return media


def attach_evidence(plans: list[dict], rows: list[dict]) -> None:
    for plan in plans:
        blob = "\n".join([plan["title"], *plan["lines"]])
        for line in [plan["title"], *plan["lines"]]:
            for hit in match_source(line, rows):
                marker = {"quote": hit["quote"], "path": hit["path"], "locator": hit["locator"]}
                if marker not in plan["evidence"]:
                    plan["evidence"].append(marker)
                if hit["quote"] not in "\n".join(plan["notes"]):
                    plan["notes"].append(f"{hit['quote']} [{hit['path']}:{hit['locator']}]")
        for image in plan["images"]:
            if image.get("figure"):
                continue
            figures = FIG_RE.findall(blob)
            if len(figures) == 1:
                image["figure"] = figures[0]


def bind_loose_images(plans: list[dict], images: list[dict]) -> None:
    used = set()
    for plan in plans:
        figures = FIG_RE.findall("\n".join([plan["title"], *plan["lines"]]))
        if plan["images"] and len(figures) == 1:
            for image in plan["images"]:
                image.setdefault("figure", figures[0])
            continue
        for figure in figures:
            if any(image.get("figure") == figure for image in plan["images"]):
                continue
            for image in images:
                if image.get("figure") == figure and image["path"] not in used:
                    plan["images"].append(image)
                    used.add(image["path"])
                    break


def cap_plans(plans: list[dict], bounds: dict[str, int | None]) -> tuple[list[dict], list[str]]:
    notes: list[str] = []
    cap = bounds["exact"] or bounds["max"]
    while cap and len(plans) > cap and len(plans) > 1:
        extra = plans.pop()
        host = plans[-1]
        host["lines"].extend(extra["lines"])
        host["notes"].extend(extra["notes"])
        host["evidence"].extend(extra["evidence"])
        host["images"].extend(extra["images"])
        host["charts"].extend(extra["charts"])
        notes.append(f"超出页数上限，已把「{extra['title']}」并入上一页。")
    while (bounds["exact"] or 0) > len(plans):
        plans.append({
            "role": "gap",
            "title": "材料没有更多原句",
            "lines": ["材料里没有更多可单独成页的原句。"],
            "notes": ["这一页只为满足规定页数，没有新的测量值。"],
            "evidence": [],
            "images": [],
            "charts": [],
        })
        notes.append("页数不足，补了一页并写明没有更多原句。")
    for index, plan in enumerate(plans, start=1):
        plan["index"] = index
    return plans, notes


def resolve_pptx(input_dir: Path, case: dict, keys: tuple[str, ...]) -> Path | None:
    for key in keys:
        raw = case.get(key)
        if isinstance(raw, str) and raw.strip():
            path = Path(raw)
            if not path.is_absolute():
                path = input_dir / raw
            if path.is_file():
                return path
    return None


def placeholder_ratio(path: Path) -> float:
    try:
        parts = read_zip(path)
    except (zipfile.BadZipFile, OSError):
        return 0.0
    total = 0
    hits = 0
    for name in slide_names(parts):
        for _, _, block, kind in iter_blocks(xml_of(parts, name)):
            if kind != "sp":
                continue
            info = ph_info(block)
            if info and info.get("type") in CHROME:
                continue
            total += 1
            blob = "\n".join(paragraph_lines(block))
            raw = "".join(re.findall(r"<a:t(?:\s[^>]*)?>(.*?)</a:t>", block, flags=re.S))
            if PH_RE.search(html.unescape(raw)) or (info and info.get("type") in TITLE_PH | BODY_PH and not blob):
                hits += 1
    return hits / total if total else 0.0


def classify_decks(input_dir: Path, case: dict) -> tuple[Path | None, Path | None, list[str]]:
    notes: list[str] = []
    files = [path for path in iter_files(input_dir) if path.suffix.lower() in {".pptx", ".potx"}]
    template = resolve_pptx(input_dir, case, ("template", "template_path", "master", "master_path", "theme", "potx"))
    starting = resolve_pptx(input_dir, case, ("starting_deck", "source_deck", "draft", "deck_path"))
    if template and starting and template.resolve() == starting.resolve():
        starting = None
    if template or starting:
        remaining = [path for path in files if path not in {template, starting}]
        if template and not starting and len(remaining) == 1:
            starting = remaining[0]
        if starting and not template and len(remaining) == 1:
            template = remaining[0]
        return template, starting, notes
    if not files:
        return None, None, notes
    scored = []
    for path in files:
        name = path.name
        template_score = placeholder_ratio(path) * 5
        start_score = 0.0
        if re.search(r"template|模板|母版|master|theme", name, re.I):
            template_score += 5
        if re.search(r"start|draft|原稿|初稿|source|内容", name, re.I):
            start_score += 5
        try:
            count = len(theme_facts(read_zip(path))["layouts"])
        except (zipfile.BadZipFile, OSError):
            count = 0
        template_score += min(count, 6) * 0.2
        scored.append((template_score, start_score, path))
    scored.sort(key=lambda item: item[0], reverse=True)
    template = scored[0][2]
    if len(scored) > 1:
        others = sorted(scored[1:], key=lambda item: item[1], reverse=True)
        if placeholder_ratio(others[0][2]) < 0.5 or others[0][1] > 0:
            starting = others[0][2]
    notes.append(f"未指名模板，选用 {template.name}。")
    return template, starting, notes


def prototype_map(parts: dict[str, bytes]) -> dict[str, list[str]]:
    mapping: dict[str, list[str]] = {}
    for name in slide_names(parts):
        layout = layout_target(parts, name)
        if layout:
            mapping.setdefault(layout, []).append(name)
    return mapping


def layout_need(plan: dict) -> str:
    if plan["role"] == "title" and not plan["lines"] and not plan["images"]:
        return "title"
    if plan["images"] or plan["charts"] or plan["role"] == "figure":
        return "picture"
    return "content"


def layout_score(layout: dict, need: str) -> int:
    types = {item["type"] for item in layout["placeholders"]}
    if need == "title":
        return 4 if types & TITLE_PH else 0
    if need == "picture":
        return (5 if "pic" in types else 0) + (1 if types & TITLE_PH else 0)
    score = 0
    if types & TITLE_PH:
        score += 2
    if types & BODY_PH:
        score += 3
    return score


def choose_layout(layouts: list[dict], need: str, prototypes: dict[str, list[str]]) -> dict | None:
    ranked = sorted(layouts, key=lambda layout: (layout_score(layout, need), layout["part"] in prototypes), reverse=True)
    if not ranked or layout_score(ranked[0], need) == 0:
        return ranked[0] if ranked else None
    return ranked[0]


def next_rid(xml: str) -> str:
    ids = [int(item) for item in re.findall(r'Id="rId(\d+)"', xml)]
    return f"rId{max(ids) + 1 if ids else 1}"


def ensure_default(parts: dict[str, bytes], extension: str, content: str) -> None:
    xml = xml_of(parts, "[Content_Types].xml")
    if re.search(rf'Extension="{re.escape(extension)}"', xml):
        return
    parts["[Content_Types].xml"] = xml.replace(
        "</Types>",
        f'<Default Extension="{extension}" ContentType="{content}"/></Types>',
    ).encode("utf-8")


def ensure_override(parts: dict[str, bytes], part_name: str, content: str) -> None:
    xml = xml_of(parts, "[Content_Types].xml")
    token = f'PartName="/{part_name}"'
    if token in xml:
        return
    parts["[Content_Types].xml"] = xml.replace(
        "</Types>",
        f'<Override PartName="/{part_name}" ContentType="{content}"/></Types>',
    ).encode("utf-8")


def content_type_for(suffix: str) -> tuple[str, str]:
    table = {
        ".png": ("png", "image/png"),
        ".jpg": ("jpeg", "image/jpeg"),
        ".jpeg": ("jpeg", "image/jpeg"),
        ".gif": ("gif", "image/gif"),
        ".bmp": ("bmp", "image/bmp"),
        ".tif": ("tif", "image/tiff"),
        ".tiff": ("tiff", "image/tiff"),
        ".emf": ("emf", "image/x-emf"),
        ".wmf": ("wmf", "image/x-wmf"),
    }
    return table.get(suffix, ("bin", "application/octet-stream"))


def picture_xml(shape_id: int, rel_id: str, box: tuple[int, int, int, int], ph: dict[str, str] | None) -> str:
    x, y, cx, cy = box
    ph_xml = ""
    if ph is not None:
        idx = f' idx="{ph["idx"]}"' if ph.get("idx") else ""
        ph_xml = f'<p:ph type="pic"{idx}/>'
    return (
        "<p:pic><p:nvPicPr>"
        f'<p:cNvPr id="{shape_id}" name="Figure"/>'
        '<p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr>'
        f"<p:nvPr>{ph_xml}</p:nvPr></p:nvPicPr><p:blipFill>"
        f'<a:blip r:embed="{rel_id}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr>'
        f'<a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>'
    )


def fallback_shape(shape_id: int, box: tuple[int, int, int, int], lines: list[str], font: dict[str, str], color: str, size: int, ln_spc: float | None = None) -> str:
    x, y, cx, cy = box
    latin = esc(font.get("minor_latin") or font.get("major_latin") or "Liberation Sans")
    east = esc(font.get("minor_ea") or font.get("major_ea") or latin)
    spacing_prefix = f'<a:pPr><a:lnSpc><a:spcPct val="{int(round(ln_spc * 100000))}"/></a:lnSpc></a:pPr>' if ln_spc is not None else ""
    paragraphs = []
    for line in lines or [""]:
        paragraphs.append(
            "<a:p>" + spacing_prefix + "<a:r>"
            f'<a:rPr lang="zh-CN" sz="{size}">'
            f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
            f'<a:latin typeface="{latin}"/><a:ea typeface="{east}"/><a:cs typeface="{latin}"/>'
            f"</a:rPr><a:t>{esc(line)}</a:t></a:r></a:p>"
        )
    return (
        "<p:sp><p:nvSpPr>"
        f'<p:cNvPr id="{shape_id}" name="Fallback body"/>'
        "<p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr>"
        f'<a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/>'
        "</p:spPr><p:txBody><a:bodyPr wrap=\"square\"/>"
        f"<a:lstStyle/>{''.join(paragraphs)}</p:txBody></p:sp>"
    )


def load_image(image: dict) -> tuple[bytes, str] | None:
    if image.get("data"):
        return image["data"], image.get("suffix") or ".png"
    path = Path(image.get("abs") or "")
    if not path.is_file():
        return None
    suffix = path.suffix.lower()
    if suffix == ".svg":
        return None
    return path.read_bytes(), suffix


def add_image_part(parts: dict[str, bytes], data: bytes, suffix: str) -> str:
    extension, content = content_type_for(suffix)
    index = 1 + len([name for name in parts if name.startswith("ppt/media/image")])
    name = f"ppt/media/image{index}.{extension}"
    parts[name] = data
    ensure_default(parts, extension, content)
    return name


def copy_related(src: dict[str, bytes], dest: dict[str, bytes], owner: str, target: str, renamed: dict[str, str]) -> str | None:
    source_name = resolve_target(owner, target)
    if source_name in renamed:
        return renamed[source_name]
    data = src.get(source_name)
    if data is None:
        return None
    suffix = Path(source_name).suffix
    index = 1 + len([name for name in dest if Path(name).name.startswith(Path(source_name).stem[:4])])
    dest_name = f"{posixpath.dirname(source_name)}/{Path(source_name).stem}-{index}{suffix}"
    dest_name = dest_name.lstrip("/")
    renamed[source_name] = dest_name
    dest[dest_name] = data
    override = re.search(
        rf'<Override PartName="/{re.escape(source_name)}" ContentType="([^"]+)"',
        xml_of(src, "[Content_Types].xml"),
    )
    if override:
        ensure_override(dest, dest_name, override.group(1))
    rel_owner = posixpath.dirname(source_name) + "/_rels/" + Path(source_name).name + ".rels"
    if rel_owner in src:
        new_rels = []
        for rel in parse_rels(xml_of(src, rel_owner)):
            child = copy_related(src, dest, rel_owner, rel.get("Target", ""), renamed)
            if child:
                new_target = posixpath.relpath(child, posixpath.dirname(dest_name))
                new_rels.append((rel.get("Id", "rId1"), rel.get("Type", ""), new_target))
        dest_rel = posixpath.dirname(dest_name) + "/_rels/" + Path(dest_name).name + ".rels"
        dest[dest_rel] = rels_xml(new_rels).encode("utf-8")
    return dest_name


def transplant_charts(plan: dict, parts: dict[str, bytes], slide_name: str, box: tuple[int, int, int, int] | None) -> list[str]:
    notes = []
    charts = plan.get("charts") or []
    if not charts:
        return notes
    src_parts = plan.get("source_parts") or {}
    xml = xml_of(parts, slide_name)
    rel_name = rel_path(slide_name)
    rel_text = xml_of(parts, rel_name)
    ids = [int(item) for item in re.findall(r'\bid="(\d+)"', xml)]
    shape_id = max(ids) + 1 if ids else 20
    renamed: dict[str, str] = {}
    inserted = []
    for chart in charts:
        frame = chart["xml"]
        rid_match = re.search(r'\br:id="(rId\d+)"', frame)
        if not rid_match:
            notes.append("图表没有关系标识，未移植。")
            continue
        rel = next((item for item in chart["rels"] if item.get("Id") == rid_match.group(1)), None)
        if not rel:
            notes.append("图表关系缺失，未移植。")
            continue
        copied = copy_related(src_parts, parts, chart["owner"], rel.get("Target", ""), renamed)
        if not copied:
            notes.append("图表部件不完整，未移植，也没有另画数据。")
            continue
        new_rid = next_rid(rel_text)
        rel_text = rel_text.replace(
            "</Relationships>",
            f'<Relationship Id="{new_rid}" Type="{rel.get("Type", "")}" Target="{posixpath.relpath(copied, "ppt/slides")}"/></Relationships>',
        )
        original = xfrm_of(frame) or (0, 0, 4000000, 3000000)
        fitted = contain(box, original[2], original[3]) if box else original
        frame = set_xfrm(frame, fitted)
        frame = re.sub(r'\br:id="rId\d+"', f'r:id="{new_rid}"', frame, count=1)
        frame = re.sub(r'(<p:cNvPr\b[^>]*\bid=")\d+(")', rf"\g<1>{shape_id}\g<2>", frame, count=1)
        shape_id += 1
        inserted.append(frame)
        notes.append("图表按原比例放进模板图位，没有拉伸。")
    if inserted:
        xml = xml.replace("</p:spTree>", "".join(inserted) + "</p:spTree>", 1)
        if "xmlns:c=" not in xml:
            xml = xml.replace("<p:sld ", f'<p:sld xmlns:c="{C_NS}" ', 1)
        parts[slide_name] = xml.encode("utf-8")
        parts[rel_name] = rel_text.encode("utf-8")
    return notes


def transplant_tables(plan: dict, parts: dict[str, bytes], slide_name: str, box: tuple[int, int, int, int] | None) -> list[str]:
    notes = []
    tables = plan.get("tables") or []
    if not tables:
        return notes
    xml = xml_of(parts, slide_name)
    ids = [int(item) for item in re.findall(r'\bid="(\d+)"', xml)]
    shape_id = max(ids) + 1 if ids else 60
    inserted = []
    for table in tables:
        frame = table["xml"]
        original = xfrm_of(frame) or (0, 0, 8000000, 2000000)
        fitted = contain(box, original[2], original[3]) if box else original
        frame = set_xfrm(frame, fitted)
        frame = re.sub(r'(<p:cNvPr\b[^>]*\bid=")\d+(")', rf"\g<1>{shape_id}\g<2>", frame, count=1)
        shape_id += 1
        inserted.append(frame)
        notes.append("表格按原样放进模板，行、列与数字保留，没有另画。")
    if inserted:
        xml = xml.replace("</p:spTree>", "".join(inserted) + "</p:spTree>", 1)
        parts[slide_name] = xml.encode("utf-8")
    return notes


def fill_slide(xml: str, plan: dict, colors: dict[str, str], fonts: dict[str, str], slide_size: list[int] | None) -> tuple[str, dict]:
    record: dict[str, object] = {
        "font_steps": [],
        "spacing_steps": [],
        "overflow_to_notes": [],
        "fallback": None,
        "images": [],
        "unmeasured": False,
    }
    blocks = iter_blocks(xml)
    titles = []
    bodies = []
    pics = []
    for start, end, block, kind in blocks:
        info = ph_info(block)
        if kind == "sp" and info and info.get("type") in CHROME:
            continue
        if kind == "sp" and info and info.get("type") in TITLE_PH:
            titles.append((start, end, block, info))
        elif kind == "sp" and info and info.get("type") in BODY_PH:
            bodies.append((start, end, block, info))
        elif kind in {"sp", "pic"} and info and info.get("type") == "pic":
            pics.append((start, end, block, info))
        elif kind == "pic" and xfrm_of(block):
            box = xfrm_of(block)
            area = box[2] * box[3] if box else 0
            slide_area = (slide_size[0] * slide_size[1]) if slide_size else 1
            if area > slide_area * 0.08:
                pics.append((start, end, block, None))
    edits: dict[int, str | None] = {}
    notes: list[str] = []
    title_lines = [plan["title"]] if plan["title"] else []
    if titles and title_lines:
        start, _, block, _ = titles[0]
        original = font_size_of(block, 3200)
        kept, dropped, size, unresolved, factor = fit_lines(title_lines, xfrm_of(block), insets_of(block), original, TITLE_FLOOR)
        ln_spc = factor if factor < 1.35 else None
        edits[start] = set_shape_lines(block, kept or title_lines[:1], size, ln_spc)
        if size:
            record["font_steps"].append({"shape": "title", "from": original, "to": size})
        if ln_spc is not None:
            record["spacing_steps"].append({"shape": "title", "from": 1.35, "to": ln_spc})
        notes.extend(dropped)
        if unresolved:
            record["unmeasured"] = True
    elif title_lines and not titles:
        notes.append("模板页没有标题占位符：" + plan["title"])
    body_lines = list(plan["lines"])
    if bodies:
        share, extra = divmod(len(body_lines), len(bodies))
        cursor = 0
        for index, (start, _, block, _) in enumerate(bodies):
            take = share + (1 if index < extra else 0)
            chunk = body_lines[cursor:cursor + take]
            cursor += take
            original = font_size_of(block, 1800)
            kept, dropped, size, unresolved, factor = fit_lines(chunk, xfrm_of(block), insets_of(block), original, BODY_FLOOR)
            ln_spc = factor if factor < 1.35 else None
            edits[start] = set_shape_lines(block, kept, size, ln_spc)
            if size:
                record["font_steps"].append({"shape": "body", "from": original, "to": size})
            if ln_spc is not None:
                record["spacing_steps"].append({"shape": "body", "from": 1.35, "to": ln_spc})
            notes.extend(dropped)
            if unresolved:
                record["overflow_unresolved"] = True
            if xfrm_of(block) is None:
                record["unmeasured"] = True
    elif body_lines:
        size = slide_size or [12192000, 6858000]
        box = (int(size[0] * 0.06), int(size[1] * 0.24), int(size[0] * 0.88), int(size[1] * 0.62))
        foreground, _background, ratio = readable_pair(colors)
        kept, dropped, chosen, unresolved, factor = fit_lines(body_lines, box, (91440, 45720, 91440, 45720), 1800, BODY_FLOOR)
        ln_spc = factor if factor < 1.35 else None
        notes.extend(dropped)
        record["fallback"] = {
            "reason": "版式没有正文占位符",
            "font_latin": fonts.get("minor_latin") or fonts.get("major_latin"),
            "font_ea": fonts.get("minor_ea") or fonts.get("major_ea"),
            "color": foreground,
            "contrast": round(ratio, 2),
            "size": chosen or 1800,
            "line_spacing": ln_spc,
        }
        if ln_spc is not None:
            record["spacing_steps"].append({"shape": "fallback-body", "from": 1.35, "to": ln_spc})
        if unresolved:
            record["overflow_unresolved"] = True
        ids = [int(item) for item in re.findall(r'<p:cNvPr\b[^>]*\bid="(\d+)"', xml)]
        shape = fallback_shape(max(ids) + 1 if ids else 30, box, kept, fonts, foreground, chosen or 1800, ln_spc)
        xml = xml.replace("</p:spTree>", shape + "</p:spTree>", 1)
    # Recompute starts if we inserted nothing before the map application.
    def apply(text: str) -> str:
        current = iter_blocks(text)
        mapping = {start: edits[start] for start, _, _, _ in current if start in edits}
        for start, end, _, _ in reversed(current):
            if start not in mapping:
                continue
            new = mapping[start]
            text = text[:start] + ("" if new is None else new) + text[end:]
        return text
    xml = apply(xml)
    record["overflow_to_notes"] = notes
    plan["notes"].extend(notes)
    return xml, record


def place_images(parts: dict[str, bytes], slide_name: str, plan: dict, slide_size: list[int] | None) -> tuple[list[str], list[dict]]:
    limits = []
    placed = []
    xml = xml_of(parts, slide_name)
    rel_name = rel_path(slide_name)
    rel_text = xml_of(parts, rel_name) or rels_xml([])
    pics = []
    for start, end, block, kind in iter_blocks(xml):
        info = ph_info(block)
        if info and info.get("type") == "pic":
            pics.append((start, end, block, info, xfrm_of(block)))
    images = []
    for image in plan.get("images") or []:
        loaded = load_image(image)
        if loaded is None:
            if str(image.get("suffix", "")).lower() == ".svg" or str(image.get("path", "")).endswith(".svg"):
                limits.append(f"矢量图 {image.get('path')} 保留引用，没有栅格化。")
            else:
                limits.append(f"图文件缺失或不可读：{image.get('path')}。没有另画曲线。")
            continue
        data, suffix = loaded
        images.append((image, data, suffix, image_size(data)))
    edits: dict[int, str | None] = {}
    ids = [int(item) for item in re.findall(r'<p:cNvPr\b[^>]*\bid="(\d+)"', xml)]
    shape_id = max(ids) + 1 if ids else 40
    used = 0
    boxes = []
    for start, _end, block, info, box in pics:
        if used >= len(images):
            if "<a:blip" in block:
                edits[start] = None
            continue
        image, data, suffix, size = images[used]
        used += 1
        part = add_image_part(parts, data, suffix)
        rid = next_rid(rel_text)
        rel_text = rel_text.replace(
            "</Relationships>",
            f'<Relationship Id="{rid}" Type="{R_NS}/image" Target="{posixpath.relpath(part, "ppt/slides")}"/></Relationships>',
        )
        target_box = box or (int((slide_size or [12192000])[0] * 0.52), int((slide_size or [6858000, 6858000])[1] * 0.22), 4800000, 4200000)
        pixel = size or (4, 3)
        fitted = contain(target_box, pixel[0], pixel[1])
        edits[start] = picture_xml(shape_id, rid, fitted, info)
        shape_id += 1
        boxes.append(fitted)
        placed.append({"path": image.get("path"), "fit": "contain", "box": fitted, "pixels": pixel, "vector": suffix in {".emf", ".wmf"}})
    if used < len(images):
        size = slide_size or [12192000, 6858000]
        host = (int(size[0] * 0.48), int(size[1] * 0.22), int(size[0] * 0.46), int(size[1] * 0.62))
        rest = images[used:]
        width = host[2] // max(1, len(rest))
        for index, (image, data, suffix, pixels) in enumerate(rest):
            part = add_image_part(parts, data, suffix)
            rid = next_rid(rel_text)
            rel_text = rel_text.replace(
                "</Relationships>",
                f'<Relationship Id="{rid}" Type="{R_NS}/image" Target="{posixpath.relpath(part, "ppt/slides")}"/></Relationships>',
            )
            cell = (host[0] + index * width, host[1], width - 80000, host[3])
            fitted = contain(cell, *(pixels or (4, 3)))
            pic = picture_xml(shape_id, rid, fitted, None)
            shape_id += 1
            xml = xml.replace("</p:spTree>", pic + "</p:spTree>", 1)
            placed.append({"path": image.get("path"), "fit": "split-contain", "box": fitted, "pixels": pixels, "vector": suffix in {".emf", ".wmf"}})
            limits.append(f"{image.get('path')} 没有独立图占位符，按容器等比并排。")
    current = iter_blocks(xml)
    for start, end, _, _ in reversed(current):
        if start not in edits:
            continue
        new = edits[start]
        xml = xml[:start] + ("" if new is None else new) + xml[end:]
    if "xmlns:r=" not in xml and placed:
        xml = xml.replace("<p:sld ", f'<p:sld xmlns:r="{R_NS}" ', 1)
    parts[slide_name] = xml.encode("utf-8")
    parts[rel_name] = rel_text.encode("utf-8")
    chart_box = boxes[0] if boxes else None
    if chart_box is None and plan.get("charts"):
        size = slide_size or [12192000, 6858000]
        chart_box = (int(size[0] * 0.48), int(size[1] * 0.22), int(size[0] * 0.46), int(size[1] * 0.62))
    limits.extend(transplant_charts(plan, parts, slide_name, chart_box))
    limits.extend(transplant_tables(plan, parts, slide_name, chart_box))
    return limits, placed


def clone_slide(parts: dict[str, bytes], source: str) -> str:
    numbers = [int(match.group(1)) for name in parts if (match := re.fullmatch(r"ppt/slides/slide(\d+)\.xml", name))]
    number = max(numbers) + 1 if numbers else 1
    dest = f"ppt/slides/slide{number}.xml"
    parts[dest] = parts[source]
    src_rel = rel_path(source)
    dest_rel = rel_path(dest)
    rels = []
    for rel in parse_rels(xml_of(parts, src_rel)):
        if rel.get("Type", "").endswith("/notesSlide"):
            continue
        rels.append((rel.get("Id", "rId1"), rel.get("Type", ""), rel.get("Target", "")))
    if not rels:
        layout = layout_target(parts, source)
        if layout:
            rels.append(("rId1", f"{R_NS}/slideLayout", posixpath.relpath(layout, "ppt/slides")))
    parts[dest_rel] = rels_xml(rels).encode("utf-8")
    ensure_override(parts, dest, "application/vnd.openxmlformats-officedocument.presentationml.slide+xml")
    presentation_rels = xml_of(parts, "ppt/_rels/presentation.xml.rels")
    rid = next_rid(presentation_rels)
    parts["ppt/_rels/presentation.xml.rels"] = presentation_rels.replace(
        "</Relationships>",
        f'<Relationship Id="{rid}" Type="{R_NS}/slide" Target="slides/slide{number}.xml"/></Relationships>',
    ).encode("utf-8")
    presentation = xml_of(parts, "ppt/presentation.xml")
    sids = [int(item) for item in re.findall(r'<p:sldId\b[^>]*\bid="(\d+)"', presentation)]
    sid = max([255, *sids]) + 1
    if "<p:sldIdLst" not in presentation:
        presentation = presentation.replace("</p:presentation>", "<p:sldIdLst></p:sldIdLst></p:presentation>")
    parts["ppt/presentation.xml"] = presentation.replace(
        "</p:sldIdLst>",
        f'<p:sldId id="{sid}" r:id="{rid}"/></p:sldIdLst>',
    ).encode("utf-8")
    return dest


def ensure_layout_shapes(parts: dict[str, bytes], slide_name: str) -> None:
    xml = xml_of(parts, slide_name)
    if any(ph_info(block) for _, _, block, kind in iter_blocks(xml) if kind == "sp"):
        return
    layout = layout_target(parts, slide_name)
    if not layout or layout not in parts:
        return
    shapes = []
    for _, _, block, kind in iter_blocks(xml_of(parts, layout)):
        if kind == "sp" and ph_info(block):
            shapes.append(block)
    if shapes and "</p:spTree>" in xml:
        parts[slide_name] = xml.replace("</p:spTree>", "".join(shapes) + "</p:spTree>", 1).encode("utf-8")


def attach_notes(parts: dict[str, bytes], slide_name: str, lines: list[str]) -> None:
    if not any(name.startswith("ppt/notesMasters/") for name in parts):
        theme = next((name for name in parts if name.startswith("ppt/theme/")), "ppt/theme/theme1.xml")
        parts["ppt/notesMasters/notesMaster1.xml"] = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<p:notesMaster xmlns:a="{A_NS}" xmlns:r="{R_NS}" xmlns:p="{P_NS}">'
            "<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id=\"1\" name=\"\"/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>"
            '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
            "</p:spTree></p:cSld>"
            '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
            "<p:notesStyle><a:lvl1pPr><a:defRPr sz=\"1400\"/></a:lvl1pPr></p:notesStyle></p:notesMaster>"
        ).encode("utf-8")
        parts["ppt/notesMasters/_rels/notesMaster1.xml.rels"] = rels_xml([
            ("rId1", f"{R_NS}/theme", posixpath.relpath(theme, "ppt/notesMasters")),
        ]).encode("utf-8")
        ensure_override(parts, "ppt/notesMasters/notesMaster1.xml", "application/vnd.openxmlformats-officedocument.presentationml.notesMaster+xml")
        presentation_rels = xml_of(parts, "ppt/_rels/presentation.xml.rels")
        rid = next_rid(presentation_rels)
        parts["ppt/_rels/presentation.xml.rels"] = presentation_rels.replace(
            "</Relationships>",
            f'<Relationship Id="{rid}" Type="{R_NS}/notesMaster" Target="notesMasters/notesMaster1.xml"/></Relationships>',
        ).encode("utf-8")
    number = re.search(r"slide(\d+)\.xml", slide_name).group(1)
    paragraphs = "".join(f"<a:p><a:r><a:t>{esc(line)}</a:t></a:r></a:p>" for line in lines) or "<a:p/>"
    notes = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<p:notes xmlns:a="{A_NS}" xmlns:r="{R_NS}" xmlns:p="{P_NS}">'
        "<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id=\"1\" name=\"\"/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>"
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        f'<p:sp><p:nvSpPr><p:cNvPr id="3" name="Notes"/><p:cNvSpPr/><p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr>'
        '<p:spPr><a:xfrm><a:off x="360000" y="900000"/><a:ext cx="6200000" cy="7600000"/></a:xfrm></p:spPr>'
        f"<p:txBody><a:bodyPr/><a:lstStyle/>{paragraphs}</p:txBody></p:sp>"
        "</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:notes>"
    )
    notes_name = f"ppt/notesSlides/notesSlide{number}.xml"
    parts[notes_name] = notes.encode("utf-8")
    parts[f"ppt/notesSlides/_rels/notesSlide{number}.xml.rels"] = rels_xml([
        ("rId1", f"{R_NS}/notesMaster", "../notesMasters/notesMaster1.xml"),
        ("rId2", f"{R_NS}/slide", f"../slides/slide{number}.xml"),
    ]).encode("utf-8")
    ensure_override(parts, notes_name, "application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml")
    rel_name = rel_path(slide_name)
    rel_text = xml_of(parts, rel_name)
    if "/notesSlide" not in rel_text:
        rid = next_rid(rel_text)
        parts[rel_name] = rel_text.replace(
            "</Relationships>",
            f'<Relationship Id="{rid}" Type="{R_NS}/notesSlide" Target="../notesSlides/notesSlide{number}.xml"/></Relationships>',
        ).encode("utf-8")


def drop_original_slides(parts: dict[str, bytes], created: list[str]) -> None:
    presentation = xml_of(parts, "ppt/presentation.xml")
    rels = xml_of(parts, "ppt/_rels/presentation.xml.rels")
    keep = set()
    for name in created:
        match = re.search(r"slide(\d+)\.xml", name)
        if not match:
            continue
        for rel in parse_rels(rels):
            if rel.get("Target", "").endswith(f"slide{match.group(1)}.xml") and rel.get("Type", "").endswith("/slide"):
                keep.add(rel.get("Id"))
    def keep_tag(match: re.Match[str]) -> str:
        rid = re.search(r'\br:id="(rId\d+)"', match.group(0))
        return match.group(0) if rid and rid.group(1) in keep else ""
    presentation = re.sub(r"<p:sldId\b[^>]*/>", keep_tag, presentation)
    presentation = re.sub(r"(<Slides>)\d+(</Slides>)", rf"\g<1>{len(created)}\g<2>", presentation)
    parts["ppt/presentation.xml"] = presentation.encode("utf-8")
    app = xml_of(parts, "docProps/app.xml")
    if "<Slides>" in app:
        parts["docProps/app.xml"] = re.sub(r"(<Slides>)\d+(</Slides>)", rf"\g<1>{len(created)}\g<2>", app).encode("utf-8")


def align_titles(parts: dict[str, bytes], before: dict) -> list[dict]:
    """Snap drifted slide titles to their layout's title-placeholder y.

    Only slide shapes are edited; layout, master, and theme parts are untouched.
    A title that would land outside the page after alignment is left in place.
    """
    target_y: dict[str, int] = {}
    for layout in before.get("layouts") or []:
        ys = [ph["box"][1] for ph in layout.get("placeholders") or [] if ph.get("type") in TITLE_PH and ph.get("box")]
        if ys:
            target_y[layout["part"]] = ys[0]
    slide_size = before.get("size")
    page_h = slide_size[1] if slide_size else None
    aligned: list[dict] = []
    for name in slide_names(parts):
        layout = layout_target(parts, name)
        target = target_y.get(layout)
        if target is None:
            continue
        xml = xml_of(parts, name)
        edits: dict[int, str] = {}
        for start, _end, block, kind in iter_blocks(xml):
            info = ph_info(block)
            if not (kind == "sp" and info and info.get("type") in TITLE_PH):
                continue
            box = xfrm_of(block)
            if not box:
                continue
            x, y, cx, cy = box
            if abs(y - target) <= 20000:
                continue
            if page_h is not None and target + cy > page_h:
                aligned.append({"layout": layout, "slide": name, "from_y": y, "to_y": target, "skipped": "对齐后标题超出页面"})
                continue
            edits[start] = set_xfrm(block, (x, target, cx, cy))
            aligned.append({"layout": layout, "slide": name, "from_y": y, "to_y": target})
        if not edits:
            continue
        current = iter_blocks(xml)
        mapping = {start: edits[start] for start, _end, _block, _kind in current if start in edits}
        for start, end, _block, _kind in reversed(current):
            if start in mapping:
                xml = xml[:start] + mapping[start] + xml[end:]
        parts[name] = xml.encode("utf-8")
    return aligned


def apply_template(template: Path, plans: list[dict]) -> tuple[dict[str, bytes], list[dict], list[str], list[dict]]:
    original = read_zip(template)
    before = theme_facts(original)
    parts = dict(original)
    prototypes = prototype_map(original)
    limits: list[str] = []
    records = []
    created = []
    if not before["layouts"]:
        limits.append("模板里没有版式。")
    for plan in plans:
        need = layout_need(plan)
        layout = choose_layout(before["layouts"], need, prototypes)
        if layout is None:
            limits.append("没有可用版式。")
            continue
        sources = prototypes.get(layout["part"]) or []
        if not sources:
            # Any existing slide can be retargeted only if we copy placeholders from the layout.
            any_slide = next(iter(prototypes.values()), [None])[0] if prototypes else None
            if any_slide is None:
                limits.append(f"版式 {layout['name'] or layout['part']} 没有可克隆的页。")
                continue
            dest = clone_slide(parts, any_slide)
            rels = parse_rels(xml_of(parts, rel_path(dest)))
            rewritten = []
            replaced = False
            for rid, rel_type, target in rels:
                if rel_type.endswith("/slideLayout") and not replaced:
                    rewritten.append((rid, rel_type, posixpath.relpath(layout["part"], "ppt/slides")))
                    replaced = True
                else:
                    rewritten.append((rid, rel_type, target))
            parts[rel_path(dest)] = rels_xml(rewritten).encode("utf-8")
        else:
            dest = clone_slide(parts, sources[0])
        ensure_layout_shapes(parts, dest)
        xml, record = fill_slide(xml_of(parts, dest), plan, before["colors"], before["fonts"], before["size"])
        parts[dest] = xml.encode("utf-8")
        image_limits, placed = place_images(parts, dest, plan, before["size"])
        limits.extend(image_limits)
        record["images"] = placed
        attach_notes(parts, dest, plan["notes"] or [plan["title"]])
        record.update({
            "index": plan["index"],
            "role": plan["role"],
            "title": plan["title"],
            "layout": layout["part"],
            "layout_name": layout["name"],
            "need": need,
        })
        records.append(record)
        created.append(dest)
    drop_original_slides(parts, created)
    title_align = align_titles(parts, before)
    after = theme_facts(parts)
    inherited = before["theme_sha256"] == after["theme_sha256"] and before["master_sha256"] == after["master_sha256"] and before["layout_sha256"] == after["layout_sha256"] and before["size"] == after["size"]
    if not inherited:
        limits.append("母版、版式或主题字节发生了变化。")
    return parts, records, limits, title_align


def fallback_package(plans: list[dict], fonts_installed: str) -> dict[str, bytes]:
    colors = {
        "dk1": "102040", "lt1": "F7F5F2", "dk2": "243037", "lt2": "E7EEF2",
        "accent1": "1B3A4B", "accent2": "4F7C8A", "accent3": "8C4A3A",
        "accent4": "C4A35A", "accent5": "5C6B73", "accent6": "D8C3A5",
        "hlink": "1B3A4B", "folHlink": "8C4A3A",
    }
    slides = []
    for plan in plans:
        slides.append({
            "layout": "title" if plan["role"] == "title" and not plan["lines"] else "content",
            "title": plan["title"],
            "body": plan["lines"],
            "image": None,
        })
    return build_package({
        "fonts": {"latin": fonts_installed, "ea": fonts_installed},
        "colors": colors,
        "size": (12192000, 6858000),
        "slides": slides,
        "body_cy": 4200000,
        "placeholder": False,
    })


def build_package(spec: dict) -> dict[str, bytes]:
    latin = spec["fonts"]["latin"]
    east = spec["fonts"]["ea"]
    colors = spec["colors"]
    cx, cy = spec["size"]
    body_cy = spec.get("body_cy", 4200000)
    parts: dict[str, bytes] = {}
    scheme = "".join(
        f'<a:{name}><a:srgbClr val="{value}"/></a:{name}>' for name, value in colors.items()
    )
    face = (
        f'<a:latin typeface="{esc(latin)}"/><a:ea typeface="{esc(east)}"/><a:cs typeface="{esc(latin)}"/>'
    )
    fill = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
    line = f'<a:ln w="6350">{fill}</a:ln>'
    parts["ppt/theme/theme1.xml"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<a:theme xmlns:a="{A_NS}" name="Supplied"><a:themeElements>'
        f'<a:clrScheme name="Supplied">{scheme}</a:clrScheme>'
        f'<a:fontScheme name="Supplied"><a:majorFont>{face}</a:majorFont><a:minorFont>{face}</a:minorFont></a:fontScheme>'
        f'<a:fmtScheme name="Supplied"><a:fillStyleLst>{fill}{fill}{fill}</a:fillStyleLst>'
        f'<a:lnStyleLst>{line}{line}{line}</a:lnStyleLst>'
        '<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>'
        f'<a:bgFillStyleLst>{fill}{fill}{fill}</a:bgFillStyleLst></a:fmtScheme>'
        '</a:themeElements><a:objectDefaults/><a:extraClrSchemeLst/></a:theme>'
    ).encode("utf-8")
    catalog = {
        "title": ("Title", title_layout_shapes(placeholder=spec.get("placeholder", True))),
        "content": ("Content", content_layout_shapes(body_cy, placeholder=spec.get("placeholder", True))),
        "picture": ("Picture", picture_layout_shapes(placeholder=spec.get("placeholder", True))),
    }
    layouts = [(key, *catalog[key]) for key in (spec.get("layout_keys") or ("title", "content", "picture"))]
    layout_index_of = {key: index for index, (key, _name, _shapes) in enumerate(layouts, start=1)}
    layout_ids = []
    for index, (key, name, shapes) in enumerate(layouts, start=1):
        part = f"ppt/slideLayouts/slideLayout{index}.xml"
        parts[part] = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<p:sldLayout xmlns:a="{A_NS}" xmlns:r="{R_NS}" xmlns:p="{P_NS}" type="obj" preserve="1">'
            f'<p:cSld name="{name}"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
            + shapes + '</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>'
        ).encode("utf-8")
        parts[f"ppt/slideLayouts/_rels/slideLayout{index}.xml.rels"] = rels_xml([
            ("rId1", f"{R_NS}/slideMaster", "../slideMasters/slideMaster1.xml"),
        ]).encode("utf-8")
        layout_ids.append((2147483648 + index, f"rId{index}"))
    master_layouts = "".join(f'<p:sldLayoutId id="{sid}" r:id="{rid}"/>' for sid, rid in layout_ids)
    parts["ppt/slideMasters/slideMaster1.xml"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<p:sldMaster xmlns:a="{A_NS}" xmlns:r="{R_NS}" xmlns:p="{P_NS}">'
        '<p:cSld name="Supplied"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        '</p:spTree></p:cSld>'
        '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
        f'<p:sldLayoutIdLst>{master_layouts}</p:sldLayoutIdLst>'
        '<p:txStyles><p:titleStyle><a:lvl1pPr><a:defRPr sz="2800"/></a:lvl1pPr></p:titleStyle>'
        '<p:bodyStyle><a:lvl1pPr><a:defRPr sz="1800"/></a:lvl1pPr></p:bodyStyle>'
        '<p:otherStyle><a:lvl1pPr><a:defRPr sz="1200"/></a:lvl1pPr></p:otherStyle></p:txStyles></p:sldMaster>'
    ).encode("utf-8")
    parts["ppt/slideMasters/_rels/slideMaster1.xml.rels"] = rels_xml(
        [(rid, f"{R_NS}/slideLayout", f"../slideLayouts/slideLayout{index}.xml") for index, (_sid, rid) in enumerate(layout_ids, start=1)]
        + [("rId9", f"{R_NS}/theme", "../theme/theme1.xml")]
    ).encode("utf-8")
    wanted = spec["slides"]
    slide_ids = []
    for index, slide in enumerate(wanted, start=1):
        layout_index = layout_index_of[slide["layout"]]
        shapes = {
            "title": title_layout_shapes(slide["title"], slide.get("body") or [], placeholder=False),
            "content": content_layout_shapes(body_cy, slide["title"], slide.get("body") or [], placeholder=False),
            "picture": picture_layout_shapes(slide["title"], placeholder=False),
        }[slide["layout"]]
        parts[f"ppt/slides/slide{index}.xml"] = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<p:sld xmlns:a="{A_NS}" xmlns:r="{R_NS}" xmlns:p="{P_NS}">'
            '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
            + shapes + '</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'
        ).encode("utf-8")
        pairs = [("rId1", f"{R_NS}/slideLayout", f"../slideLayouts/slideLayout{layout_index}.xml")]
        image = slide.get("image")
        if image:
            data = Path(image).read_bytes()
            parts["ppt/media/image1.png"] = data
            pairs.append(("rId2", f"{R_NS}/image", "../media/image1.png"))
            pic = picture_xml(8, "rId2", (6400800, 1600200, 4800000, 2400000), {"type": "pic", "idx": "2"})
            xml = parts[f"ppt/slides/slide{index}.xml"].decode("utf-8")
            parts[f"ppt/slides/slide{index}.xml"] = xml.replace("</p:spTree>", pic + "</p:spTree>").encode("utf-8")
        parts[f"ppt/slides/_rels/slide{index}.xml.rels"] = rels_xml(pairs).encode("utf-8")
        slide_ids.append((256 + index, f"rId{index + 1}"))
    sld = "".join(f'<p:sldId id="{sid}" r:id="{rid}"/>' for sid, rid in slide_ids)
    parts["ppt/presentation.xml"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<p:presentation xmlns:a="{A_NS}" xmlns:r="{R_NS}" xmlns:p="{P_NS}">'
        '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        f'<p:sldIdLst>{sld}</p:sldIdLst>'
        f'<p:sldSz cx="{cx}" cy="{cy}" type="screen16x9"/>'
        '<p:notesSz cx="6858000" cy="9144000"/></p:presentation>'
    ).encode("utf-8")
    pres_rels = [("rId1", f"{R_NS}/slideMaster", "slideMasters/slideMaster1.xml")]
    for index, (_sid, rid) in enumerate(slide_ids, start=1):
        pres_rels.append((rid, f"{R_NS}/slide", f"slides/slide{index}.xml"))
    parts["ppt/_rels/presentation.xml.rels"] = rels_xml(pres_rels).encode("utf-8")
    parts["docProps/core.xml"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>deck</dc:title></cp:coreProperties>'
    ).encode("utf-8")
    parts["docProps/app.xml"] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
        f'<Slides>{len(wanted)}</Slides></Properties>'
    ).encode("utf-8")
    overrides = [
        ("/ppt/presentation.xml", "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"),
        ("/ppt/slideMasters/slideMaster1.xml", "application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"),
        ("/ppt/theme/theme1.xml", "application/vnd.openxmlformats-officedocument.theme+xml"),
        ("/docProps/core.xml", "application/vnd.openxmlformats-package.core-properties+xml"),
        ("/docProps/app.xml", "application/vnd.openxmlformats-officedocument.extended-properties+xml"),
    ]
    for index in range(1, len(layouts) + 1):
        overrides.append((f"/ppt/slideLayouts/slideLayout{index}.xml", "application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"))
    for index in range(1, len(wanted) + 1):
        overrides.append((f"/ppt/slides/slide{index}.xml", "application/vnd.openxmlformats-officedocument.presentationml.slide+xml"))
    defaults = [("rels", "application/vnd.openxmlformats-package.relationships+xml"), ("xml", "application/xml"), ("png", "image/png"), ("jpeg", "image/jpeg")]
    default_xml = "".join(f'<Default Extension="{ext}" ContentType="{content}"/>' for ext, content in defaults)
    override_xml = "".join(f'<Override PartName="{name}" ContentType="{content}"/>' for name, content in overrides)
    parts["[Content_Types].xml"] = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="{CT_NS}">{default_xml}{override_xml}</Types>'
    ).encode("utf-8")
    parts["_rels/.rels"] = rels_xml([
        ("rId1", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument", "ppt/presentation.xml"),
        ("rId2", "http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties", "docProps/core.xml"),
        ("rId3", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties", "docProps/app.xml"),
    ]).encode("utf-8")
    return parts


def text_box(shape_id: str, name: str, ph: str, idx: str, x: int, y: int, cx: int, cy: int, size: int, text: str) -> str:
    idx_attr = f' idx="{idx}"' if idx else ""
    shown = f"<a:r><a:rPr lang=\"zh-CN\" sz=\"{size}\"/><a:t>{esc(text)}</a:t></a:r>" if text else "<a:endParaRPr/>"
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{shape_id}" name="{name}"/>'
        f'<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="{ph}"{idx_attr}/></p:nvPr></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
        f'<p:txBody><a:bodyPr wrap="square" lIns="91440" tIns="45720" rIns="91440" bIns="45720"/>'
        f'<a:lstStyle/><a:p>{shown}</a:p></p:txBody></p:sp>'
    )


def slide_number_box() -> str:
    return (
        '<p:sp><p:nvSpPr><p:cNvPr id="6" name="Slide Number"/>'
        '<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="sldNum" idx="4"/></p:nvPr></p:nvSpPr>'
        '<p:spPr><a:xfrm><a:off x="10515600" y="6400800"/><a:ext cx="1371600" cy="365760"/></a:xfrm></p:spPr>'
        '<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:fld id="{A1B2C3D4-0000-4000-8000-000000000001}" type="slidenum">'
        '<a:rPr lang="en-US" sz="1200"/><a:t>1</a:t></a:fld></a:p></p:txBody></p:sp>'
    )


def title_layout_shapes(title: str = "单击此处添加标题", body: list[str] | None = None, placeholder: bool = True) -> str:
    text = title if not placeholder else "单击此处添加标题"
    return text_box("2", "Title", "ctrTitle", "", 457200, 1400000, 11277600, 1600000, 3600, text)


def content_layout_shapes(body_cy: int, title: str = "单击此处添加标题", body: list[str] | None = None, placeholder: bool = True) -> str:
    title_text = title if not placeholder else "单击此处添加标题"
    body_text = "单击此处添加文本" if placeholder else "\n".join(body or [])
    # One paragraph per body line when the text contains newlines. The builder stores one paragraph.
    lines = body_text.split("\n") if not placeholder else [body_text]
    body_xml = text_box("3", "Body", "body", "1", 457200, 1800000, 11277600, body_cy, 1800, lines[0] if lines else "")
    if not placeholder and len(lines) > 1:
        extra = "".join(
            f'<a:p><a:r><a:rPr lang="zh-CN" sz="1800"/><a:t>{esc(line)}</a:t></a:r></a:p>' for line in lines[1:]
        )
        body_xml = body_xml.replace("</p:txBody>", extra + "</p:txBody>")
    return text_box("2", "Title", "title", "", 457200, 240000, 11277600, 900000, 2800, title_text) + body_xml + slide_number_box()


def picture_layout_shapes(title: str = "单击此处添加标题", placeholder: bool = True) -> str:
    title_text = title if not placeholder else "单击此处添加标题"
    pic = (
        '<p:sp><p:nvSpPr><p:cNvPr id="4" name="Picture"/>'
        '<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="pic" idx="2"/></p:nvPr></p:nvSpPr>'
        '<p:spPr><a:xfrm><a:off x="6200000" y="1600000"/><a:ext cx="5200000" cy="4200000"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr><p:txBody><a:bodyPr/><a:lstStyle/><a:p/></p:txBody></p:sp>'
    )
    return text_box("2", "Title", "title", "", 457200, 240000, 11277600, 900000, 2800, title_text) + pic + slide_number_box()


def render_previews(pptx: Path, output_dir: Path) -> dict:
    report: dict[str, object] = {"pdf": None, "png": [], "tool": None, "error": None, "log": ""}
    binary = which(["soffice", "libreoffice"])
    if not binary:
        report["error"] = "未找到 libreoffice/soffice，未生成 PDF/PNG。"
        return report
    with tempfile.TemporaryDirectory() as tmp:
        profile = Path(tmp) / "lo"
        try:
            proc = subprocess.run(
                [binary, "--headless", "--norestore", f"-env:UserInstallation={profile.as_uri()}", "--convert-to", "pdf", "--outdir", tmp, str(pptx)],
                capture_output=True, check=False, timeout=180,
            )
        except subprocess.TimeoutExpired:
            report["error"] = "office-renderer 转换超时。"
            return report
        log = (proc.stdout + proc.stderr).decode("utf-8", "replace")
        report["log"] = log[:1500]
        report["tool"] = binary
        produced = list(Path(tmp).glob("*.pdf"))
        if proc.returncode != 0 or not produced:
            report["error"] = log[:500] or "office-renderer 没有写出 PDF。"
            return report
        target = output_dir / "deck.pdf"
        shutil.copyfile(produced[0], target)
        report["pdf"] = target.name
        report["pdf_sha256"] = sha256_file(target)
        pdftotext = which(["pdftotext"])
        if pdftotext:
            got = subprocess.run([pdftotext, "-layout", str(target), "-"], capture_output=True, check=False, timeout=30)
            report["pdf_text"] = got.stdout.decode("utf-8", "replace")
        pdffonts = which(["pdffonts"])
        if pdffonts:
            got = subprocess.run([pdffonts, str(target)], capture_output=True, check=False, timeout=30)
            fonts = []
            for line in got.stdout.decode("utf-8", "replace").splitlines()[2:]:
                columns = line.split()
                if len(columns) >= 5:
                    fonts.append({"name": columns[0], "type": columns[1], "emb": columns[3], "raw": line.strip()})
            report["fonts_in_pdf"] = fonts
        ppm = which(["pdftoppm"])
        if not ppm:
            report["error"] = "PDF 已写出，未找到 pdftoppm。"
            return report
        prefix = Path(tmp) / "page"
        subprocess.run([ppm, "-png", "-r", "72", str(target), str(prefix)], capture_output=True, check=False, timeout=60)
        names = []
        for index, image in enumerate(sorted(Path(tmp).glob("page*.png"))[:30], start=1):
            name = f"preview-{index}.png"
            shutil.copyfile(image, output_dir / name)
            names.append(name)
        report["png"] = names
    return report


def contract_keys(contract: object) -> list[str]:
    if isinstance(contract, dict):
        properties = contract.get("properties")
        if isinstance(properties, dict):
            return [str(key) for key in properties]
        required = contract.get("required")
        if isinstance(required, list) and required and all(isinstance(item, str) for item in required):
            return required
        return [str(key) for key in contract]
    if isinstance(contract, list):
        keys = []
        for item in contract:
            if isinstance(item, str):
                keys.append(item)
            elif isinstance(item, dict) and isinstance(item.get("name"), str):
                keys.append(item["name"])
        return keys
    return []


def known_contract_value(key: str, ctx: dict) -> object | None:
    lowered = key.lower()
    if lowered in {"case_id", "caseid"} or "案例" in key:
        return ctx["case_id"]
    if lowered == "status" or key in {"状态", "运行状态"}:
        return ctx["status"]
    if "uncertain" in lowered or "不确定" in key:
        return ctx["uncertainty"]
    if "count" in lowered or "页数" in key:
        return ctx["slide_count"]
    if any(token in lowered for token in ("evidence", "provenance", "mapping")) or any(token in key for token in ("证据", "映射", "来源")):
        return "evidence_map.json"
    if any(token in lowered for token in ("note", "script", "remark")) or any(token in key for token in ("讲稿", "备注")):
        return "speaker_notes.md"
    if "png" in lowered or "截图" in key:
        return ctx["png"]
    if "pdf" in lowered or "预览" in key or "导出" in key:
        return ctx["pdf"]
    if any(token in lowered for token in ("template", "master", "layout")) or "模板" in key or "母版" in key:
        return "template_report.json"
    if any(token in lowered for token in ("change", "version", "diff")) or "修改" in key or "变更" in key:
        return "change_log.json"
    if "render" in lowered or "渲染" in key or "font" in lowered or "字体" in key:
        return "render_report.json"
    if "check" in lowered or "核对" in key:
        return "check_report.json"
    if any(token in lowered for token in ("deck", "pptx", "ppt", "slide", "presentation")) or any(token in key for token in ("演示", "幻灯")):
        return "deck.pptx"
    return None


def build_result(case: dict, status: str, uncertainty: list, limits: list, preview: dict, slide_count: int) -> dict:
    case_id = case_id_of(case)
    result: dict[str, object] = {
        "case_id": case_id,
        "status": status,
        "skill": f"academic-ppt-template@{SKILL_VERSION}",
        "limits": limits,
        "uncertainty": uncertainty,
        "artifacts": {
            "deck_pptx": "deck.pptx" if slide_count or status != "failed" else None,
            "speaker_notes": "speaker_notes.md",
            "slides": "slides.json",
            "evidence_map": "evidence_map.json",
            "template_report": "template_report.json",
            "change_log": "change_log.json",
            "render_report": "render_report.json",
            "preview_pdf": preview.get("pdf"),
            "preview_png": preview.get("png") or [],
        },
        "slide_count": slide_count,
    }
    ctx = {
        "case_id": case_id,
        "status": status,
        "uncertainty": uncertainty,
        "slide_count": slide_count,
        "pdf": preview.get("pdf"),
        "png": preview.get("png") or [],
    }
    contract = case.get("output_contract") or case.get("contract") or case.get("required_outputs")
    for key in contract_keys(contract):
        if key in {"case_id", "caseId"} or key == "案例":
            result[key] = case_id
            continue
        mapped = known_contract_value(key, ctx)
        if mapped is not None:
            result[key] = mapped
        elif key not in result:
            result[key] = None
            uncertainty.append({"kind": "unmapped_output_field", "detail": f"{key} 没有对应产物，置为 null。"})
    result["uncertainty"] = uncertainty
    return result


def slide_visible_text(parts: dict[str, bytes]) -> list[str]:
    texts = []
    for name in slide_names(parts):
        chunks = []
        for _, _, block, kind in iter_blocks(xml_of(parts, name)):
            if kind != "sp":
                continue
            info = ph_info(block)
            if info and info.get("type") in CHROME:
                continue
            chunks.extend(paragraph_lines(block))
        texts.append("\n".join(chunks))
    return texts


def slide_words(text: str) -> list[str]:
    return re.findall(r"[0-9]+(?:\.[0-9]+)?|[A-Za-z]+|[\u4e00-\u9fff]", text)


def pdf_coverage(visible: list[str], pdf_text: str | None, png_names: list[str]) -> list[dict]:
    pages: list[dict] = []
    pdf_pages = (pdf_text or "").split("\f")
    for index, text in enumerate(visible, start=1):
        page_text = pdf_pages[index - 1] if index - 1 < len(pdf_pages) else ""
        compact = re.sub(r"\s+", "", page_text).lower()
        tokens = slide_words(text)
        found = [tok for tok in tokens if tok.lower() in compact]
        missing = [tok for tok in tokens if tok.lower() not in compact]
        pages.append({
            "slide_index": index,
            "coverage": round(len(found) / len(tokens), 4) if tokens else None,
            "missing": missing[:8],
            "png_exists": bool(png_names) and index <= len(png_names),
        })
    return pages


def batch_checks(parts: dict[str, bytes], before: dict, records: list[dict]) -> dict:
    after = theme_facts(parts)
    titles: dict[str, list[int]] = {}
    layout_ok = True
    template_layouts = set(before["layout_sha256"])
    for name in slide_names(parts):
        layout = layout_target(parts, name)
        if layout not in template_layouts and before["layouts"]:
            layout_ok = False
        xml = xml_of(parts, name)
        for _, _, block, kind in iter_blocks(xml):
            info = ph_info(block)
            if kind == "sp" and info and info.get("type") in TITLE_PH:
                box = xfrm_of(block)
                if box and layout:
                    titles.setdefault(layout, []).append(box[1])
    drift = []
    for layout, ys in titles.items():
        if ys and max(ys) - min(ys) > 20000:
            drift.append({"layout": layout, "y": ys})
    leftovers = []
    for index, text in enumerate(slide_visible_text(parts), start=1):
        if PH_RE.search(text):
            leftovers.append(f"第 {index} 页仍有占位文字。")
    return {
        "theme_unchanged": before["theme_sha256"] == after["theme_sha256"],
        "master_unchanged": before["master_sha256"] == after["master_sha256"],
        "layout_unchanged": before["layout_sha256"] == after["layout_sha256"],
        "size_unchanged": before["size"] == after["size"],
        "slides_use_template_layouts": layout_ok,
        "title_position_drift": drift,
        "placeholder_leftovers": leftovers,
        "slide_count": len(slide_names(parts)),
    }


def build_corpus(input_dir: Path, case: dict, task: str, template: Path | None, texts_cache: list[tuple[str, str]] | None = None) -> tuple[str, list[str]]:
    """Full material corpus for the verbatim number guard (task + case + every source)."""
    notes: list[str] = []
    parts = [task, json.dumps(case, ensure_ascii=False)]
    cache = dict(texts_cache or [])
    for path in iter_files(input_dir):
        rel = path.relative_to(input_dir).as_posix()
        suffix = path.suffix.lower()
        if suffix in {".pptx", ".potx"}:
            if template and path.resolve() == template.resolve():
                continue
            try:
                parts.extend(slide_visible_text(read_zip(path)))
            except (zipfile.BadZipFile, OSError):
                notes.append(f"无法读取 {path.name}")
            continue
        if rel in cache:
            parts.append(cache[rel])
        else:
            text, _note = file_text(path)
            parts.append(text)
    return "\n".join(parts), notes


def build_figure_registry(rows: list[dict], images: list[dict], starting_plans: list[dict], starting_rel: str | None, language: str) -> list[dict]:
    """Number every figure/table once, in material appearance order: 图1..图N (en: Fig1..FigN).

    Material text citations first, then uncited material image files, then the
    starting deck's media/charts/tables. compile resolves figure_refs against
    this registry so citations and placements cannot drift apart.
    """
    prefix = "图" if language == "zh" else "Fig"
    entries: list[dict] = []
    used_images: set[str] = set()
    seen: set[tuple[str, str]] = set()

    def next_id() -> str:
        return f"{prefix}{len(entries) + 1}"

    for row in rows:
        for match in FIG_RE.finditer(row["quote"]):
            number = match.group(1)
            kind = "table" if re.search(r"表|Table", match.group(0), re.I) else "figure"
            key = (kind, number)
            if key in seen:
                continue
            seen.add(key)
            path = None
            if kind == "figure":
                for image in images:
                    if image.get("figure") == number and image["path"] not in used_images:
                        path = image["path"]
                        used_images.add(path)
                        break
            entries.append({
                "id": next_id(), "number": number, "kind": kind, "path": path,
                "source_locator": f"{row['path']}:{row['locator']}",
            })
    for image in images:
        if image["path"] in used_images:
            continue
        used_images.add(image["path"])
        entries.append({
            "id": next_id(), "number": image.get("figure") or None, "kind": "image",
            "path": image["path"], "source_locator": image["path"],
        })
    if starting_rel:
        seen_media: set[str] = set()
        for n, plan in enumerate(starting_plans, start=1):
            figs = FIG_RE.findall("\n".join([plan["title"], *plan["lines"]]))
            number = figs[0] if len(figs) == 1 else None
            for image in plan.get("images") or []:
                sha = sha256_bytes(image.get("data") or b"")
                if sha in seen_media:
                    continue
                seen_media.add(sha)
                entries.append({
                    "id": next_id(), "number": number, "kind": "image",
                    "path": f"{starting_rel}#slide{n}", "source_locator": f"{starting_rel}:slide {n}",
                    "media_sha256": sha,
                })
            for _chart in plan.get("charts") or []:
                entries.append({
                    "id": next_id(), "number": number, "kind": "chart",
                    "path": f"{starting_rel}#slide{n}", "source_locator": f"{starting_rel}:slide {n}",
                })
            for _table in plan.get("tables") or []:
                entries.append({
                    "id": next_id(), "number": None, "kind": "table",
                    "path": f"{starting_rel}#slide{n}", "source_locator": f"{starting_rel}:slide {n}",
                })
    return entries


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".tif", ".tiff", ".bmp", ".emf", ".wmf", ".svg"}


def collect_prepared(input_dir: Path, case: dict, task: str) -> dict:
    """One extraction pass shared by prepare and deliver (no double PDF work)."""
    rows, gaps, images, extracts, texts = collect_sources(input_dir)
    if not rows:
        for locator, sentence in split_sentences(task):
            if re.search(r"模板|不要|必须|请把|套用|保持 \d|幻灯", sentence):
                continue
            rows.append({"path": "task.md", "locator": locator, "quote": sentence, "figures": FIG_RE.findall(sentence)})
    template, starting, class_notes = classify_decks(input_dir, case)
    bounds = slide_bounds(case, task)
    language = language_of(case, task)
    starting_plans: list[dict] = []
    starting_rel = None
    if starting and starting.is_file():
        starting_rel = starting.relative_to(input_dir).as_posix()
        try:
            starting_plans = deck_plans(read_zip(starting), starting_rel)
        except (zipfile.BadZipFile, OSError):
            starting_plans = []
    corpus, corpus_notes = build_corpus(input_dir, case, task, template, texts)
    registry = build_figure_registry(rows, images, starting_plans, starting_rel, language)
    return {
        "rows": rows, "gaps": gaps, "images": images, "extracts": extracts, "texts": texts,
        "template": template, "starting": starting, "class_notes": class_notes + corpus_notes,
        "bounds": bounds, "language": language, "starting_plans": starting_plans,
        "starting_rel": starting_rel, "corpus": corpus, "registry": registry,
    }


def build_inventory(case: dict, task: str, prepared: dict, input_dir: Path) -> dict:
    """The Agent-facing inventory: brief, bounds, template facts, sentences, figure registry."""
    template = prepared["template"]
    starting = prepared["starting"]
    facts: dict = {}
    template_block = None
    if template and template.is_file():
        try:
            facts = theme_facts(read_zip(template))
        except (zipfile.BadZipFile, OSError):
            facts = {}
        template_block = {
            "path": template.relative_to(input_dir).as_posix(),
            "sha256": sha256_file(template),
            "theme_fonts": facts.get("fonts") or {},
            "theme_colors": facts.get("colors") or {},
            "size": facts.get("size"),
            "layouts": facts.get("layouts") or [],
        }
    starting_block = None
    if starting and starting.is_file() and prepared.get("starting_rel"):
        starting_block = {
            "path": prepared["starting_rel"],
            "slides_summary": [
                {"index": n, "title": p["title"], "lines": p["lines"],
                 "images": len(p.get("images") or []), "charts": len(p.get("charts") or []),
                 "tables": len(p.get("tables") or [])}
                for n, p in enumerate(prepared["starting_plans"], start=1)
            ],
        }
    sentences = list(prepared["rows"])
    if prepared.get("starting_rel"):
        seen = {(s["path"], s["quote"]) for s in sentences}
        for n, p in enumerate(prepared["starting_plans"], start=1):
            for line in [p["title"], *p["lines"]]:
                key = (prepared["starting_rel"], line)
                if line and key not in seen:
                    seen.add(key)
                    sentences.append({"path": prepared["starting_rel"], "locator": f"slide {n}",
                                      "quote": line, "figures": FIG_RE.findall(line), "from_starting": True})
    contract = case.get("output_contract") or case.get("contract") or case.get("required_outputs")
    bounds = prepared["bounds"]
    return {
        "case_id": case_id_of(case),
        "language": prepared["language"],
        "brief": brief_of(case, task, bounds["exact"] or bounds["max"] or bounds["min"]),
        "bounds": bounds,
        "output_contract_keys": contract_keys(contract),
        "template": template_block,
        "starting_deck": starting_block,
        "sentences": sentences,
        "figures": prepared["registry"],
        "gaps": prepared["gaps"],
        "extracts": prepared["extracts"],
        "class_notes": prepared["class_notes"],
    }


ROLE_LABELS = {
    "问题", "方法", "结果", "图表", "限制", "结论", "研究问题", "研究方法", "研究结果", "研究结论",
    "封面", "标题", "目录", "背景", "讨论",
    "Question", "Methods", "Method", "Results", "Result", "Figure", "Limits", "Conclusion",
    "Background", "Discussion", "Title", "Outline", "Introduction",
}
PLAN_ROLES = {"title", "question", "method", "result", "figure", "limit", "close", "content"}


def validate_plan(plan: object, case: dict, task: str, inventory: dict, corpus: str) -> tuple[list[dict], list[dict], list[dict]]:
    """Schema checks plus the seven content guards. Errors reject the plan (exit 2)."""
    errors: list[dict] = []
    warnings: list[dict] = []
    checks: list[dict] = []

    def err(code: str, detail: str) -> None:
        errors.append({"code": code, "detail": detail})

    def record(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "passed": bool(ok), "detail": detail})

    if not isinstance(plan, dict):
        err("schema_violation", "计划必须是 JSON 对象。")
        record("schema", False)
        return errors, warnings, checks

    want_id = case_id_of(case)
    ok = (not want_id) or plan.get("case_id") == want_id
    if not ok:
        err("case_id_mismatch", f"计划 case_id={plan.get('case_id')!r}，案例要求 {want_id!r}。")
    record("case_id", ok)

    want_lang = language_of(case, task)
    lang = plan.get("language")
    ok = lang in {"zh", "en"} and lang == want_lang
    if lang not in {"zh", "en"}:
        err("schema_violation", "language 必须是 zh 或 en。")
    elif lang != want_lang:
        err("language_mismatch", f"计划语言 {lang}，案例语言 {want_lang}。")
    record("language", ok)

    slides = plan.get("slides")
    if not isinstance(slides, list) or not slides:
        err("schema_violation", "slides 必须是非空数组。")
        record("schema", False)
        return errors, warnings, checks

    schema_ok = True
    roles: list[str] = []
    title_cap = 40 if lang == "zh" else 80
    for pos, slide in enumerate(slides, start=1):
        where = f"第 {pos} 页"
        if not isinstance(slide, dict):
            err("schema_violation", f"{where} 必须是对象。")
            schema_ok = False
            continue
        if slide.get("index") != pos:
            err("schema_violation", f"{where} index 必须等于页序 {pos}。")
            schema_ok = False
        role = slide.get("role")
        if role not in PLAN_ROLES:
            err("schema_violation", f"{where} role 必须是 {'/'.join(sorted(PLAN_ROLES))} 之一。")
            schema_ok = False
        else:
            roles.append(role)
        title = slide.get("title")
        if not isinstance(title, str) or not title.strip():
            err("schema_violation", f"{where} title 必须是非空字符串。")
            schema_ok = False
        else:
            if len(title) > title_cap:
                err("schema_violation", f"{where} 标题超过 {title_cap} 字符（{len(title)}）。")
                schema_ok = False
            if title.strip() in ROLE_LABELS:
                err("schema_violation", f"{where} 标题「{title.strip()}」是角色标签，必须写成页级主张。")
                schema_ok = False
        lines = slide.get("lines")
        if not isinstance(lines, list) or any(not isinstance(x, str) for x in lines):
            err("schema_violation", f"{where} lines 必须是字符串数组。")
            schema_ok = False
        elif role == "title" and lines:
            err("schema_violation", f"{where} title 页必须 0 行正文。")
            schema_ok = False
        elif role == "figure" and len(lines) > 6:
            err("schema_violation", f"{where} figure 页最多 6 行。")
            schema_ok = False
        elif role not in {"title", "figure"} and not 3 <= len(lines) <= 6:
            err("schema_violation", f"{where} 内容页需要 3–6 行主张，当前 {len(lines)} 行。")
            schema_ok = False
        for key in ("figure_refs", "notes"):
            value = slide.get(key, [])
            if not isinstance(value, list) or any(not isinstance(x, str) for x in value):
                err("schema_violation", f"{where} {key} 必须是字符串数组。")
                schema_ok = False
        evidence = slide.get("evidence", [])
        if not isinstance(evidence, list):
            err("schema_violation", f"{where} evidence 必须是数组。")
            schema_ok = False
        else:
            for item in evidence:
                if not isinstance(item, dict) or not all(isinstance(item.get(k), str) and item.get(k).strip() for k in ("quote", "path", "locator")):
                    err("schema_violation", f"{where} evidence 每项需要非空 quote/path/locator。")
                    schema_ok = False
        images = slide.get("images", [])
        if not isinstance(images, list):
            err("schema_violation", f"{where} images 必须是数组。")
            schema_ok = False
        else:
            for item in images:
                if not isinstance(item, dict) or not isinstance(item.get("path"), str) or not isinstance(item.get("figure"), str):
                    err("schema_violation", f"{where} images 每项需要 path 与 figure（注册表 id）。")
                    schema_ok = False
    record("schema", schema_ok)

    bounds = inventory.get("bounds") or {}
    n = len(slides)
    ok = True
    if bounds.get("exact") and n != bounds["exact"]:
        err("page_count_out_of_bounds", f"页数 {n}，案例要求恰好 {bounds['exact']} 页。")
        ok = False
    if bounds.get("max") and n > bounds["max"]:
        err("page_count_out_of_bounds", f"页数 {n} 超过上限 {bounds['max']}。")
        ok = False
    if bounds.get("min") and n < bounds["min"]:
        err("page_count_out_of_bounds", f"页数 {n} 低于下限 {bounds['min']}。")
        ok = False
    record("page_bounds", ok)

    ok = "title" in roles and "close" in roles
    if not ok:
        err("role_missing", "页类型必须覆盖 title（封面）到 close（结论），当前缺少其中之一。")
    record("role_coverage", ok)
    for role in ("question", "method", "result", "limit"):
        if role not in roles:
            warnings.append({"code": "role_coverage", "detail": f"主线缺少 {role} 页，建议补齐研究问题→方法→结果→限制→结论。"})
    if roles and roles[0] != "title":
        warnings.append({"code": "role_order", "detail": "第一页不是 title 封面。"})
    if roles and roles[-1] != "close":
        warnings.append({"code": "role_order", "detail": "最后一页不是 close 结论。"})

    ok = True
    for pos, slide in enumerate(slides, start=1):
        if not isinstance(slide, dict):
            continue
        blob = "\n".join([str(slide.get("title") or ""), *[str(x) for x in slide.get("lines") or []]])
        for token in visible_numbers(blob):
            if not number_in_text(token, corpus):
                err("number_not_in_source", f"第 {pos} 页的数字 {token} 不在材料语料中，不得编造。")
                ok = False
    record("numbers_in_source", ok)

    sentences = inventory.get("sentences") or []
    by_path: dict[str, list[dict]] = {}
    for sentence in sentences:
        by_path.setdefault(sentence["path"], []).append(sentence)
    ok = True
    for pos, slide in enumerate(slides, start=1):
        if not isinstance(slide, dict):
            continue
        evidence = slide.get("evidence") or []
        if slide.get("role") != "title" and not evidence:
            err("evidence_missing", f"第 {pos} 页没有证据；每条主张必须挂 inventory 原句。")
            ok = False
        for item in evidence:
            if not isinstance(item, dict):
                continue
            path = item.get("path") or ""
            quote = item.get("quote") or ""
            candidates = by_path.get(path) or []
            if not candidates:
                err("evidence_unresolved", f"第 {pos} 页证据路径 {path} 不在 inventory.sentences。")
                ok = False
                continue
            compact = re.sub(r"\s+", "", quote)
            hit = any(compact and (compact in re.sub(r"\s+", "", s["quote"]) or re.sub(r"\s+", "", s["quote"]) in compact) for s in candidates)
            if not hit:
                err("evidence_unresolved", f"第 {pos} 页证据 quote 无法在 {path} 的 inventory 原句中解析：{quote[:40]}…")
                ok = False
    record("evidence_resolved", ok)

    ok = True
    for pos, slide in enumerate(slides, start=1):
        if not isinstance(slide, dict):
            continue
        quotes = "\n".join(str((item or {}).get("quote") or "") for item in slide.get("evidence") or [] if isinstance(item, dict))
        for line in slide.get("lines") or []:
            for token in visible_numbers(str(line)):
                if not number_in_text(token, quotes):
                    err("number_not_grounded", f"第 {pos} 页主张中的数字 {token} 不在该页证据 quote 里。")
                    ok = False
    record("numbers_grounded", ok)

    registry = inventory.get("figures") or []
    ids = {entry["id"] for entry in registry}
    ok = True
    referenced: set[str] = set()
    prefix = "图" if want_lang == "zh" else "Fig"
    for pos, slide in enumerate(slides, start=1):
        if not isinstance(slide, dict):
            continue
        for ref in slide.get("figure_refs") or []:
            if ref not in ids:
                err("figure_mismatch", f"第 {pos} 页 figure_refs 的 {ref} 不在图号注册表（{sorted(ids)}）。")
                ok = False
            else:
                referenced.add(ref)
        for item in slide.get("images") or []:
            if not isinstance(item, dict):
                continue
            ref = item.get("figure")
            if ref not in ids:
                err("figure_mismatch", f"第 {pos} 页 images 的 figure={ref} 不在图号注册表。")
                ok = False
            else:
                referenced.add(ref)
                entry = next(e for e in registry if e["id"] == ref)
                if entry.get("path") and "#" not in str(entry["path"]) and item.get("path") != entry["path"]:
                    err("figure_mismatch", f"第 {pos} 页 images 路径 {item.get('path')} 与注册表 {ref} 的 {entry['path']} 不一致。")
                    ok = False
        blob = "\n".join([str(slide.get("title") or ""), *[str(x) for x in slide.get("lines") or []]])
        for match in FIG_RE.finditer(blob):
            number = match.group(1)
            if not any(entry.get("number") == number or entry["id"] == f"{prefix}{number}" for entry in registry):
                warnings.append({"code": "figure_citation_unknown", "detail": f"第 {pos} 页正文引用 {match.group(0)}，注册表没有对应条目。"})
    record("figure_registry", ok)
    return errors, warnings, checks


def map_model_plans(plan: dict, inventory: dict, input_dir: Path, starting_plans: list[dict], starting_parts: dict[str, bytes]) -> tuple[list[dict], list[str], list[dict], set[str]]:
    """Map a validated plan onto engine plan dicts; resolve figure_refs via the registry."""
    registry = {entry["id"]: entry for entry in inventory.get("figures") or []}
    plans: list[dict] = []
    limits: list[str] = []
    warnings: list[dict] = []
    placed: set[str] = set()
    for slide in plan["slides"]:
        images: list[dict] = []
        charts: list[dict] = []
        tables: list[dict] = []
        refs = list(slide.get("figure_refs") or [])
        for item in slide.get("images") or []:
            if isinstance(item, dict) and item.get("figure") and item["figure"] not in refs:
                refs.append(item["figure"])
        for ref in refs:
            entry = registry.get(ref)
            if entry is None:
                continue
            kind = entry.get("kind")
            path = entry.get("path")
            number = re.search(r"(\d+)$", ref)
            figure_number = number.group(1) if number else ""
            if kind in {"figure", "image"}:
                if path and "#" in str(path):
                    n = int(str(path).split("#slide")[1])
                    media = next((m for m in (starting_plans[n - 1].get("images") or [])
                                  if sha256_bytes(m.get("data") or b"") == entry.get("media_sha256")), None)
                    if media is not None:
                        image = dict(media)
                        image["figure"] = figure_number
                        images.append(image)
                        placed.add(ref)
                    else:
                        limits.append(f"起始稿媒体 {ref} 无法解析，未放置。")
                        warnings.append({"code": "missing_figure", "detail": f"{ref} 在起始稿中找不到对应媒体。"})
                elif path:
                    abs_path = input_dir / str(path)
                    if abs_path.is_file():
                        images.append({"path": str(path), "abs": str(abs_path), "bytes": abs_path.stat().st_size,
                                       "suffix": abs_path.suffix.lower(), "figure": figure_number})
                        placed.add(ref)
                    else:
                        limits.append(f"图文件缺失或不可读：{path}。没有另画曲线。")
                        warnings.append({"code": "missing_figure", "detail": f"{ref} 的图文件 {path} 缺失。"})
                else:
                    limits.append(f"正文引用了 {ref}，没有对应的图文件，未另画。")
                    warnings.append({"code": "missing_figure", "detail": f"{ref} 没有图文件，只有文字引用。"})
            elif kind == "chart" and path and "#" in str(path):
                n = int(str(path).split("#slide")[1])
                charts.extend(starting_plans[n - 1].get("charts") or [])
                placed.add(ref)
            elif kind == "table" and path and "#" in str(path):
                n = int(str(path).split("#slide")[1])
                tables.extend(starting_plans[n - 1].get("tables") or [])
                placed.add(ref)
        evidence = [item for item in slide.get("evidence") or [] if isinstance(item, dict)]
        notes = [str(x) for x in slide.get("notes") or []]
        for item in evidence:
            notes.append(f"{item.get('quote')} [{item.get('path')}:{item.get('locator')}]")
        engine_plan = {
            "index": slide["index"], "role": slide["role"], "title": slide["title"],
            "lines": [str(x) for x in slide.get("lines") or []],
            "notes": notes, "evidence": evidence,
            "images": images, "charts": charts, "tables": tables,
        }
        if charts:
            engine_plan["source_parts"] = starting_parts
        plans.append(engine_plan)
    return plans, limits, warnings, placed


def prepared_from_inventory(input_dir: Path, case: dict, task: str, inventory: dict, corpus: str) -> dict:
    """Rebuild the engine's prepared data from inventory without re-extracting PDFs."""
    rows = [s for s in inventory.get("sentences") or [] if not s.get("from_starting")]
    images: list[dict] = []
    seen_paths: set[str] = set()
    for entry in inventory.get("figures") or []:
        path = entry.get("path")
        if not path or "#" in str(path) or entry.get("kind") not in {"figure", "image"}:
            continue
        if path in seen_paths:
            continue
        abs_path = input_dir / str(path)
        if abs_path.is_file() and abs_path.suffix.lower() in IMAGE_SUFFIXES:
            seen_paths.add(path)
            images.append({"path": str(path), "abs": str(abs_path), "bytes": abs_path.stat().st_size,
                           "suffix": abs_path.suffix.lower(), "figure": str(entry.get("number") or "")})
    template = None
    if inventory.get("template") and inventory["template"].get("path"):
        candidate = input_dir / inventory["template"]["path"]
        template = candidate if candidate.is_file() else None
    starting = None
    starting_rel = None
    starting_plans: list[dict] = []
    if inventory.get("starting_deck") and inventory["starting_deck"].get("path"):
        candidate = input_dir / inventory["starting_deck"]["path"]
        if candidate.is_file():
            starting = candidate
            starting_rel = inventory["starting_deck"]["path"]
            try:
                starting_plans = deck_plans(read_zip(starting), starting_rel)
            except (zipfile.BadZipFile, OSError):
                starting_plans = []
    return {
        "rows": rows, "gaps": list(inventory.get("gaps") or []), "images": images,
        "extracts": list(inventory.get("extracts") or []), "texts": [],
        "template": template, "starting": starting, "class_notes": list(inventory.get("class_notes") or []),
        "bounds": inventory.get("bounds") or {"exact": None, "min": None, "max": None},
        "language": inventory.get("language") or language_of(case, task),
        "starting_plans": starting_plans, "starting_rel": starting_rel,
        "corpus": corpus, "registry": inventory.get("figures") or [],
    }


def deliver(input_dir: Path, work_dir: Path, output_dir: Path, prepared: dict | None = None,
            model_plans: list[dict] | None = None, content_mode: str = "autopilot",
            plan_validation: dict | None = None, figure_registry: dict | None = None,
            extra_limits: list[str] | None = None, extra_warnings: list[dict] | None = None) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    case_path = find_named(input_dir, ("case.json", "task.json"))
    task_path = find_named(input_dir, ("task.md", "instruction.md", "TASK.md"))
    case: dict = {}
    fatal = []
    if case_path is None:
        fatal.append("没有 case.json。")
    else:
        try:
            loaded = load_json(case_path)
            case = loaded if isinstance(loaded, dict) else {}
            if not isinstance(loaded, dict):
                fatal.append("case.json 不是对象。")
        except json.JSONDecodeError as exc:
            fatal.append(f"case.json 无法解析：{exc}")
    task = read_text(task_path) if task_path else ""
    if task_path is None:
        fatal.append("没有 task.md。")
    if any("case.json" in item for item in fatal):
        result = build_result(case, "failed", [{"kind": "exception", "detail": "；".join(fatal)}], fatal, {}, 0)
        result["artifacts"] = {"deck_pptx": None, "preview_pdf": None, "preview_png": []}
        result["brief"] = null_brief()
        write_json(output_dir / "result.json", result)
        print("status=failed 没有可读案例")
        return result
    if prepared is None:
        prepared = collect_prepared(input_dir, case, task)
    rows = prepared["rows"]
    gaps = prepared["gaps"]
    images = prepared["images"]
    template = prepared["template"]
    starting = prepared["starting"]
    class_notes = prepared["class_notes"]
    bounds = prepared["bounds"]
    limits = list(gaps) + list(class_notes) + list(extra_limits or [])
    plans: list[dict] = []
    mode = "template"
    if model_plans is not None:
        # The Agent-authored plan already passed schema + content guards;
        # no re-matching against source substrings, no line cap.
        plans = model_plans
        mode = "model-plan"
    else:
        if starting and starting.is_file():
            try:
                plans = deck_plans(read_zip(starting), starting.relative_to(input_dir).as_posix())
                mode = "adapt-starting-deck"
            except (zipfile.BadZipFile, OSError) as exc:
                limits.append(f"起始稿无法打开：{exc}")
        if not plans:
            plans = plans_from_sources(case, task, rows, images)
            mode = "fill-template" if template else "fallback"
        attach_evidence(plans, rows)
        bind_loose_images(plans, images)
        plans, cap_notes = cap_plans(plans, bounds)
        limits.extend(cap_notes)
    brief = brief_of(case, task, bounds["exact"] or bounds["max"] or bounds["min"] or len(plans))
    ocr_uncertainty: list[dict] = []
    for extract in prepared.get("extracts") or []:
        extractor = str(extract.get("extractor") or "")
        if extractor.startswith("ocr"):
            ocr_uncertainty.append({"kind": "ocr", "detail": f"{extract.get('path')}：{extractor}（扫描 PDF 全页 OCR，文字可能有识别误差）。"})
            if "timeout" in extractor:
                limits.append(f"{extract.get('path')}：OCR 限时 120 秒未覆盖全部页（{extractor}）。")
    inherited = False
    records: list[dict] = []
    title_align: list[dict] = []
    before: dict = {"layouts": [], "fonts": {}, "colors": {}, "size": None, "theme_sha256": {}, "master_sha256": {}, "layout_sha256": {}, "masters": []}
    if template and template.is_file():
        try:
            before = theme_facts(read_zip(template))
            parts, records, apply_limits, title_align = apply_template(template, plans)
            limits.extend(apply_limits)
            inherited = True
        except (zipfile.BadZipFile, OSError) as exc:
            limits.append(f"模板无法打开：{exc}")
            parts = {}
    else:
        limits.append("没有模板文件。输出使用内置后备版式，不是指定母版。")
        family = "WenQuanYi Micro Hei" if installed_font("WenQuanYi Micro Hei") else "Calibri"
        parts = fallback_package(plans, family)
        for plan in plans:
            records.append({"index": plan["index"], "role": plan["role"], "title": plan["title"], "layout": None, "fallback": "no-template", "font_steps": [], "spacing_steps": [], "overflow_to_notes": [], "images": []})
    deck_path = output_dir / "deck.pptx"
    if parts:
        write_zip(deck_path, parts)
    checks = batch_checks(parts, before, records) if parts and template else {
        "theme_unchanged": False,
        "master_unchanged": False,
        "layout_unchanged": False,
        "size_unchanged": False,
        "slides_use_template_layouts": False,
        "title_position_drift": [],
        "placeholder_leftovers": [],
        "slide_count": len(slide_names(parts)) if parts else 0,
    }
    if not template:
        checks = {
            "theme_unchanged": False,
            "inherited": False,
            "placeholder_leftovers": [item for item in checks["placeholder_leftovers"]],
            "title_position_drift": [],
            "slide_count": checks["slide_count"],
            "slides_use_template_layouts": False,
        }
    else:
        checks["inherited"] = bool(
            checks["theme_unchanged"] and checks["master_unchanged"] and checks["layout_unchanged"] and checks["size_unchanged"] and checks["slides_use_template_layouts"]
        )
    visible = slide_visible_text(parts) if parts else []
    corpus = prepared["corpus"]
    errors = []
    warnings = list(extra_warnings or [])
    for index, text in enumerate(visible, start=1):
        for token in visible_numbers(text):
            if not number_in_text(token, corpus):
                errors.append({"code": "number_not_in_source", "detail": f"第 {index} 页的数字 {token} 不在材料里。"})
    for item in checks.get("placeholder_leftovers") or []:
        errors.append({"code": "placeholder_left", "detail": item})
    if checks.get("title_position_drift"):
        warnings.append({"code": "title_drift", "detail": "同一版式的标题纵坐标不一致。"})
    if any(plan["role"] == "gap" for plan in plans):
        warnings.append({"code": "gap_slide", "detail": "有补页，因为材料原句不够规定页数。"})
    for limit in limits:
        if "没有模板" in limit:
            warnings.append({"code": "no_template", "detail": limit})
        elif "图文件缺失" in limit or "矢量图" in limit:
            warnings.append({"code": "missing_figure", "detail": limit})
        elif "图表" in limit and "未移植" in limit:
            warnings.append({"code": "chart_skipped", "detail": limit})
        elif "母版" in limit:
            errors.append({"code": "theme_changed", "detail": limit})
    font_report = []
    for key, name in (before.get("fonts") or {}).items():
        font_report.append({"role": key, "name": name, "installed": installed_font(str(name))})
    missing_fonts = [item for item in font_report if item["installed"] is False]
    if missing_fonts:
        warnings.append({"code": "font_missing", "detail": "主题字体未安装：" + "、".join(item["name"] for item in missing_fonts) + "。文件仍写主题字体名，导出可能替换字体。"})
    preview = render_previews(deck_path, output_dir) if deck_path.is_file() else {"pdf": None, "png": [], "error": "没有演示稿。"}
    if preview.get("error"):
        warnings.append({"code": "export", "detail": str(preview["error"])})
        limits.append(str(preview["error"]))
    pdf_text = str(preview.get("pdf_text") or "")
    compact_pdf = re.sub(r"\s+", "", pdf_text)
    if preview.get("pdf") and visible:
        slide_numbers = [token for text in visible for token in visible_numbers(text)]
        missing_numbers = [token for token in slide_numbers if token not in compact_pdf]
        title = re.sub(r"\s+", "", plans[0]["title"]) if plans else ""
        title_missing = bool(title) and title not in compact_pdf
        if missing_numbers:
            warnings.append({"code": "export_mismatch", "detail": "PDF 文本层缺少页面上的数字：" + "、".join(missing_numbers[:6])})
        elif title_missing:
            warnings.append({"code": "export_text", "detail": "PDF 文本层没有首页标题，数字仍在。可能是字体替换。"})
    if model_plans is None:
        cited = set()
        for plan in plans:
            for figure in FIG_RE.findall("\n".join([plan["title"], *plan["lines"]])):
                cited.add(figure)
        placed_figures = set()
        for plan in plans:
            for image in plan.get("images") or []:
                if image.get("figure"):
                    placed_figures.add(str(image["figure"]))
        for figure in sorted(cited - placed_figures):
            detail = f"正文引用了图/表 {figure}，没有对应的图文件，未另画。"
            if detail not in limits:
                limits.append(detail)
                warnings.append({"code": "missing_figure", "detail": detail})
    fonts_in_pdf = preview.get("fonts_in_pdf") or []
    if fonts_in_pdf and preview.get("pdf"):
        def norm_font(name: str) -> str:
            return re.sub(r"^[A-Z]{6}\+", "", name).lower().replace(" ", "").replace("-", "")
        pdf_font_names = {norm_font(str(item.get("name") or "")) for item in fonts_in_pdf}
        latin_names = {str(v) for k, v in (before.get("fonts") or {}).items() if k.endswith("_latin") and v}
        substituted = sorted(name for name in latin_names if norm_font(name) not in pdf_font_names)
        if substituted:
            warnings.append({"code": "font_substituted", "detail": "导出 PDF 实测字体（pdffonts）不含主题 Latin 字体：" + "、".join(substituted) + "。"})
    blocking = {item["code"] for item in errors + warnings if item["code"] in {
        "number_not_in_source", "placeholder_left", "theme_changed", "no_template",
        "missing_figure", "export", "export_mismatch", "gap_slide", "chart_skipped", "title_drift",
    }}
    if not deck_path.is_file():
        status = "failed"
    elif blocking or fatal:
        status = "partial"
    else:
        status = "success"
    uncertainty = [{"kind": item["code"], "detail": item["detail"]} for item in errors + warnings]
    for note in class_notes:
        uncertainty.append({"kind": "selection", "detail": note})
    uncertainty.extend(ocr_uncertainty)
    write_text(output_dir / "speaker_notes.md", render_notes(plans))
    write_json(output_dir / "evidence_map.json", {
        "case_id": case_id_of(case),
        "slides": [
            {"index": plan["index"], "role": plan["role"], "title": plan["title"], "claims": plan["evidence"]}
            for plan in plans
        ],
    })
    write_json(output_dir / "slides.json", {
        "case_id": case_id_of(case),
        "mode": mode,
        "bounds": bounds,
        "brief": brief,
        "slides": [
            {"index": plan["index"], "role": plan["role"], "title": plan["title"], "lines": plan["lines"]}
            for plan in plans
        ],
    })
    write_json(output_dir / "template_report.json", {
        "case_id": case_id_of(case),
        "template": None if not template else template.relative_to(input_dir).as_posix(),
        "template_sha256": None if not template or not template.is_file() else sha256_file(template),
        "starting_deck": None if not starting else starting.relative_to(input_dir).as_posix(),
        "inherited": checks.get("inherited", False),
        "theme": before if template else {"fallback": True},
        "slides": records,
        "checks": checks,
    })
    write_json(output_dir / "change_log.json", {
        "version": SKILL_VERSION,
        "mode": mode,
        "notes": limits,
        "font_steps": [item.get("font_steps") for item in records],
        "spacing_steps": [item.get("spacing_steps") for item in records],
        "title_align": title_align,
        "overflow": [item.get("overflow_to_notes") for item in records],
    })
    pages = pdf_coverage(visible, preview.get("pdf_text"), preview.get("png") or []) if parts else []
    write_json(output_dir / "render_report.json", {
        "source_files": [{"path": path.relative_to(input_dir).as_posix(), "sha256": sha256_file(path)} for path in iter_files(input_dir)],
        "deck_sha256": sha256_file(deck_path) if deck_path.is_file() else None,
        "fonts": font_report,
        "fonts_in_pdf": fonts_in_pdf,
        "pdf": preview.get("pdf"),
        "pdf_sha256": preview.get("pdf_sha256"),
        "png": preview.get("png") or [],
        "pages": pages,
        "tool": preview.get("tool"),
        "error": preview.get("error"),
        "renderer_log": preview.get("log"),
    })
    report = {"errors": errors, "warnings": warnings, "counts": {"errors": len(errors), "warnings": len(warnings)}}
    if plan_validation is not None:
        report["plan_validation"] = plan_validation
    if figure_registry is not None:
        report["figure_registry"] = figure_registry
    write_json(output_dir / "check_report.json", report)
    result = build_result(case, status, uncertainty, limits, preview, checks.get("slide_count", len(plans)))
    result["brief"] = brief
    result["content_mode"] = content_mode
    if plan_validation is not None:
        result["plan_validation"] = plan_validation
    if figure_registry is not None:
        result["figure_registry"] = figure_registry
    write_json(output_dir / "result.json", result)
    if deck_path.is_file():
        shutil.copyfile(deck_path, work_dir / "deck.base.pptx")
    print(f"status={status} mode={mode} content_mode={content_mode} slides={checks.get('slide_count', 0)} inherited={checks.get('inherited', False)}")
    return result


def render_notes(plans: list[dict]) -> str:
    lines = ["# 讲稿", ""]
    for plan in plans:
        lines.append(f"## {plan['index']}. {plan['title']}")
        lines.append("")
        for line in plan["lines"]:
            lines.append(f"- {line}")
        lines.append("")
        lines.append("来源：")
        lines.append("")
        for note in plan["notes"]:
            lines.append(f"- {note}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def load_case(input_dir: Path) -> tuple[dict, str]:
    case_path = find_named(input_dir, ("case.json", "task.json"))
    task_path = find_named(input_dir, ("task.md", "instruction.md", "TASK.md"))
    case = load_json(case_path) if case_path else {}
    if not isinstance(case, dict):
        case = {}
    return case, read_text(task_path) if task_path else ""


def cmd_run(args: argparse.Namespace) -> int:
    deliver(
        find_input(args.input),
        ensure_dir(Path(args.work) if args.work else Path("/app/work"), Path("work")),
        ensure_dir(Path(args.output) if args.output else Path("/app/output"), Path("output")),
        content_mode="autopilot",
    )
    return 0


def write_source_text(work_dir: Path, prepared: dict) -> None:
    chunks = ["# 材料全文（prepare 实测抽取，[[page N]] 为 PDF 页标记）", ""]
    for rel, text in prepared["texts"]:
        chunks.append(f"## {rel}")
        chunks.append("")
        chunks.append(text)
        chunks.append("")
    if prepared.get("starting_rel") and prepared.get("starting_plans"):
        chunks.append(f"## {prepared['starting_rel']}（起始稿可见文字）")
        chunks.append("")
        for n, plan in enumerate(prepared["starting_plans"], start=1):
            chunks.append(f"[[slide {n}]]")
            chunks.append(plan["title"])
            chunks.extend(plan["lines"])
            chunks.append("")
    write_text(work_dir / "source_text.md", "\n".join(chunks))


def cmd_prepare(args: argparse.Namespace) -> int:
    """Step 1: extract every material, write inventory, and land the full fallback deck early."""
    input_dir = find_input(args.input)
    work_dir = ensure_dir(Path(args.work) if args.work else Path("/app/work"), Path("work"))
    output_dir = ensure_dir(Path(args.output) if args.output else Path("/app/output"), Path("output"))
    case, task = load_case(input_dir)
    prepared = collect_prepared(input_dir, case, task)
    inventory = build_inventory(case, task, prepared, input_dir)
    write_source_text(work_dir, prepared)
    write_json(work_dir / "inventory.json", inventory)
    write_text(work_dir / "corpus.txt", prepared["corpus"])
    # Early honest partial deliverable: the complete autopilot deck + all records.
    deliver(input_dir, work_dir, output_dir, prepared=prepared, content_mode="autopilot")
    template = prepared["template"]
    starting = prepared["starting"]
    print(
        f"prepare: materials={len(prepared['texts'])} sentences={len(prepared['rows'])} "
        f"figures={len(prepared['registry'])} template={'yes' if template else 'no'} "
        f"starting_deck={'yes' if starting else 'no'} brief={json.dumps(inventory['brief'], ensure_ascii=False)}"
    )
    return 0


def cmd_compile(args: argparse.Namespace) -> int:
    """Step 2: validate the Agent-authored plan and compile it into the template deck.

    Exit 2 means the plan was rejected (check_report.json lists errors); the
    existing fallback deck/result are never overwritten on rejection.
    """
    input_dir = find_input(args.input)
    work_dir = ensure_dir(Path(args.work) if args.work else Path("/app/work"), Path("work"))
    output_dir = ensure_dir(Path(args.output) if args.output else Path("/app/output"), Path("output"))
    case, task = load_case(input_dir)
    attempts_path = work_dir / "compile_attempts.json"
    attempts = {"attempts": 0, "rejected": 0}
    if attempts_path.is_file():
        try:
            loaded = load_json(attempts_path)
            if isinstance(loaded, dict):
                attempts = {"attempts": int(loaded.get("attempts") or 0), "rejected": int(loaded.get("rejected") or 0)}
        except (json.JSONDecodeError, OSError, ValueError):
            pass
    attempts["attempts"] += 1

    def reject(errors: list[dict], warnings: list[dict], checks: list[dict]) -> int:
        attempts["rejected"] += 1
        write_json(attempts_path, attempts)
        report = {
            "errors": errors, "warnings": warnings,
            "counts": {"errors": len(errors), "warnings": len(warnings)},
            "plan_validation": {"passed": False, "iterations": attempts["attempts"], "checks": checks},
        }
        write_json(output_dir / "check_report.json", report)
        for item in errors:
            print(f"plan-rejected {item['code']}: {item['detail']}")
        print(f"compile: plan rejected ({len(errors)} errors), fallback deck kept, exit=2")
        return 2

    plan_path = Path(args.plan) if args.plan else None
    if plan_path is None or not plan_path.is_file():
        return reject([{"code": "plan_missing", "detail": "没有 --plan 或计划文件不存在。"}], [], [])
    try:
        plan = load_json(plan_path)
    except (json.JSONDecodeError, OSError) as exc:
        return reject([{"code": "plan_unreadable", "detail": f"计划无法解析：{exc}"}], [], [])

    inventory_path = work_dir / "inventory.json"
    if inventory_path.is_file():
        inventory = load_json(inventory_path)
        corpus_path = work_dir / "corpus.txt"
        corpus = read_text(corpus_path) if corpus_path.is_file() else build_corpus(input_dir, case, task, None)[0]
    else:
        prepared = collect_prepared(input_dir, case, task)
        inventory = build_inventory(case, task, prepared, input_dir)
        write_json(inventory_path, inventory)
        write_text(work_dir / "corpus.txt", prepared["corpus"])
        corpus = prepared["corpus"]
    errors, warnings, checks = validate_plan(plan, case, task, inventory, corpus)
    if errors:
        return reject(errors, warnings, checks)

    prepared = prepared_from_inventory(input_dir, case, task, inventory, corpus)
    starting_parts = read_zip(prepared["starting"]) if prepared["starting"] and prepared["starting"].is_file() else {}
    engine_plans, map_limits, map_warnings, placed = map_model_plans(plan, inventory, input_dir, prepared["starting_plans"], starting_parts)
    referenced = set()
    for slide in plan["slides"]:
        referenced.update(slide.get("figure_refs") or [])
        for item in slide.get("images") or []:
            if isinstance(item, dict) and item.get("figure"):
                referenced.add(item["figure"])
    registry_summary = {
        "count": len(inventory.get("figures") or []),
        "ids": [entry["id"] for entry in inventory.get("figures") or []],
        "referenced": sorted(referenced),
        "placed": sorted(placed),
        "missing": sorted(referenced - placed),
    }
    plan_validation = {"passed": True, "iterations": attempts["attempts"], "checks": checks}
    write_json(attempts_path, attempts)
    deliver(
        input_dir, work_dir, output_dir, prepared=prepared, model_plans=engine_plans,
        content_mode="model-plan", plan_validation=plan_validation, figure_registry=registry_summary,
        extra_limits=map_limits, extra_warnings=map_warnings,
    )
    deck_path = output_dir / "deck.pptx"
    if deck_path.is_file():
        write_json(work_dir / "compile_state.json", {"deck_sha256": sha256_file(deck_path), "iterations": attempts["attempts"]})
    print(f"compile: plan accepted, iterations={attempts['attempts']}, figures placed={sorted(placed)}")
    return 0


def cmd_finalize(args: argparse.Namespace) -> int:
    """Re-check a hand-edited deck. Restore the script deck if a new number appeared.

    v1.3.0 also re-stamps result.json with an honest content_mode:
    model-plan only when the compiled deck is still in place; autopilot-fallback
    when a plan was attempted but the fallback deck is the final artifact.
    """
    input_dir = find_input(args.input)
    output_dir = ensure_dir(Path(args.output) if args.output else Path("/app/output"), Path("output"))
    work_dir = ensure_dir(Path(args.work) if args.work else Path("/app/work"), output_dir / ".work")
    deck = output_dir / "deck.pptx"
    base = work_dir / "deck.base.pptx"
    case, task = load_case(input_dir)
    if not deck.is_file():
        result = build_result(case, "failed", [{"kind": "exception", "detail": "没有 deck.pptx。"}], ["没有 deck.pptx。"], {}, 0)
        result["content_mode"] = "autopilot-fallback"
        write_json(output_dir / "result.json", result)
        print("status=failed")
        return 0
    corpus_path = work_dir / "corpus.txt"
    if corpus_path.is_file():
        corpus = read_text(corpus_path)
    else:
        corpus, _notes = build_corpus(input_dir, case, task, None)
    bad = False
    try:
        for text in slide_visible_text(read_zip(deck)):
            for token in visible_numbers(text):
                if not number_in_text(token, corpus):
                    bad = True
    except (zipfile.BadZipFile, OSError):
        bad = True
    restored = False
    if bad and base.is_file():
        shutil.copyfile(base, deck)
        restored = True
    result_path = output_dir / "result.json"
    result = None
    if result_path.is_file():
        try:
            loaded = load_json(result_path)
            result = loaded if isinstance(loaded, dict) else None
        except (json.JSONDecodeError, OSError):
            result = None
    if result is None:
        result = build_result(case, "partial" if bad else "success", [], [], {}, len(slide_names(read_zip(deck))) if deck.is_file() else 0)
    attempts = 0
    attempts_path = work_dir / "compile_attempts.json"
    if attempts_path.is_file():
        try:
            attempts = int((load_json(attempts_path) or {}).get("attempts") or 0)
        except (json.JSONDecodeError, OSError, ValueError, AttributeError):
            attempts = 0
    state_path = work_dir / "compile_state.json"
    compiled_sha = None
    if state_path.is_file():
        try:
            compiled_sha = (load_json(state_path) or {}).get("deck_sha256")
        except (json.JSONDecodeError, OSError, AttributeError):
            compiled_sha = None
    deck_sha = sha256_file(deck) if deck.is_file() else None
    if restored:
        result["status"] = "partial"
        result["content_mode"] = "autopilot-fallback"
        result.setdefault("limits", []).append("手改稿出现材料外数字，已还原脚本编译的 deck.base.pptx。")
    elif compiled_sha and deck_sha == compiled_sha:
        result["content_mode"] = "model-plan"
    elif attempts > 0:
        result["content_mode"] = "autopilot-fallback"
    else:
        result.setdefault("content_mode", "autopilot")
    if bad and not restored:
        result["status"] = "partial"
    write_json(result_path, result)
    status = result.get("status")
    print(f"status={status} content_mode={result.get('content_mode')}" + (" restored=base" if restored else ""))
    return 0


def tiny_png(path: Path, width: int, height: int, rgb: tuple[int, int, int]) -> None:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + bytes(rgb) * width for _ in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def assert_true(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def cmd_selftest(_args: argparse.Namespace) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        case_dir = root / "case"
        case_dir.mkdir()
        long_line = "补充说明" + ("甲" * 90)
        quote = "处理组收率为 42.0%，对照组为 17.5%。"
        write_text(case_dir / "notes.md", f"# 示例\n\n{quote}\n\n图1 给出收率对照。\n")
        tiny_png(case_dir / "fig1.png", 80, 40, (20, 80, 120))
        template_spec = {
            "fonts": {"latin": "Liberation Sans", "ea": "WenQuanYi Micro Hei"},
            "colors": {
                "dk1": "102040", "lt1": "F7F5F2", "dk2": "243037", "lt2": "E7EEF2",
                "accent1": "AA3366", "accent2": "4F7C8A", "accent3": "8C4A3A",
                "accent4": "C4A35A", "accent5": "5C6B73", "accent6": "D8C3A5",
                "hlink": "1B3A4B", "folHlink": "8C4A3A",
            },
            "size": (12192000, 6858000),
            "body_cy": 280000,
            "placeholder": True,
            "slides": [
                {"layout": "title", "title": "单击此处添加标题", "body": []},
                {"layout": "content", "title": "单击此处添加标题", "body": []},
                {"layout": "picture", "title": "单击此处添加标题", "body": []},
            ],
        }
        write_zip(case_dir / "template-master.pptx", build_package(template_spec))
        start_spec = {
            "fonts": {"latin": "DejaVu Sans", "ea": "DejaVu Sans"},
            "colors": {
                "dk1": "FF0000", "lt1": "FFFFFF", "dk2": "FF0000", "lt2": "EEEEEE",
                "accent1": "FF0000", "accent2": "00FF00", "accent3": "0000FF",
                "accent4": "FFFF00", "accent5": "00FFFF", "accent6": "FF00FF",
                "hlink": "FF0000", "folHlink": "00FF00",
            },
            "size": (12192000, 6858000),
            "body_cy": 4200000,
            "placeholder": False,
            "slides": [
                {"layout": "title", "title": "示例酶活比较", "body": []},
                {"layout": "content", "title": "结果", "body": [quote, long_line]},
                {"layout": "picture", "title": "图1 给出收率对照。", "body": [], "image": str(case_dir / "fig1.png")},
            ],
        }
        write_zip(case_dir / "draft-start.pptx", build_package(start_spec))
        write_json(case_dir / "case.json", {
            "case_id": "example-mini-not-a-real-case",
            "language": "zh",
            "title": "示例酶活比较",
            "slide_count": 3,
            "template": "template-master.pptx",
            "starting_deck": "draft-start.pptx",
            "output_contract": {
                "deck_path": "可编辑演示文件的相对路径",
                "evidence_map_path": "页级证据映射的相对路径",
                "notes_path": "讲稿的相对路径",
                "status": "success、partial 或 failed",
                "uncertainty": "未确认项列表",
                "case_id": "案例标识",
            },
        })
        write_text(case_dir / "task.md", "把起始稿套进模板。保持 3 页。不要新造测量值。\n")
        out = root / "out"
        work = root / "work"
        result = deliver(case_dir, work, out)
        assert_true(result["status"] == "success", f"主案例应为 success，实际 {result['status']} {result.get('limits')}")
        assert_true(result["case_id"] == "example-mini-not-a-real-case", "case_id 被改写")
        for key in ("deck_path", "evidence_map_path", "notes_path", "status", "uncertainty", "case_id"):
            assert_true(key in result and result[key] not in (None, ""), f"契约字段空：{key}")
        parts = read_zip(out / "deck.pptx")
        theme = xml_of(parts, "ppt/theme/theme1.xml")
        original_theme = xml_of(read_zip(case_dir / "template-master.pptx"), "ppt/theme/theme1.xml")
        assert_true(theme == original_theme, "主题字节被改写")
        assert_true("FF0000" not in theme and "DejaVu Sans" not in theme, "起始稿主题混入输出")
        assert_true("Liberation Sans" in theme and "AA3366" in theme, "模板主题字体或强调色丢失")
        blob = "\n".join(slide_visible_text(parts))
        assert_true("42.0" in blob and "17.5" in blob, "页面丢失材料中的两个收率")
        assert_true("单击此处" not in blob, "占位文字残留")
        assert_true(len(slide_names(parts)) == 3, "页数不是 3")
        report = load_json(out / "template_report.json")
        assert_true(report["inherited"] is True, "继承检查未通过")
        assert_true(report["checks"]["master_unchanged"] and report["checks"]["layout_unchanged"], "母版或版式被改写")
        overflow = json.dumps(report["slides"], ensure_ascii=False)
        assert_true("overflow_to_notes" in overflow and "甲" in overflow, "超长正文没有移到记录里")
        pic = "\n".join(xml_of(parts, name) for name in parts if name.startswith("ppt/slides/slide"))
        assert_true('noChangeAspect="1"' in pic, "图片没有锁定比例")
        boxes = re.findall(r'<a:ext cx="(\d+)" cy="(\d+)"/>', pic)
        ratios = [int(cx) / int(cy) for cx, cy in boxes if int(cy)]
        assert_true(any(abs(ratio - 2) < 0.05 for ratio in ratios), f"图片比例不是 2:1：{ratios}")
        pdf = (out / "deck.pdf").read_bytes() if (out / "deck.pdf").is_file() else b""
        assert_true(pdf.startswith(b"%PDF"), "没有导出 PDF")
        preview = load_json(out / "render_report.json")
        text = ""
        if which(["pdftotext"]):
            got = subprocess.run(["pdftotext", str(out / "deck.pdf"), "-"], capture_output=True, check=False)
            text = got.stdout.decode("utf-8", "replace")
        assert_true("42.0" in text and "17.5" in text, "PDF 文本层缺少收率")
        assert_true(preview.get("png"), "没有 PNG 预览")

        bare = root / "bare"
        bare.mkdir()
        write_json(bare / "case.json", {"case_id": "bare-case", "output_contract": {"deck_path": "", "case_id": ""}})
        write_text(bare / "task.md", "没有模板时也要留下可编辑稿，并写明限制。\n处理组收率为 3.5%。\n")
        bare_out = root / "bare-out"
        bare_result = deliver(bare, root / "bare-work", bare_out)
        assert_true(bare_result["status"] == "partial", "缺模板时应为 partial")
        assert_true(bare_result["case_id"] == "bare-case", "缺模板时 case_id 丢失")
        assert_true(any("没有模板" in item for item in bare_result["limits"]), "没有写明缺模板")

        title_only = root / "title-only"
        title_only.mkdir()
        only = build_package({
            "fonts": {"latin": "Liberation Sans", "ea": "WenQuanYi Micro Hei"},
            "colors": template_spec["colors"],
            "size": (12192000, 6858000),
            "placeholder": True,
            "layout_keys": ["title"],
            "slides": [{"layout": "title", "title": "单击此处添加标题", "body": []}],
        })
        write_zip(title_only / "template-master.pptx", only)
        write_json(title_only / "case.json", {
            "case_id": "fallback-body",
            "template": "template-master.pptx",
            "output_contract": {"deck_path": "", "case_id": ""},
        })
        write_text(title_only / "task.md", "套用只有标题占位符的模板。\n")
        write_text(title_only / "notes.md", "处理组收率为 9.0%，这是必须保留的原句。\n")
        fb_out = root / "fb-out"
        deliver(title_only, root / "fb-work", fb_out)
        fb_report = load_json(fb_out / "template_report.json")
        assert_true(any(item.get("fallback") for item in fb_report["slides"]), "缺正文占位符时没有后备文本框")
        fb_parts = read_zip(fb_out / "deck.pptx")
        assert_true(xml_of(fb_parts, "ppt/theme/theme1.xml") == xml_of(only, "ppt/theme/theme1.xml"), "后备文本框改写了主题")
        assert_true("9.0" in "\n".join(slide_visible_text(fb_parts)), "后备文本框没有写入原句")

        table_case = root / "table"
        table_case.mkdir()
        write_zip(table_case / "template.pptx", build_package(template_spec))
        table_start = {
            "fonts": template_spec["fonts"],
            "colors": template_spec["colors"],
            "size": template_spec["size"],
            "placeholder": False,
            "slides": [
                {"layout": "title", "title": "表格示例", "body": []},
                {"layout": "content", "title": "结果", "body": ["这一页只有一句话，没有数字。"]},
            ],
        }
        write_zip(table_case / "draft.pptx", build_package(table_start))
        tparts = read_zip(table_case / "draft.pptx")
        tx = xml_of(tparts, "ppt/slides/slide2.xml")
        def _cell(text: str) -> str:
            return f'<a:tc><a:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:t>{text}</a:t></a:r></a:p></a:txBody><a:tcPr/></a:tc>'
        _rows = "".join(f'<a:tr h="500000">{"".join(_cell(c) for c in row)}</a:tr>' for row in [["组别", "收率"], ["处理组", "0.427"]])
        _tbl = (
            '<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="9" name="Table 1"/><p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
            '<p:xfrm><a:off x="500000" y="1800000"/><a:ext cx="8000000" cy="2000000"/></p:xfrm>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table">'
            '<a:tbl><a:tblPr firstRow="1" bandRow="1"><a:tableStyleId>{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}</a:tableStyleId></a:tblPr>'
            '<a:tblGrid><a:gridCol w="4000000"/><a:gridCol w="4000000"/></a:tblGrid>' + _rows + '</a:tbl></a:graphicData></a:graphic></p:graphicFrame>'
        )
        tx = tx.replace("</p:spTree>", _tbl + "</p:spTree>", 1)
        tparts["ppt/slides/slide2.xml"] = tx.encode("utf-8")
        write_zip(table_case / "draft.pptx", tparts)
        write_json(table_case / "case.json", {"case_id": "table-probe", "template": "template.pptx", "starting_deck": "draft.pptx", "output_contract": {"deck_path": "", "case_id": ""}})
        write_text(table_case / "task.md", "把起始稿套进模板。\n")
        table_out = root / "table-out"
        deliver(table_case, root / "table-work", table_out)
        table_parts = read_zip(table_out / "deck.pptx")
        assert_true(any(b"<a:tbl" in data for data in table_parts.values()), "起始稿的原生表格被丢弃")
        assert_true("0.427" in "\n".join(data.decode("utf-8", "replace") for data in table_parts.values()), "表格里的数字丢失")

        # ---- v1.3.0 content compilation layer (prepare / compile / guards) ----
        pc = root / "pc"
        pc.mkdir()
        roomy_spec = dict(template_spec, body_cy=4200000)
        write_zip(pc / "template.pptx", build_package(roomy_spec))
        pc_sentences = [
            "本研究旨在评估催化剂 X 对反应收率的影响。",
            "我们采用对照实验设计，每组重复 3 次并记录收率。",
            "处理组收率为 42.0%，对照组为 17.5%。",
            "图1 给出两组收率的对照。",
            "样本量较小，结论不能外推到工业规模。",
            "综上，催化剂 X 在实验条件下显著提升收率。",
        ]
        write_text(pc / "notes.md", "# 催化剂 X 研究\n\n" + "\n\n".join(pc_sentences) + "\n")
        tiny_png(pc / "fig1.png", 80, 40, (20, 80, 120))
        write_json(pc / "case.json", {
            "case_id": "plan-case", "language": "zh", "slide_count": 6,
            "template": "template.pptx",
            "output_contract": {"deck_path": "", "evidence_map_path": "", "notes_path": "", "status": "", "uncertainty": "", "case_id": ""},
        })
        write_text(pc / "task.md", "把论文材料套进模板，保持 6 页，面向同行。\n")
        pc_work = root / "pc-work"
        pc_out = root / "pc-out"
        rc = main(["prepare", "--input", str(pc), "--work", str(pc_work), "--output", str(pc_out)])
        assert_true(rc == 0, "prepare 退出码非 0")
        assert_true((pc_work / "inventory.json").is_file() and (pc_work / "source_text.md").is_file(), "prepare 没有写 inventory/source_text")
        assert_true((pc_out / "deck.pptx").is_file() and (pc_out / "result.json").is_file(), "prepare 没有提前落盘兜底 deck/result")
        prep_result = load_json(pc_out / "result.json")
        assert_true(prep_result["content_mode"] == "autopilot", "prepare 的 content_mode 不是 autopilot")
        inventory = load_json(pc_work / "inventory.json")
        assert_true(any(entry["id"] == "图1" for entry in inventory["figures"]), "图号注册表没有 图1")
        assert_true(len(inventory["sentences"]) >= 6, "inventory 句表不完整")
        fallback_sha = sha256_file(pc_out / "deck.pptx")
        run_out = root / "pc-run-out"
        rc = main(["run", "--input", str(pc), "--work", str(root / "pc-run-work"), "--output", str(run_out)])
        assert_true(rc == 0, "run 退出码非 0")
        assert_true(sha256_file(run_out / "deck.pptx") == fallback_sha, "run 兜底与 prepare 兜底字节不一致（确定性被破坏）")

        def ev(i: int) -> dict:
            sentence = inventory["sentences"][i]
            return {"quote": sentence["quote"], "path": sentence["path"], "locator": sentence["locator"]}

        good_plan = {
            "case_id": "plan-case", "language": "zh",
            "brief": {"audience": "expert", "minutes": None, "slide_count_requested": 6},
            "slides": [
                {"index": 1, "role": "title", "title": "催化剂 X 提升收率的对照实验证据", "lines": [],
                 "figure_refs": [], "notes": ["开场：一句话说明报告主线。"], "evidence": []},
                {"index": 2, "role": "question", "title": "研究问题：催化剂 X 能否提升反应收率",
                 "lines": ["本研究评估催化剂 X 对反应收率的影响", "问题聚焦实验条件下的收率差异", "目标是给出可复核的对照证据"],
                 "figure_refs": [], "notes": ["先讲问题，再讲方法。"], "evidence": [ev(0)]},
                {"index": 3, "role": "method", "title": "方法：对照实验设计并重复测量",
                 "lines": ["采用对照实验设计比较两组收率", "每组重复 3 次并记录收率", "处理组与对照组在相同条件下测量"],
                 "figure_refs": [], "notes": ["口径：重复次数来自材料原句。"], "evidence": [ev(1)]},
                {"index": 4, "role": "result", "title": "结果：处理组收率 42.0% 高于对照 17.5%",
                 "lines": ["处理组收率为 42.0%", "对照组为 17.5%", "图1 给出两组收率的对照"],
                 "figure_refs": [], "notes": ["数字逐字来自材料。"], "evidence": [ev(2), ev(3)]},
                {"index": 5, "role": "figure", "title": "图1 收率对照支持处理组优势",
                 "lines": ["图1 给出两组收率的对照。"],
                 "figure_refs": ["图1"], "notes": ["指图讲解：左处理组、右对照组。"], "evidence": [ev(3)]},
                {"index": 6, "role": "close", "title": "结论：催化剂 X 显著提升收率但受样本限制",
                 "lines": ["催化剂 X 在实验条件下显著提升收率", "样本量较小，结论不能外推到工业规模", "后续需要更大样本验证"],
                 "figure_refs": [], "notes": ["收尾：结论与限制并陈。"], "evidence": [ev(4), ev(5)]},
            ],
        }
        plan_path = pc_work / "slide_plan.json"
        write_json(plan_path, good_plan)
        rc = main(["compile", "--plan", str(plan_path), "--input", str(pc), "--work", str(pc_work), "--output", str(pc_out)])
        assert_true(rc == 0, f"合法计划 compile 退出码非 0：{load_json(pc_out / 'check_report.json') if (pc_out / 'check_report.json').is_file() else ''}")
        comp_result = load_json(pc_out / "result.json")
        assert_true(comp_result["content_mode"] == "model-plan", "compile 后 content_mode 不是 model-plan")
        assert_true(comp_result["plan_validation"]["passed"] is True, "plan_validation 未记录通过")
        comp_parts = read_zip(pc_out / "deck.pptx")
        comp_blob = "\n".join(slide_visible_text(comp_parts))
        assert_true("研究问题：催化剂 X 能否提升反应收率" in comp_blob, "compile 没有产出主张标题")
        assert_true("结果：处理组收率 42.0% 高于对照 17.5%" in comp_blob, "结果页主张标题丢失")
        assert_true("42.0" in comp_blob and "17.5" in comp_blob, "compile 丢失收率数字")
        assert_true("每组重复 3 次并记录收率" in comp_blob, "放得下的正文行被移出页面（收束复活）")
        assert_true(len(slide_names(comp_parts)) == 6, "compile 页数不是 6")
        comp_pic = "\n".join(xml_of(comp_parts, name) for name in comp_parts if name.startswith("ppt/slides/slide"))
        assert_true('noChangeAspect="1"' in comp_pic, "compile 图片没有锁定比例")
        comp_check = load_json(pc_out / "check_report.json")
        assert_true(comp_check["counts"]["errors"] == 0, f"compile 后 check_report 有 errors：{comp_check['errors']}")
        assert_true(comp_check["figure_registry"]["placed"] == ["图1"], "图号注册表核验未记录放置")
        compiled_sha = sha256_file(pc_out / "deck.pptx")

        bad_number = json.loads(json.dumps(good_plan))
        bad_number["slides"][3]["title"] = "结果：处理组收率 99.9%"
        write_json(pc_work / "bad_number.json", bad_number)
        rc = main(["compile", "--plan", str(pc_work / "bad_number.json"), "--input", str(pc), "--work", str(pc_work), "--output", str(pc_out)])
        assert_true(rc == 2, "编造数字的计划没有被拒绝（应退出 2）")
        rep = load_json(pc_out / "check_report.json")
        assert_true(any(item["code"] == "number_not_in_source" for item in rep["errors"]), "拒绝原因不是 number_not_in_source")
        assert_true(sha256_file(pc_out / "deck.pptx") == compiled_sha, "计划被拒后 deck 被覆盖")
        assert_true(load_json(pc_out / "result.json")["content_mode"] == "model-plan", "计划被拒后 result 被覆盖")

        bad_evidence = json.loads(json.dumps(good_plan))
        bad_evidence["slides"][1]["evidence"][0]["quote"] = "这句话不在材料里出现。"
        write_json(pc_work / "bad_evidence.json", bad_evidence)
        rc = main(["compile", "--plan", str(pc_work / "bad_evidence.json"), "--input", str(pc), "--work", str(pc_work), "--output", str(pc_out)])
        assert_true(rc == 2, "未解析证据的计划没有被拒绝")
        rep = load_json(pc_out / "check_report.json")
        assert_true(any(item["code"] == "evidence_unresolved" for item in rep["errors"]), "拒绝原因不是 evidence_unresolved")

        bad_figure = json.loads(json.dumps(good_plan))
        bad_figure["slides"][4]["figure_refs"] = ["图9"]
        write_json(pc_work / "bad_figure.json", bad_figure)
        rc = main(["compile", "--plan", str(pc_work / "bad_figure.json"), "--input", str(pc), "--work", str(pc_work), "--output", str(pc_out)])
        assert_true(rc == 2, "图号错位的计划没有被拒绝")
        rep = load_json(pc_out / "check_report.json")
        assert_true(any(item["code"] == "figure_mismatch" for item in rep["errors"]), "拒绝原因不是 figure_mismatch")
        assert_true(sha256_file(pc_out / "deck.pptx") == compiled_sha, "三次拒绝后 deck 仍应保持不变")

        rc = main(["compile", "--plan", str(plan_path), "--input", str(pc), "--work", str(pc_work), "--output", str(pc_out)])
        assert_true(rc == 0, "修复后重 compile 应通过")
        assert_true(load_json(pc_out / "result.json")["plan_validation"]["iterations"] >= 2, "iterations 没有记录重试")
        rc = main(["finalize", "--input", str(pc), "--work", str(pc_work), "--output", str(pc_out)])
        assert_true(rc == 0, "finalize 退出码非 0")
        assert_true(load_json(pc_out / "result.json")["content_mode"] == "model-plan", "finalize 改写了 model-plan 状态")

        # ---- F6: brief is recorded, never caps lines that fit ----
        bf = root / "brief"
        bf.mkdir()
        write_zip(bf / "template.pptx", build_package(roomy_spec))
        four_lines = ["第一行短主张。", "第二行短主张。", "第三行短主张。", "第四行短主张。"]
        bf_start = {
            "fonts": template_spec["fonts"], "colors": template_spec["colors"], "size": template_spec["size"],
            "placeholder": False,
            "slides": [
                {"layout": "title", "title": "示例科普报告", "body": []},
                {"layout": "content", "title": "观察结果", "body": four_lines},
                *[{"layout": "content", "title": f"补充说明 {n}", "body": ["这一页只有一句短说明。"]} for n in range(3, 9)],
            ],
        }
        write_zip(bf / "draft.pptx", build_package(bf_start))
        write_json(bf / "case.json", {
            "case_id": "brief-case", "language": "zh", "slide_count": 8,
            "minutes": 6, "audience": "科普",
            "template": "template.pptx", "starting_deck": "draft.pptx",
            "output_contract": {"deck_path": "", "case_id": ""},
        })
        write_text(bf / "task.md", "把起始稿套进模板，保持 8 页。\n")
        bf_out = root / "brief-out"
        bf_result = deliver(bf, root / "brief-work", bf_out)
        bf_parts = read_zip(bf_out / "deck.pptx")
        bf_visible = slide_visible_text(bf_parts)
        page2 = bf_visible[1] if len(bf_visible) > 1 else ""
        for line in four_lines:
            assert_true(line in page2, f"收束已删，但放得下的行被移出页面：{line}")
        assert_true(bf_result["brief"] == {"audience": "lay", "minutes": 6, "slide_count_requested": 8}, f"brief 实测记录不正确：{bf_result['brief']}")
        assert_true("lines_per_slide_cap" not in bf_result["brief"], "brief 仍带行数字段")
    print("selftest=pass")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="把材料套进给定的学术 PPT 模板（prepare 兜底 → Agent 写计划 → compile 编译）")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, func in (("prepare", cmd_prepare), ("compile", cmd_compile), ("run", cmd_run), ("finalize", cmd_finalize), ("selftest", cmd_selftest)):
        command = sub.add_parser(name)
        if name != "selftest":
            command.add_argument("--input")
            command.add_argument("--work")
            command.add_argument("--output")
        if name == "compile":
            command.add_argument("--plan", help="Agent 写好的 slide_plan.json 路径")
        command.set_defaults(func=func)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
