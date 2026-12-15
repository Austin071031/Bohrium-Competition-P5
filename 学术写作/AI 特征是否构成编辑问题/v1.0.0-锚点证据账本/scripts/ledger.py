#!/usr/bin/env python3
"""anchor-evidence-ledger: upstream anchor truth and traceable evidence ledger.

Reads the case input.json (or case.json) and the Word manuscript under --input,
locates every script-flagged candidate anchor (yellow highlight, explicit
candidate id, candidate list, or candidate_groups mapping), records verbatim
quotes with paragraph offsets, then writes:
  --work/evidence_ledger.json   verbatim anchor and context ledger
  --work/candidates.txt         paragraph dump used for file:line locators
  --output/result.json          per-candidate judgment contract
  --output/evidence_ledger.json delivered copy of the ledger

The skill does not rewrite the manuscript and does not extend the candidate
list. A surface pattern hit is never treated as an automatic editing problem.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
DEFAULT_INPUT = Path("/input")
DEFAULT_WORK = Path("/app/work")
DEFAULT_OUTPUT = Path("/app/output")
CASE_NAMES = ("input.json", "case.json")
CANDIDATE_LIST_KEYS = (
    "candidates",
    "candidate_list",
    "script_candidates",
    "anchors",
    "items",
)
ID_RE = re.compile(r"(?<![A-Za-z0-9])([A-Z]{1,2}\d{2}-\d{1,3})(?![A-Za-z0-9])")
WS_RE = re.compile(r"[ \t\u00a0\u3000]+")
SENT_RE = re.compile(r"[^。！？!?；;\n]+(?:[。！？!?；;]+|\n+|$)")
STATUS_MAP = {
    "success": "成功",
    "partial": "部分完成",
    "undetermined": "无法判断",
    "failed": "失败",
}

FEATURE_PATTERNS = (
    ("numbered_structure", re.compile(r"其一|其二|第一[，,、]|第二[，,、]|首先|其次|再次|最后|（[0-9]+）|\([0-9]+\)")),
    ("emphasis", re.compile(r"值得注意的是|需要强调的是|需要指出的是|至关重要|重要意义|不可忽视|不可否认|众所周知|显而易见|毫无疑问|综上所述|值得我们注意")),
    ("comparison", re.compile(r"与.{1,24}(?:相比|比较)|相较于|相比之下|不同于|高于|低于|优于|较之")),
    ("connective", re.compile(r"然而|因此|因而|但是|尽管|虽然|从而|进而|综上所述|总而言之|总之|由此可见|此外|与此同时")),
    ("definition", re.compile(r"定义为|是指|指的是|界定为|称为|本质上是|操作定义|概念界定")),
    ("condition_scope", re.compile(r"仅适用于|仅适用|只适用于|适用于|不适用于|限于|仅限于|前提是|条件下|除非|当.{0,14}时")),
    ("negation_scope", re.compile(r"尚未|未开展|未发现|未证明|未能|不能|不可(?!忽视|否认)|并不|并非|不等同|不代表|不意味|不应|不得|没有证据|无显著|不显著")),
    ("method_order", re.compile(r"第一步|第二步|步骤[一二三四五1-9]|按.{0,10}(?:顺序|步骤)|依次|先.{1,30}再")),
    ("evidence_boundary", re.compile(r"样本量?|样本.{0,6}(?:有限|小|不足)|局限|仅基于|受限于|尚需|尚待|有待|需进一步|需谨慎|谨慎解释|提示|可能|或许|初步|探索性|单中心|观察性|横断面|不能外推|外推|因果关系|相关不(?:等|意)|证据尚|置信区间|95%\s*CI|未达到统计学显著性|无统计学显著性|未达统计学显著|差异无统计学意义|尚未")),
    ("measurement_cross_validation", re.compile(r"相互印证|互证|相互吻合|高度一致|结果一致|共同支持")),
    ("result_interpretation", re.compile(r"表明|显示|提示|说明|解释为|可能反映|与.{0,10}(?:有关|相关)")),
)

PACKAGING_RE = re.compile(
    r"^(值得注意的是|需要强调的是|需要指出的是|需要说明的是|值得一提的是|"
    r"不可忽视的是|不可否认的是|众所周知|显而易见|毫无疑问|毋庸置疑|不难发现|"
    r"综上所述|总而言之|总之|由此可见|不仅如此|更重要的是|更为重要的是|此外)"
    r"[，,、：:\s]*"
)
EMPTY_EMPHASIS_RE = re.compile(
    r"^(?:.{0,10}?(?:具有|有着|发挥(?:着)?)(?:重要|重大|深远|极其重要|十分重要|关键)的?"
    r"(?:理论|现实|实践|指导)?(?:意义|作用|价值|影响)|"
    r".{0,8}?(?:至关重要|极其重要|十分重要|意义重大|影响深远|不可忽视|发挥着重要作用))"
    r"[。！!；;，,]*$"
)
PRESCRIPTIVE_RE = re.compile(r"(必须|应当|应该|务必|亟需|急需|应立即|需要立即|有必要|应全面|应大力|应严格|理应)")
ACTION_RE = re.compile(r"(推广|推行|实施|采用|执行|禁止|禁牧|禁渔|限制|管控|管理|保护|修复|采伐|放牧|干预|治疗|投入|立法|监管|政策)")
LIMITED_DESIGN_RE = re.compile(
    r"(观察性|横断面|调查|相关(?:性)?|样本|仅.{0,10}(?:个|名|例|处|块|份)|"
    r"尚不能|未证明|不能(?:证明|推断)|局限|因果)"
)
EXPERIMENTAL_RE = re.compile(r"(随机对照|RCT|干预试验|实验组|对照组试验|现场试验)")

PROTECTED_CUES = (
    ("definition", "正式定义/概念界定", "definitions"),
    ("condition_scope", "适用条件/范围限定", "scope_limits"),
    ("negation_scope", "否定范围/未完成状态", "scope_limits"),
    ("method_order", "方法步骤/操作顺序", "method_steps"),
    ("evidence_boundary", "证据边界/结论限制", "evidence_limits"),
    ("measurement_cross_validation", "测量互证", "cross_validation"),
    ("comparison", "比较基线/对照", "comparison_basis"),
    ("result_interpretation", "结果解释", "interpretation"),
)

FIELD_LABELS = {
    "definitions": "正式定义",
    "scope_limits": "适用条件/范围与否定限定",
    "method_steps": "方法顺序",
    "evidence_limits": "证据边界/结论限制",
    "comparison_basis": "比较基线",
    "cross_validation": "测量互证",
    "interpretation": "结果解释",
    "navigation": "章节导航/并列结构",
    "entities": "实体与命题内容",
    "chapter_role": "章节功能",
}


# ------------------------------------------------------------------ arguments


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Anchor evidence ledger")
    p.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    p.add_argument("--work", type=Path, default=DEFAULT_WORK)
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    p.add_argument("--stage", choices=("all", "prepare", "finalize"), default="all")
    p.add_argument("--decisions", type=Path, default=None)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    args.work.mkdir(parents=True, exist_ok=True)
    args.output.mkdir(parents=True, exist_ok=True)
    work = args.work
    ledger_path = work / "evidence_ledger.json"

    if args.stage in ("all", "prepare"):
        ledger = build_ledger(args.input, work)
        ledger_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if args.stage == "prepare":
            print(json.dumps({"stage": "prepare", "case_id": ledger.get("case_id"),
                              "candidates": len(ledger.get("candidates", [])),
                              "ledger": str(ledger_path)}, ensure_ascii=False))
            return 0

    if not ledger_path.is_file():
        ledger = build_ledger(args.input, work)
        ledger_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    else:
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"))

    decisions_path = args.decisions or (work / "decisions.json")
    decisions, decision_errors = read_decisions(decisions_path)
    payload, outcome, reason = finalize(ledger, decisions, decision_errors)

    (args.output / "result.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (args.output / "evidence_ledger.json").write_text(
        json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return 0 if outcome != "failed" else 1


# ------------------------------------------------------------------ input


def find_case_file(input_dir: Path) -> Path | None:
    if not input_dir.is_dir():
        return None
    for name in CASE_NAMES:
        p = input_dir / name
        if p.is_file():
            return p
    best: list[tuple[int, Path]] = []
    for p in input_dir.rglob("*.json"):
        if not p.is_file():
            continue
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(raw, dict):
            continue
        score = 0
        if "case_id" in raw or "id" in raw:
            score += 2
        if "material" in raw or "candidate_groups" in raw or "output_contract" in raw:
            score += 2
        best.append((score, p))
    if not best:
        return None
    best.sort(key=lambda x: (-x[0], len(x[1].parts), str(x[1])))
    return best[0][1]


def load_json(path: Path, uncertainties: list[dict[str, str]]) -> dict[str, Any]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return raw
        uncertainties.append({"item": str(path), "reason": "case file is not a JSON object"})
    except (OSError, json.JSONDecodeError) as exc:
        uncertainties.append({"item": str(path), "reason": f"unreadable: {exc}"})
    return {}


def resolve_docx(input_dir: Path, case: dict[str, Any], case_path: Path | None) -> Path | None:
    names: list[str] = []
    material = case.get("material")
    if isinstance(material, dict):
        for key in ("path", "filename", "file"):
            val = material.get(key)
            if isinstance(val, str) and val.strip():
                names.append(val.strip())
    for key in ("manuscript", "manuscript_path", "word", "word_path", "docx", "docx_path"):
        val = case.get(key)
        if isinstance(val, str) and val.strip():
            names.append(val.strip())
    bases = [input_dir]
    if case_path is not None:
        bases.insert(0, case_path.parent)
    for name in names:
        p = Path(name)
        candidates = [p] if p.is_absolute() else [b / name for b in bases] + [b / "materials" / name for b in bases]
        for cand in candidates:
            if cand.is_file():
                return cand
    docs = sorted(
        (p for p in input_dir.rglob("*.docx") if p.is_file() and not p.name.startswith("~$")) if input_dir.is_dir() else [],
        key=lambda p: (len(p.parts), str(p)),
    )
    return docs[0] if docs else None


# ------------------------------------------------------------------ docx parsing


def run_is_highlighted(run: ET.Element) -> bool:
    for hl in run.iter(f"{{{W_NS}}}highlight"):
        val = (hl.get(f"{{{W_NS}}}val") or "").strip().lower()
        if val and val not in {"none", "clear", "white"}:
            return True
    for shd in run.iter(f"{{{W_NS}}}shd"):
        fill = (shd.get(f"{{{W_NS}}}fill") or "").strip().upper()
        if fill and fill not in {"AUTO", "FFFFFF", "NONE"}:
            return True
    return False


def parse_docx(path: Path) -> dict[str, Any]:
    with zipfile.ZipFile(path) as zf:
        names = set(zf.namelist())
        xml = zf.read("word/document.xml")
        comments_xml = zf.read("word/comments.xml") if "word/comments.xml" in names else None
    comments: dict[str, str] = {}
    if comments_xml is not None:
        croot = ET.fromstring(comments_xml)
        for c in croot.iter(f"{{{W_NS}}}comment"):
            cid = c.get(f"{{{W_NS}}}id") or ""
            txt = "".join(t.text or "" for t in c.iter(f"{{{W_NS}}}t")).strip()
            if cid:
                comments[cid] = txt

    root = ET.fromstring(xml)
    paragraphs: list[dict[str, Any]] = []

    def walk(elem: ET.Element, in_table: bool) -> None:
        for child in list(elem):
            tag = child.tag
            if tag == f"{{{W_NS}}}p":
                para = parse_paragraph(child, len(paragraphs), comments, in_table)
                if para["text"].strip() or para["spans"]:
                    paras_index = len(paragraphs)
                    para["paragraph_index"] = paras_index
                    paragraphs.append(para)
                continue
            if tag == f"{{{W_NS}}}tbl":
                walk(child, True)
                continue
            if tag == f"{{{W_NS}}}tr":
                walk(child, in_table)
                continue
            walk(child, in_table)

    body = root.find(f"{{{W_NS}}}body")
    walk(body if body is not None else root, False)
    return {"paragraphs": paragraphs, "comments": comments}


def parse_paragraph(p: ET.Element, idx: int, comments: dict[str, str], in_table: bool) -> dict[str, Any]:
    text_parts: list[str] = []
    spans: list[dict[str, Any]] = []
    active: list[str] = []
    active_start = 0
    comment_ids: list[str] = []

    def flush(pos: int) -> None:
        nonlocal active, active_start
        if active:
            spans.append({"text": "".join(active), "start": active_start, "end": pos})
            active = []
        active_start = pos

    def visit(node: ET.Element, offset: int) -> int:
        nonlocal active_start
        tag = node.tag
        if tag == f"{{{W_NS}}}commentRangeStart":
            cid = node.get(f"{{{W_NS}}}id") or ""
            if cid and cid not in comment_ids:
                comment_ids.append(cid)
            return offset
        if tag == f"{{{W_NS}}}commentReference":
            cid = node.get(f"{{{W_NS}}}id") or ""
            if cid and cid not in comment_ids:
                comment_ids.append(cid)
            return offset
        if tag == f"{{{W_NS}}}p":
            return offset
        if tag == f"{{{W_NS}}}r":
            t = "".join(x.text or "" for x in node.iter(f"{{{W_NS}}}t"))
            if not t:
                return offset
            pos = len("".join(text_parts))
            highlighted = run_is_highlighted(node)
            if highlighted:
                if not active:
                    active_start = pos
                active.append(t)
            else:
                flush(pos)
            text_parts.append(t)
            return pos + len(t)
        for child in list(node):
            offset = visit(child, offset)
        return offset

    for child in list(p):
        visit(child, 0)
    flush(len("".join(text_parts)))
    full = "".join(text_parts)
    para_comments = [comments[c] for c in comment_ids if c in comments]
    style = ""
    ppr = p.find(f"{{{W_NS}}}pPr")
    if ppr is not None:
        ps = ppr.find(f"{{{W_NS}}}pStyle")
        if ps is not None:
            style = (ps.get(f"{{{W_NS}}}val") or "").strip()
    return {
        "paragraph_index": idx,
        "text": full,
        "spans": spans,
        "comments": para_comments,
        "style": style,
        "in_table": in_table,
    }


def normalize_ws(text: str) -> str:
    return WS_RE.sub(" ", (text or "").strip())


def clean_anchor(text: str) -> str:
    s = ID_RE.sub("", text or "")
    s = re.sub(r"^[\s:：、,，.。;；|｜\-—\[\]【】()（）]+", "", s)
    s = re.sub(r"[\s:：、,，.。;；|｜\-—\[\]【】()（）]+$", "", s)
    return normalize_ws(s)


def sentence_spans(text: str) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for m in SENT_RE.finditer(text):
        s, e = m.start(), m.end()
        while s < e and text[s].isspace():
            s += 1
        while e > s and text[e - 1].isspace():
            e -= 1
        if s < e and text[s:e].strip():
            out.append((s, e))
    return out


def sentence_at(text: str, start: int, end: int) -> str:
    for s, e in sentence_spans(text):
        if s <= start < e or s < end <= e:
            return text[s:e].strip()
    return text.strip()


def write_candidates_dump(work: Path, paragraphs: list[dict[str, Any]], case_id: str) -> None:
    lines = [f"# case_id={case_id or 'unknown'}",
             "# file=word/document.xml; each line below is one paragraph with 1-based index"]
    for para in paragraphs:
        para["dump_line"] = len(lines) + 1
        marks = [normalize_ws(s["text"]) for s in para["spans"] if s["text"].strip()]
        mark = " | highlight=" + " / ".join(marks) if marks else ""
        lines.append(f"P{para['paragraph_index'] + 1}:{normalize_ws(para['text'])}{mark}")
    (work / "candidates.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ discovery


def explicit_list(case: dict[str, Any]) -> list[dict[str, Any]]:
    for key in CANDIDATE_LIST_KEYS:
        raw = case.get(key)
        if raw is None:
            continue
        out: list[dict[str, Any]] = []
        if isinstance(raw, dict):
            for cid, meta in raw.items():
                rec = dict(meta) if isinstance(meta, dict) else {"text": str(meta)}
                rec.setdefault("candidate_id", str(cid))
                out.append(rec)
        elif isinstance(raw, list):
            for item in raw:
                if isinstance(item, str) and item.strip():
                    out.append({"candidate_id": item.strip()})
                elif isinstance(item, dict):
                    rec = dict(item)
                    cid = str(rec.get("candidate_id") or rec.get("id") or "").strip()
                    if cid:
                        rec["candidate_id"] = cid
                        out.append(rec)
        if out:
            return out
    return []


def guess_prefix(case_id: str, case: dict[str, Any], paragraphs: list[dict[str, Any]]) -> str:
    m = re.match(r"^([A-Z]{1,2}\d{2})-\d+$", case_id or "")
    if m:
        return m.group(1)
    for para in paragraphs:
        found = ID_RE.findall(para["text"])
        if found:
            return found[0].split("-")[0]
    groups = case.get("candidate_groups")
    if isinstance(groups, list):
        for g in groups:
            gid = str((g or {}).get("id") or "")
            m2 = re.match(r"^([A-Z]{1,2}\d{2})-\d+$", gid)
            if m2:
                return m2.group(1)
    m3 = re.search(r"([A-Z]{1,2}\d{2})", str(case.get("case_id") or ""))
    return m3.group(1) if m3 else "C01"


def find_para_by_text(paragraphs: list[dict[str, Any]], needle: str,
                      require_highlight: bool = False) -> dict[str, Any] | None:
    n = normalize_ws(needle)
    if not n:
        return None
    for para in paragraphs:
        if require_highlight and not para["spans"]:
            continue
        if n in normalize_ws(para["text"]):
            return para
    return None


def span_quote(para: dict[str, Any], spans: list[dict[str, Any]]) -> tuple[str, list[int]]:
    raw = "".join(s["text"] for s in spans)
    cleaned = clean_anchor(raw)
    if spans:
        return cleaned or normalize_ws(raw), [spans[0]["start"], spans[-1]["end"]]
    return cleaned, [0, len(para["text"])]


def locate_listed_para(rec: dict[str, Any], paragraphs: list[dict[str, Any]]) -> dict[str, Any] | None:
    cid = rec.get("candidate_id", "")
    quote = normalize_ws(str(rec.get("text") or rec.get("quote") or rec.get("span") or ""))
    if quote:
        para = find_para_by_text(paragraphs, quote, require_highlight=True)
        if para is not None:
            return para
        para = find_para_by_text(paragraphs, quote)
        if para is not None:
            return para
    for para in paragraphs:
        if cid and cid in ID_RE.findall(para["text"]):
            return para
        if cid and any(cid in c for c in para.get("comments", [])):
            return para
    return None


def paragraph_has_id(para: dict[str, Any], cid: str) -> bool:
    return cid in ID_RE.findall(para["text"]) or any(cid in c for c in para.get("comments", []))


def spans_for_para_and_id(para: dict[str, Any], cid: str) -> list[dict[str, Any]]:
    spans = para["spans"]
    if not spans:
        return []
    ids_in_text = ID_RE.findall(para["text"])
    if len(set(ids_in_text)) <= 1:
        out = []
        for s in spans:
            cleaned = clean_anchor(s["text"])
            if cleaned:
                out.append(s)
        return out
    # multiple candidate ids in one paragraph: pair each id with the nearest following highlight
    m = None
    for match in ID_RE.finditer(para["text"]):
        if match.group(1) == cid:
            m = match
            break
    if m is None:
        return []
    for s in spans:
        if s["start"] >= m.end() - 1 and clean_anchor(s["text"]):
            return [s]
    for s in spans:
        if s["start"] <= m.start() <= s["end"] and clean_anchor(s["text"]):
            return [s]
    return []


def extract_candidates(case: dict[str, Any], case_id: str, paragraphs: list[dict[str, Any]],
                       uncertainties: list[dict[str, str]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    by_id: dict[str, dict[str, Any]] = {}

    def add(rec: dict[str, Any]) -> None:
        cid = rec["candidate_id"]
        if cid in by_id:
            return
        by_id[cid] = rec
        records.append(rec)

    # 1. explicit candidate list in input.json
    for item in explicit_list(case):
        cid = item["candidate_id"]
        para = locate_listed_para(item, paragraphs)
        spans = spans_for_para_and_id(para, cid) if para else []
        if para is not None and not spans and para["text"]:
            spans = []
        add({"candidate_id": cid, "paragraph": para, "spans": spans,
             "source": "input_candidate_list", "group": None, "meta": item})

    # 2. candidate_groups mapping (same-paragraph ordinals count as one candidate)
    used_paras: set[int] = set()
    for g in case.get("candidate_groups") or []:
        if not isinstance(g, dict):
            continue
        gid = str(g.get("id") or "").strip()
        if not gid or gid in by_id:
            continue
        anchor = str(g.get("paragraph_anchor") or "")
        members = [str(m) for m in (g.get("members") or [])]
        para = find_para_by_text(paragraphs, anchor, require_highlight=True)
        if para is None:
            para = find_para_by_text(paragraphs, anchor)
        if para is None and members:
            para = find_para_by_text(paragraphs, members[0], require_highlight=True)
        if para is None and members:
            for p in paragraphs:
                if any(m in p["text"] for m in members):
                    para = p
                    break
        if para is not None:
            used_paras.add(para["paragraph_index"])
        add({"candidate_id": gid, "paragraph": para, "spans": [],
             "members": members, "anchor": anchor, "source": "input_candidate_groups",
             "group": g, "meta": {}})
        for m in members:
            if para is not None and m in para["text"]:
                continue

    # 3. candidate ids printed in the Word text or comments
    for cid, para in collect_docx_ids(paragraphs).items():
        if cid in by_id:
            continue
        if not para:
            continue
        spans = spans_for_para_and_id(para, cid)
        if not spans and para["spans"]:
            spans = para["spans"]
        add({"candidate_id": cid, "paragraph": para, "spans": spans,
             "source": "docx_candidate_id", "group": None, "meta": {}})
        used_paras.add(para["paragraph_index"])

    # mark paragraphs already carrying another candidate id so they are not double-counted
    for rec in records:
        p = rec.get("paragraph")
        if isinstance(p, dict) and p.get("paragraph_index") is not None:
            used_paras.add(p["paragraph_index"])

    # 4. highlighted paragraphs not yet mapped
    pending: list[tuple[dict[str, Any], list[dict[str, Any]]]] = []
    for para in paragraphs:
        if para["paragraph_index"] in used_paras:
            continue
        marks = [s for s in para["spans"] if clean_anchor(s["text"])]
        if not marks:
            continue
        if any(ID_RE.search(s["text"]) for s in marks) and clean_anchor("".join(s["text"] for s in marks)):
            pass
        pending.append((para, marks))

    prefix = guess_prefix(case_id, case, paragraphs)
    used_nums = set()
    for cid in by_id:
        m = re.search(r"-(\d+)$", cid)
        if m:
            used_nums.add(int(m.group(1)))
    # when ids are absent from the Word, number highlights 1..N in document order
    upcoming = sorted(pending, key=lambda x: x[0]["paragraph_index"])
    next_n = 1
    for para, marks in upcoming:
        while next_n in used_nums:
            next_n += 1
        cid = f"{prefix}-{next_n}"
        used_nums.add(next_n)
        next_n += 1
        add({"candidate_id": cid, "paragraph": para, "spans": marks,
             "source": "highlight_sequence", "group": None, "meta": {}})

    def sort_key(rec: dict[str, Any]) -> tuple[int, int, str]:
        p = rec.get("paragraph")
        pidx = p["paragraph_index"] if isinstance(p, dict) and "paragraph_index" in p else 10**9
        m = re.search(r"-(\d+)$", rec["candidate_id"])
        return (pidx, int(m.group(1)) if m else 0, rec["candidate_id"])

    records.sort(key=sort_key)
    if not records:
        uncertainties.append({"item": "candidates",
                              "reason": "no candidate list, candidate_groups, candidate ids, or highlights found"})
    return records


def collect_docx_ids(paragraphs: list[dict[str, Any]]) -> dict[str, dict[str, Any] | None]:
    found: dict[str, dict[str, Any] | None] = {}
    for para in paragraphs:
        ids = ID_RE.findall(para["text"])
        for c in para.get("comments", []):
            ids.extend(ID_RE.findall(c))
        for cid in ids:
            if cid in found:
                continue
            # prefer a paragraph where the id is accompanied by a highlight or substantial text
            found[cid] = para
            continue
    # upgrade to a better paragraph if the id appears in several places
    for para in paragraphs:
        ids = list(dict.fromkeys(ID_RE.findall(para["text"])))
        for cid in ids:
            current = found.get(cid)
            if current is None:
                found[cid] = para
                continue
            cur_has_hl = bool(current.get("spans"))
            new_has_hl = bool(para.get("spans"))
            if new_has_hl and not cur_has_hl:
                found[cid] = para
            elif new_has_hl and cur_has_hl and not current.get("in_table") and para.get("in_table"):
                pass
            elif new_has_hl and cur_has_hl and current.get("in_table") and not para.get("in_table"):
                found[cid] = para
    return found


# ------------------------------------------------------------------ card building


def build_card(rec: dict[str, Any], paragraphs: list[dict[str, Any]],
               uncertainties: list[dict[str, str]]) -> dict[str, Any]:
    cid = rec["candidate_id"]
    para = rec.get("paragraph")
    anchor_found = isinstance(para, dict) and "paragraph_index" in para
    if not anchor_found:
        uncertainties.append({"item": cid, "reason": "candidate anchor not located in the Word manuscript"})
        para = None

    context = {"prev": "", "current": "", "next": ""}
    evidence_quote = ""
    anchor_text = ""
    anchor_offsets: list[int] | None = None
    locator = "word/document.xml#anchor-not-found"
    para_comments: list[str] = []
    group_meta = rec.get("group")

    if para is not None:
        pidx = para["paragraph_index"]
        sentences = sentence_spans(para["text"])
        if group_meta:
            members = rec.get("members") or [str(m) for m in (group_meta.get("members") or [])]
            present = [m for m in members if m in para["text"]]
            anchor_text = " / ".join(present) if present else normalize_ws(para["text"])
            evidence_quote = normalize_ws(para["text"]).strip()
            # find offsets of first member and last member to crop if desired
            positions = [para["text"].find(m) for m in members if m in para["text"]]
            if positions:
                anchor_offsets = [min(positions), max(positions) + len(members[-1])]
            locator = f"word/document.xml#p{pidx + 1}; candidates.txt:{para.get('dump_line', 1)}"
        else:
            spans = rec.get("spans") or []
            if not spans and para["spans"]:
                spans = para["spans"]
            if spans:
                texts = [clean_anchor(s["text"]) for s in spans]
                texts = [t for t in texts if t]
                anchor_text = " / ".join(texts) if texts else clean_anchor(para["text"])
                anchor_offsets = [spans[0].get("start", 0), spans[-1].get("end", len(para["text"]))]
                pieces = []
                for s in spans:
                    start = s.get("start", 0)
                    end = s.get("end", len(para["text"]))
                    sent = sentence_at(para["text"], start, end)
                    if sent and sent not in pieces:
                        pieces.append(sent)
                evidence_quote = "".join(pieces).strip() if pieces else normalize_ws(para["text"])
            else:
                meta = rec.get("meta") or {}
                listed = normalize_ws(str(meta.get("text") or meta.get("quote") or meta.get("span") or ""))
                anchor_text = clean_anchor(listed) if listed else clean_anchor(para["text"])
                evidence_quote = listed or normalize_ws(para["text"]).strip()
                if listed:
                    locator = f"input.json candidate; word/document.xml#p{pidx + 1}; candidates.txt:{para.get('dump_line', 1)}"
                else:
                    locator = f"word/document.xml#p{pidx + 1}; candidates.txt:{para.get('dump_line', 1)}"
                anchor_offsets = None
            if group_meta is None and not spans and not anchor_text:
                anchor_text = clean_anchor(para["text"])
        if not locator.startswith("word/document.xml#p") and not locator.startswith("input.json candidate; word/document.xml#p"):
            locator = f"word/document.xml#p{pidx + 1}; candidates.txt:{para.get('dump_line', 1)}"
        if not evidence_quote:
            evidence_quote = normalize_ws(para["text"])
        i = paragraphs.index(para)
        context = {
            "prev": normalize_ws(paragraphs[i - 1]["text"]) if i > 0 else "",
            "current": normalize_ws(para["text"]),
            "next": normalize_ws(paragraphs[i + 1]["text"]) if i + 1 < len(paragraphs) else "",
        }
        para_comments = list(para.get("comments", []))
    else:
        meta = rec.get("meta") or {}
        anchor_text = clean_anchor(str(meta.get("text") or meta.get("quote") or meta.get("span") or ""))
        evidence_quote = anchor_text

    evidence_quote = evidence_quote.strip()
    verbatim = bool(para is not None and evidence_quote and evidence_quote in para["text"])
    if para is not None and not verbatim:
        # whitespace-normalised fallback is still recorded honestly
        verbatim = normalize_ws(evidence_quote) in normalize_ws(para["text"])
    if not verbatim and para is not None:
        uncertainties.append({"item": cid, "reason": "evidence quote could not be verified verbatim against the paragraph"})

    labels = [name for name, pat in FEATURE_PATTERNS if pat.search(anchor_text) or pat.search(evidence_quote)]
    labels = list(dict.fromkeys(labels))
    card = {
        "candidate_id": cid,
        "discovery": rec.get("source", "unknown"),
        "anchor_verified": bool(para is not None and verbatim),
        "anchor_text": anchor_text,
        "anchor_offsets": anchor_offsets,
        "evidence_quote": evidence_quote,
        "evidence_quote_verbatim": verbatim,
        "evidence_locator": locator,
        "paragraph_index": para["paragraph_index"] if para is not None else None,
        "context": context,
        "comments": para_comments,
        "group": group_meta,
        "observed_features": labels,
        "surface_trigger_note": "形式触发不自动代表清单正式命中，也不自动代表应修改",
    }
    if group_meta:
        card["group_members"] = rec.get("members") or group_meta.get("members") or []
        card["group_anchor"] = rec.get("anchor") or group_meta.get("paragraph_anchor") or ""
    return card


# ------------------------------------------------------------------ baseline judgment


def contract_fields() -> tuple[str, ...]:
    return (
        "candidate_id", "expression_features", "verdict", "contextual_function",
        "evidence_quote", "evidence_locator", "handling_direction",
    )


def packaging_lead(anchor_text: str) -> tuple[str, str]:
    m = PACKAGING_RE.match(anchor_text or "")
    if not m:
        return "", ""
    lead = m.group(0).strip()
    rest = anchor_text[m.end():].strip()
    rest = re.sub(r"^[，,、：:\s]+", "", rest)
    return lead, rest


def protected_cues(text: str) -> list[str]:
    hits = []
    for label, _name, _key in PROTECTED_CUES:
        for name, pat in FEATURE_PATTERNS:
            if name == label and pat.search(text or ""):
                hits.append(key_for_label(label))
                break
    return list(dict.fromkeys(hits))


def key_for_label(label: str) -> str:
    for name, _n, key in PROTECTED_CUES:
        if name == label:
            return key
    return "entities"


def baseline_judge(card: dict[str, Any]) -> dict[str, Any]:
    anchor = card.get("anchor_text") or ""
    quote = card.get("evidence_quote") or ""
    ctx = card.get("context") or {}
    current = ctx.get("current") or ""
    around = " ".join([current, ctx.get("prev") or "", ctx.get("next") or ""])
    comments = " ".join(card.get("comments") or [])
    labels = card.get("observed_features") or []

    # 1. removable sentence-initial packaging lead-in (never the ordinals)
    lead, rest = packaging_lead(anchor)
    if lead:
        protected = [rest] if rest else []
        return decision_dict(
            card,
            verdict="应修改",
            contextual_function="句首空泛引导语/无信息包装，只起强调或过渡作用，删去后命题与论证完整",
            handling_direction=(
                f"应修改：仅清理句首引导语「{lead}」，保留其后全部命题内容、数字、引证、"
                "适用范围与否定限定；不改写原文其他部分，不扩大候选范围。"
            ),
            protected_content=protected,
            revise_scope=lead,
            decision_basis="candidate anchor is a removable discourse lead-in with no propositional content",
            decision_rule="packaging_lead_in",
        )

    # 2. pure empty emphasis without a specific object
    if EMPTY_EMPHASIS_RE.match(anchor or ""):
        return decision_dict(
            card,
            verdict="应修改",
            contextual_function="空泛评价/无信息强调，没有给出具体依据、对象或证据",
            handling_direction=(
                "应修改：仅删除该空泛评价套话或将其替换为具体证据表述；"
                "保留被评价对象、已有事实、数字与限定成分；不改写原文其他部分。"
            ),
            protected_content=[],
            revise_scope=anchor,
            decision_basis="candidate anchor is a bare importance/evaluation claim without content",
            decision_rule="empty_emphasis",
        )

    # 3. protected academic functions in the anchor itself
    cue_keys = protected_cues(anchor)
    if cue_keys:
        names = []
        for key in cue_keys:
            for label, func_name, _k in PROTECTED_CUES:
                if key_for_label(label) == key and func_name not in names:
                    names.append(func_name)
        primary = names[0] if names else "受保护学术功能"
        return decision_dict(
            card,
            verdict="应保留",
            contextual_function=primary + "；该表达承担实质学术功能，形式触发不构成编辑问题",
            handling_direction=(
                f"应保留：保护其承担的{primary}，不删除、不削弱、不改写原文；"
                "形式命中仅作观察特征记录。"
            ),
            protected_content=cue_keys,
            revise_scope="",
            decision_basis="anchor carries protected cues: " + ", ".join(cue_keys),
            decision_rule="protected_function",
        )

    # 3b. over-extrapolated management prescription from limited/observational evidence
    looks_prescriptive = bool(PRESCRIPTIVE_RE.search(anchor) and ACTION_RE.search(anchor))
    if looks_prescriptive and LIMITED_DESIGN_RE.search(around + comments) and not EXPERIMENTAL_RE.search(around):
        return decision_dict(
            card,
            verdict="应修改",
            contextual_function="从观察性/相关性证据过度外推的管理处方，处方力度超出研究设计支持范围",
            handling_direction=(
                "应修改：仅将该管理处方降为与观察性证据相称的限定表述（如提示可能有助于、"
                "尚需干预试验验证）；保留研究结果方向、数据范围与限定信息；不改写原文其他部分。"
            ),
            protected_content=["entities", "evidence_limits"],
            revise_scope=anchor,
            decision_basis="prescriptive management wording in a limited/observational design context",
            decision_rule="overextended_prescription",
        )
    if looks_prescriptive and not EXPERIMENTAL_RE.search(around):
        return decision_dict(
            card,
            verdict="应保留",
            contextual_function="管理启示/政策建议：提出行动方向，尚需结合研究设计核验外推力度",
            handling_direction="应保留：保留建议内容与限定语境，不删除、不削弱、不改写原文。",
            protected_content=["entities"],
            revise_scope="",
            decision_basis="prescriptive wording without signs of over-extrapolation",
            decision_rule="recommendation_without_overreach",
        )

    # 4. navigation / enumeration
    if "numbered_structure" in labels or re.search(r"其一|其二|第一[，,、]|第二[，,、]|首先|其次|再次|最后", anchor):
        group = card.get("group") or {}
        boundary = str(group.get("reference_boundary") or "")
        extra = f"；组映射说明：{boundary}" if boundary else ""
        return decision_dict(
            card,
            verdict="应保留",
            contextual_function="段内并列枚举/结构导航，用于组织实质内容，不等同连续段首机械编号" + extra,
            handling_direction=(
                "应保留：保留枚举项及其引导的实质内容与顺序，不当作空泛包装删除或改写；"
                "形式命中仅作观察特征记录。"
            ),
            protected_content=["navigation", "entities"],
            revise_scope="",
            decision_basis="paragraph-internal enumeration organizes substantive items",
            decision_rule="enumeration_navigation",
        )

    # 5. measurement cross-validation / result interpretation
    if re.search(r"相互印证|互证|相互吻合|高度一致|结果一致|共同支持", anchor):
        return decision_dict(
            card,
            verdict="应保留",
            contextual_function="测量互证：不同指标或测量结果相互印证，是证据链的一部分",
            handling_direction="应保留：保护测量互证表述，不删除、不削弱、不改写原文。",
            protected_content=["cross_validation"],
            revise_scope="",
            decision_basis="anchor states cross-validation between measurements",
            decision_rule="measurement_cross_validation",
        )
    if "comparison" in labels:
        return decision_dict(
            card,
            verdict="应保留",
            contextual_function="比较基线/对照：给出比较对象、方向与幅度，属于正常结果表述",
            handling_direction="应保留：保护比较对象、基线与结果方向，不删除、不削弱、不改写原文。",
            protected_content=["comparison_basis", "entities"],
            revise_scope="",
            decision_basis="comparison carries baseline and result information",
            decision_rule="comparison_baseline",
        )
    if re.search(r"然而|但是|尽管|虽然|因此|因而|由于|从而|进而|反之", anchor):
        return decision_dict(
            card,
            verdict="应保留",
            contextual_function="逻辑衔接：承载因果、转折或限定关系，是论证链的一部分",
            handling_direction="应保留：保护因果/转折/限定关系，不删除、不削弱、不改写原文。",
            protected_content=["chapter_role"],
            revise_scope="",
            decision_basis="connective encodes a logical relation used by the argument",
            decision_rule="logical_connective",
        )

    # 7. result interpretation or conservative default
    if re.search(r"表明|显示|提示|说明|解释为|可能反映|与.{0,10}(?:有关|相关)", anchor):
        return decision_dict(
            card,
            verdict="应保留",
            contextual_function="结果解释/观察结果表述，保留了证据强度与限定语",
            handling_direction="应保留：保护结果解释及限定语，不删除、不削弱、不改写原文。",
            protected_content=["interpretation", "evidence_limits"],
            revise_scope="",
            decision_basis="result interpretation with hedged wording",
            decision_rule="result_interpretation",
        )
    return decision_dict(
        card,
        verdict="应保留",
        contextual_function="正常学术表达：未发现无信息包装，形式触发不自动构成编辑问题",
        handling_direction="应保留：不改写、不删除、不削弱原句信息与限定成分。",
        protected_content=["entities"],
        revise_scope="",
        decision_basis="conservative default: a surface trigger alone is not an editing problem",
        decision_rule="conservative_default_keep",
    )


def decision_dict(card: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
    fields = {
        "candidate_id": card["candidate_id"],
        "expression_features": (
            "观察到：" + "、".join(card.get("observed_features") or [])
            + "；形式触发不自动代表清单正式命中或应修改。"
            if card.get("observed_features")
            else "观察到普通学术表述；未触发机械特征标签；形式触发不自动代表应修改。"
        ),
        "feature_labels": card.get("observed_features") or [],
        "verdict": kwargs["verdict"],
        "contextual_function": kwargs["contextual_function"],
        "evidence_quote": card.get("evidence_quote") or "",
        "anchor_text": card.get("anchor_text") or "",
        "evidence_locator": card.get("evidence_locator") or "",
        "handling_direction": kwargs["handling_direction"],
        "protected_content": kwargs.get("protected_content") or [],
        "revise_scope": kwargs.get("revise_scope") or "",
        "decision_basis": kwargs.get("decision_basis") or "",
        "decision_rule": kwargs.get("decision_rule") or "",
        "anchor_verified": bool(card.get("anchor_verified")),
    }
    return fields


# ------------------------------------------------------------------ decisions + gate


def read_decisions(path: Path) -> tuple[dict[str, dict[str, Any]], list[dict[str, str]]]:
    errors: list[dict[str, str]] = []
    if not path.is_file():
        return {}, errors
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append({"item": str(path), "reason": f"unreadable decisions file: {exc}"})
        return {}, errors
    items: list[Any]
    if isinstance(raw, dict) and "decisions" in raw:
        raw_dec = raw["decisions"]
        if isinstance(raw_dec, list):
            items = raw_dec
        elif isinstance(raw_dec, dict):
            items = [dict(v, candidate_id=k) for k, v in raw_dec.items() if isinstance(v, dict)]
        else:
            errors.append({"item": str(path), "reason": "decisions field must be a list or object"})
            return {}, errors
    elif isinstance(raw, dict):
        items = [dict(v, candidate_id=k) for k, v in raw.items() if isinstance(v, dict)]
    elif isinstance(raw, list):
        items = raw
    else:
        errors.append({"item": str(path), "reason": "decisions file must be a JSON object or list"})
        return {}, errors
    out: dict[str, dict[str, Any]] = {}
    for item in items:
        if not isinstance(item, dict):
            errors.append({"item": "decisions", "reason": "decision entry is not an object"})
            continue
        cid = str(item.get("candidate_id") or item.get("id") or "").strip()
        if not cid:
            errors.append({"item": "decisions", "reason": "decision entry without candidate_id"})
            continue
        out[cid] = item
    return out, errors


def gate_decision(proposed: dict[str, Any], card: dict[str, Any],
                  baseline: dict[str, Any], source: str) -> tuple[dict[str, Any], list[str]]:
    """Fail-closed invariant gate: never accept a revise verdict that would drop
    protected academic content."""
    notes: list[str] = []
    verdict = str(proposed.get("verdict") or "").strip()
    if verdict not in ("应修改", "应保留"):
        notes.append("invalid verdict; conservative baseline 应保留 used")
        verdict = "应保留"
    anchor = card.get("anchor_text") or ""
    lead, rest = packaging_lead(anchor)
    cues = protected_cues(anchor)
    revise_scope = str(proposed.get("revise_scope") or "").strip()
    protected = proposed.get("protected_content")
    if isinstance(protected, str):
        protected = [protected]
    if not isinstance(protected, list):
        protected = []

    if verdict == "应修改":
        if lead:
            if not revise_scope or revise_scope != lead:
                revise_scope = lead
            if rest and rest not in protected:
                protected.append(rest)
            notes.append("revise scope restricted to discourse lead-in; remainder recorded as protected")
        else:
            floor = baseline.get("decision_rule")
            if cues and floor != "overextended_prescription":
                notes.append("gate blocked 应修改 on protected academic function; flipped to 应保留")
                verdict = "应保留"
                protected = cues
                revise_scope = ""
            elif not revise_scope:
                notes.append("revise scope missing; using anchor text as minimal scope")
                revise_scope = anchor
        if verdict == "应修改":
            direction = str(proposed.get("handling_direction") or "")
            if not direction or "改写全文" in direction or "重写全文" in direction:
                direction = baseline["handling_direction"]
                notes.append("handling direction replaced by bounded template")
            elif "保留" not in direction and "不改写" not in direction:
                direction = direction.rstrip("。；; ") + "；保留其余命题内容与限定成分，不改写原文。"
                notes.append("handling direction appended with preservation clause")
            proposed["handling_direction"] = direction
    if verdict == "应保留":
        if not protected:
            protected = cues or ["entities"]
        revise_scope = ""
        direction = str(proposed.get("handling_direction") or "").strip()
        if not direction or ("不删除" not in direction and "不改写" not in direction):
            direction = (
                "应保留：保护该候选承担的语境功能与限定成分，不删除、不削弱、不改写原文；"
                "形式命中仅作观察特征记录。"
            )
            notes.append("handling direction normalised for keep verdict")
        proposed["handling_direction"] = direction

    result = {
        "candidate_id": card["candidate_id"],
        "expression_features": proposed.get("expression_features") or baseline["expression_features"],
        "feature_labels": baseline.get("feature_labels") or [],
        "verdict": verdict,
        "contextual_function": str(proposed.get("contextual_function") or baseline["contextual_function"]).strip(),
        "evidence_quote": card.get("evidence_quote") or "",
        "anchor_text": anchor,
        "evidence_locator": card.get("evidence_locator") or "",
        "handling_direction": str(proposed.get("handling_direction") or baseline["handling_direction"]).strip(),
        "protected_content": protected,
        "revise_scope": revise_scope,
        "decision_basis": str(proposed.get("decision_basis") or baseline.get("decision_basis") or "").strip(),
        "decision_rule": baseline.get("decision_rule") if source == "baseline_rules" else "agent_decision+gate",
        "decision_source": source,
        "anchor_verified": bool(card.get("anchor_verified")),
        "gate_notes": notes,
    }
    return result, notes


# ------------------------------------------------------------------ ledger + finalize


def build_ledger(input_dir: Path, work: Path) -> dict[str, Any]:
    uncertainties: list[dict[str, str]] = []
    case_path = find_case_file(input_dir)
    case: dict[str, Any] = {}
    if case_path is None:
        uncertainties.append({"item": "input.json", "reason": "no input.json or case.json under the input directory"})
    else:
        case = load_json(case_path, uncertainties)
    case_id = str(case.get("case_id") or case.get("id") or "").strip()
    if not case_id and case_path is not None:
        m = re.search(r"([A-Z]{1,2}\d{2})", case_path.parent.name + " " + case_path.name)
        case_id = m.group(1) if m else ""
    docx_path = resolve_docx(input_dir, case, case_path)
    paragraphs: list[dict[str, Any]] = []
    doc_sha = ""
    if docx_path is None:
        uncertainties.append({"item": "material", "reason": "no .docx manuscript found under the input directory"})
    else:
        try:
            doc_sha = hashlib.sha256(docx_path.read_bytes()).hexdigest()
            paragraphs = parse_docx(docx_path)["paragraphs"]
        except Exception as exc:  # noqa: BLE001 - still write result.json
            uncertainties.append({"item": str(docx_path), "reason": f"docx parse failed: {exc}"})
    write_candidates_dump(work, paragraphs, case_id)
    records = extract_candidates(case, case_id, paragraphs, uncertainties)
    cards = [build_card(rec, paragraphs, uncertainties) for rec in records]
    for card in cards:
        baseline = baseline_judge(card)
        card["baseline_verdict"] = baseline["verdict"]
        card["baseline_rule"] = baseline["decision_rule"]
    return {
        "schema": "anchor-evidence-ledger/v1",
        "case_id": case_id,
        "manuscript": str(docx_path) if docx_path else "",
        "manuscript_filename": docx_path.name if docx_path else "",
        "manuscript_sha256": doc_sha,
        "paragraph_count": len(paragraphs),
        "candidate_count": len(cards),
        "candidates": cards,
        "uncertainties": uncertainties,
        "input_case_path": str(case_path) if case_path else "",
        "output_contract_template": case.get("output_contract"),
    }


def finalize(ledger: dict[str, Any], decisions: dict[str, dict[str, Any]],
             decision_errors: list[dict[str, str]]) -> tuple[dict[str, Any], str, str]:
    uncertainties: list[dict[str, str]] = list(ledger.get("uncertainties") or [])
    uncertainties.extend(decision_errors)
    cards = ledger.get("candidates") or []
    if not cards:
        uncertainties.append({"item": "candidates", "reason": "no candidates were located"})
    judgments: list[dict[str, Any]] = []
    audit: list[dict[str, Any]] = []
    used_ids: set[str] = set()
    for card in cards:
        cid = card["candidate_id"]
        baseline = baseline_judge(card)
        if cid in decisions:
            proposed = dict(decisions[cid])
            source = "agent_decisions"
            used_ids.add(cid)
        else:
            proposed = dict(baseline)
            source = "baseline_rules"
        if source == "agent_decisions" and not str(proposed.get("verdict") or "").strip():
            uncertainties.append({"item": cid, "reason": "agent decision has no verdict; baseline used"})
            proposed = dict(baseline)
            source = "baseline_rules"
        final, notes = gate_decision(proposed, card, baseline, source)
        judgments.append(final)
        audit.append({
            "candidate_id": cid,
            "anchor_verified": bool(card.get("anchor_verified")),
            "anchor_offsets": card.get("anchor_offsets"),
            "evidence_quote_verbatim": bool(card.get("evidence_quote_verbatim")),
            "protected_cues": protected_cues(card.get("anchor_text") or ""),
            "decision_source": source,
            "decision_rule": final.get("decision_rule"),
            "gate_notes": notes,
        })
    extra_ids = [cid for cid in decisions if cid not in {c["candidate_id"] for c in cards}]
    if extra_ids:
        uncertainties.append({"item": "candidate_scope",
                              "reason": "decisions contained ids outside the candidate list; ignored: " + ", ".join(sorted(extra_ids))})
    gaps: list[str] = []
    for item in judgments:
        for key in contract_fields():
            if not str(item.get(key) or "").strip():
                gaps.append(f"{item.get('candidate_id')}: missing {key}")
        if item.get("verdict") not in ("应修改", "应保留"):
            gaps.append(f"{item.get('candidate_id')}: verdict must be 应修改 or 应保留")
    for gap in gaps:
        uncertainties.append({"item": "delivery", "reason": gap})

    evidence = [
        {
            "candidate_id": item["candidate_id"],
            "evidence_locator": item["evidence_locator"],
            "evidence_quote": item["evidence_quote"],
            "anchor_text": item["anchor_text"],
            "anchor_verified": item["anchor_verified"],
            "context_paragraph": next((c["context"]["current"] for c in cards if c["candidate_id"] == item["candidate_id"]), ""),
        }
        for item in judgments
    ]
    has_unverified = any(not j.get("anchor_verified") for j in judgments)
    invalid_decision = bool(decision_errors) or bool(extra_ids) or any(u.get("reason", "").startswith("agent decision") for u in uncertainties)
    docx_missing = not ledger.get("manuscript")
    if docx_missing:
        outcome, reason = "failed", "missing Word manuscript"
    elif not judgments:
        outcome, reason = "undetermined", "no candidate anchors could be located"
    elif gaps or has_unverified or invalid_decision:
        outcome, reason = "partial", "some anchors, decisions, or required fields are incomplete"
    else:
        outcome, reason = "success", f"{len(judgments)} candidates anchored and judged from Word evidence"

    status = STATUS_MAP[outcome] if outcome in ("success", "undetermined") else ""
    if outcome == "failed":
        status = "失败：" + reason
    elif outcome == "partial":
        status = "部分完成：" + reason
    elif outcome == "undetermined":
        status = "无法判断：" + reason

    template = ledger.get("output_contract_template")
    contract: dict[str, Any] = {}
    if isinstance(template, dict):
        contract = json.loads(json.dumps(template, ensure_ascii=False))
    elif isinstance(template, list):
        contract = {str(k): None for k in template}
    result = {
        "judgments": judgments,
        "candidate_count": len(judgments),
        "summary": {
            "应修改": sum(1 for j in judgments if j["verdict"] == "应修改"),
            "应保留": sum(1 for j in judgments if j["verdict"] == "应保留"),
        },
    }
    payload: dict[str, Any] = {
        "case_id": ledger.get("case_id") or "",
        "result": result,
        "evidence": evidence,
        "status": status,
        "uncertainties": uncertainties,
        "output_contract": contract,
        "outcome": outcome,
        "status_reason": reason,
        "skill": "anchor-evidence-ledger",
        "skill_version": "1.0.0",
        "rewrite_performed": False,
        "candidate_scope_expanded": False,
        "anchor_audit": audit,
        "manuscript": ledger.get("manuscript") or "",
        "manuscript_sha256": ledger.get("manuscript_sha256") or "",
    }
    contract["case_id"] = payload["case_id"]
    contract["result"] = payload["result"]
    contract["evidence"] = payload["evidence"]
    contract["status"] = payload["status"]
    contract["uncertainties"] = payload["uncertainties"]
    return payload, outcome, reason


if __name__ == "__main__":
    raise SystemExit(main())
