#!/usr/bin/env python3
"""sentence-function-review: judge each flagged sentence by the job it does.

The unit of review is the sentence that contains a script-flagged candidate,
not a surface-pattern ledger. The script extracts the sentence, its neighbours,
comments and author-scope notes, then asks whether removing the highlight would
drop a definition, scope limit, method step, evidence boundary or navigation.
A surface hit is recorded as an observation. The manuscript is never rewritten
and the candidate list is never extended.
"""
from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
ID_RE = re.compile(r"(?<![A-Za-z0-9])([A-Z]{1,2}\d{2}-\d{1,3})(?![A-Za-z0-9])")
WS_RE = re.compile(r"[ \t\u00a0\u3000]+")
SENT_RE = re.compile(r"[^。！？!?；;\n]+(?:[。！？!?；;]+|\n+|$)")
LIST_KEYS = ("candidates", "candidate_list", "script_candidates", "anchors", "items")

# Closed lead-ins only. Ordinals such as 首先/第一/其一 are navigation, not packaging.
LEAD_RE = re.compile(
    r"^(值得注意的是|需要强调的是|需要指出的是|需要说明的是|值得一提的是|"
    r"不可忽视的是|不可否认的是|众所周知|显而易见|毫无疑问|毋庸置疑|不难发现|"
    r"综上所述|总而言之|总之|由此可见|不仅如此|更重要的是|更为重要的是)"
    r"[，,、：:]"
)
EMPTY_RE = re.compile(
    r"^(?:.{0,12}?(?:具有|有着|发挥(?:着)?)(?:重要|重大|深远|关键)的?"
    r"(?:理论|现实|实践)?(?:意义|作用|价值)|"
    r".{0,8}?(?:至关重要|极其重要|意义重大|影响深远))"
    r"[。！!；;]*$"
)
PRESCRIBE_RE = re.compile(r"(必须|应当|应该|务必|亟需|应立即|有必要|应全面|应严格)")
ACTION_RE = re.compile(r"(推广|推行|实施|采用|禁止|禁牧|禁渔|管控|干预|立法|监管|政策)")
LIMITED_RE = re.compile(r"(观察性|横断面|调查|相关|样本|局限|尚不能|不能(?:证明|推断)|因果)")
EXPERIMENT_RE = re.compile(r"(随机对照|RCT|干预试验|实验组|现场试验)")
LOCK_RE = re.compile(r"(锁定|不得修改|不得删改|只读|保持原文|不可改动)")
ORDINAL_RE = re.compile(r"其一|其二|其三|其四|其五|第一[，,、]|第二[，,、]|首先|其次|再次|最后")

FUNCTIONS = (
    ("definition", re.compile(r"定义为|是指|指的是|界定为|称为|操作定义|概念界定"), "正式定义或概念界定", "definitions"),
    ("scope", re.compile(r"仅适用于|只适用于|适用于|不适用于|限于|仅限于|前提是|条件下|除非"), "适用条件或范围限定", "scope_limits"),
    ("negation", re.compile(r"尚未|未开展|未发现|未证明|未能|不能|并非|不等同|不代表|不应|不得|没有证据|不显著"), "否定范围或未完成状态", "scope_limits"),
    ("method", re.compile(r"第一步|第二步|步骤[一二三四五1-9]|依次|先.{1,30}再"), "方法步骤或操作顺序", "method_steps"),
    ("evidence", re.compile(r"样本量?|局限|仅基于|受限于|尚需|尚待|有待|谨慎|提示|可能|初步|观察性|横断面|不能外推|未达到统计学显著|无统计学显著|差异无统计学意义"), "证据边界或结论限制", "evidence_limits"),
    ("cross", re.compile(r"相互印证|互证|相互吻合|高度一致|结果一致|共同支持"), "测量互证", "cross_validation"),
    ("compare", re.compile(r"与.{1,24}(?:相比|比较)|相较于|相比之下|不同于|高于|低于"), "比较基线", "comparison_basis"),
    ("interpret", re.compile(r"表明|显示|提示|说明|解释为|可能反映|与.{0,10}(?:有关|相关)"), "带限定的结果解释", "interpretation"),
)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Sentence-function review")
    p.add_argument("--input", type=Path, default=Path("/input"))
    p.add_argument("--work", type=Path, default=Path("/app/work"))
    p.add_argument("--output", type=Path, default=Path("/app/output"))
    p.add_argument("--stage", choices=("all", "prepare", "finalize"), default="all")
    p.add_argument("--decisions", type=Path, default=None)
    return p.parse_args(argv)


def norm(text: str) -> str:
    return WS_RE.sub(" ", (text or "").strip())


def load_case(input_dir: Path) -> tuple[dict[str, Any], Path | None, list[dict[str, str]]]:
    notes: list[dict[str, str]] = []
    path = None
    for name in ("input.json", "case.json"):
        cand = input_dir / name
        if cand.is_file():
            path = cand
            break
    if path is None and input_dir.is_dir():
        found = sorted(input_dir.rglob("*.json"), key=lambda p: (len(p.parts), str(p)))
        path = found[0] if found else None
    case: dict[str, Any] = {}
    if path is not None:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                case = raw
            else:
                notes.append({"item": str(path), "reason": "case file is not a JSON object"})
        except (OSError, json.JSONDecodeError) as exc:
            notes.append({"item": str(path), "reason": f"unreadable: {exc}"})
    else:
        notes.append({"item": "input.json", "reason": "case JSON not found"})
    return case, path, notes


def find_docx(input_dir: Path, case: dict[str, Any], case_path: Path | None) -> Path | None:
    names: list[str] = []
    material = case.get("material")
    if isinstance(material, dict):
        for key in ("path", "filename", "file"):
            val = material.get(key)
            if isinstance(val, str) and val.strip():
                names.append(val.strip())
    bases = [input_dir]
    if case_path is not None:
        bases.insert(0, case_path.parent)
    for name in names:
        for base in bases:
            for cand in (base / name, base / "materials" / Path(name).name, base / Path(name).name):
                if cand.is_file():
                    return cand
    if input_dir.is_dir():
        docs = sorted(p for p in input_dir.rglob("*.docx") if p.is_file() and not p.name.startswith("~$"))
        if docs:
            return docs[0]
    return None


def highlighted(run: ET.Element) -> bool:
    for node in run.iter(f"{{{W}}}highlight"):
        val = (node.get(f"{{{W}}}val") or "").strip().lower()
        if val and val not in {"none", "clear", "white"}:
            return True
    for node in run.iter(f"{{{W}}}shd"):
        fill = (node.get(f"{{{W}}}fill") or "").strip().upper()
        if fill and fill not in {"AUTO", "FFFFFF", "NONE"}:
            return True
    return False


def parse_docx(path: Path) -> list[dict[str, Any]]:
    with zipfile.ZipFile(path) as zf:
        names = set(zf.namelist())
        xml = zf.read("word/document.xml")
        comments_xml = zf.read("word/comments.xml") if "word/comments.xml" in names else None
    comments: dict[str, str] = {}
    if comments_xml is not None:
        root = ET.fromstring(comments_xml)
        for node in root.iter(f"{{{W}}}comment"):
            cid = node.get(f"{{{W}}}id") or ""
            text = "".join(t.text or "" for t in node.iter(f"{{{W}}}t")).strip()
            if cid:
                comments[cid] = text
    root = ET.fromstring(xml)
    paragraphs: list[dict[str, Any]] = []

    def walk(elem: ET.Element, in_table: bool) -> None:
        for child in list(elem):
            if child.tag == f"{{{W}}}p":
                para = read_paragraph(child, comments, in_table)
                if para["text"].strip() or para["spans"]:
                    para["index"] = len(paragraphs)
                    paragraphs.append(para)
                continue
            walk(child, in_table or child.tag == f"{{{W}}}tbl")

    body = root.find(f"{{{W}}}body")
    walk(body if body is not None else root, False)
    return paragraphs


def read_paragraph(p: ET.Element, comments: dict[str, str], in_table: bool) -> dict[str, Any]:
    parts: list[str] = []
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

    def visit(node: ET.Element) -> None:
        nonlocal active_start
        if node.tag == f"{{{W}}}commentRangeStart" or node.tag == f"{{{W}}}commentReference":
            cid = node.get(f"{{{W}}}id") or ""
            if cid and cid not in comment_ids:
                comment_ids.append(cid)
            return
        if node.tag == f"{{{W}}}r":
            text = "".join(t.text or "" for t in node.iter(f"{{{W}}}t"))
            if not text:
                return
            pos = len("".join(parts))
            if highlighted(node):
                if not active:
                    active_start = pos
                active.append(text)
            else:
                flush(pos)
            parts.append(text)
            return
        for child in list(node):
            visit(child)

    for child in list(p):
        visit(child)
    flush(len("".join(parts)))
    return {
        "text": "".join(parts),
        "spans": spans,
        "comments": [comments[c] for c in comment_ids if c in comments],
        "in_table": in_table,
    }


def sentences(text: str) -> list[tuple[int, int]]:
    out = []
    for m in SENT_RE.finditer(text or ""):
        s, e = m.start(), m.end()
        while s < e and text[s].isspace():
            s += 1
        while e > s and text[e - 1].isspace():
            e -= 1
        if s < e:
            out.append((s, e))
    return out or ([(0, len(text))] if text else [])


def sentence_around(text: str, start: int, end: int) -> tuple[str, str, str]:
    spans = sentences(text)
    idx = 0
    for i, (s, e) in enumerate(spans):
        if s <= start < e or s < end <= e or (start <= s and end >= e):
            idx = i
            break
    cur = text[spans[idx][0]:spans[idx][1]].strip() if spans else text.strip()
    prev = text[spans[idx - 1][0]:spans[idx - 1][1]].strip() if idx > 0 else ""
    nxt = text[spans[idx + 1][0]:spans[idx + 1][1]].strip() if idx + 1 < len(spans) else ""
    return prev, cur, nxt


def find_para(paragraphs: list[dict[str, Any]], needle: str, need_hl: bool = False) -> dict[str, Any] | None:
    n = norm(needle)
    if not n:
        return None
    for para in paragraphs:
        if need_hl and not para["spans"]:
            continue
        if n in norm(para["text"]):
            return para
    return None


def prefix_of(case_id: str, case: dict[str, Any], paragraphs: list[dict[str, Any]]) -> str:
    m = re.match(r"^([A-Z]{1,2}\d{2})", case_id or "")
    if m:
        return m.group(1)
    for para in paragraphs:
        found = ID_RE.findall(para["text"])
        if found:
            return found[0].split("-")[0]
    for group in case.get("candidate_groups") or []:
        gid = str((group or {}).get("id") or "")
        m2 = re.match(r"^([A-Z]{1,2}\d{2})", gid)
        if m2:
            return m2.group(1)
    return "C01"


def explicit_items(case: dict[str, Any]) -> list[dict[str, Any]]:
    for key in LIST_KEYS:
        raw = case.get(key)
        if not raw:
            continue
        out = []
        if isinstance(raw, dict):
            for cid, meta in raw.items():
                rec = dict(meta) if isinstance(meta, dict) else {"text": str(meta)}
                rec["candidate_id"] = str(cid)
                out.append(rec)
        elif isinstance(raw, list):
            for item in raw:
                if isinstance(item, str) and item.strip():
                    out.append({"candidate_id": item.strip()})
                elif isinstance(item, dict):
                    cid = str(item.get("candidate_id") or item.get("id") or "").strip()
                    if cid:
                        rec = dict(item)
                        rec["candidate_id"] = cid
                        out.append(rec)
        if out:
            return out
    return []


def discover(case: dict[str, Any], case_id: str, paragraphs: list[dict[str, Any]],
             notes: list[dict[str, str]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    used: set[int] = set()

    def add(rec: dict[str, Any]) -> None:
        cid = rec["candidate_id"]
        if cid in seen:
            return
        seen.add(cid)
        records.append(rec)
        para = rec.get("paragraph")
        if isinstance(para, dict):
            used.add(para["index"])

    for item in explicit_items(case):
        quote = norm(str(item.get("text") or item.get("quote") or ""))
        para = find_para(paragraphs, quote, True) or find_para(paragraphs, quote)
        if para is None:
            for cand in paragraphs:
                if item["candidate_id"] in ID_RE.findall(cand["text"]) or any(
                    item["candidate_id"] in c for c in cand["comments"]
                ):
                    para = cand
                    break
        add({"candidate_id": item["candidate_id"], "paragraph": para, "group": None, "source": "list"})

    for group in case.get("candidate_groups") or []:
        if not isinstance(group, dict):
            continue
        gid = str(group.get("id") or "").strip()
        if not gid or gid in seen:
            continue
        anchor = str(group.get("paragraph_anchor") or "")
        members = [str(m) for m in (group.get("members") or [])]
        para = find_para(paragraphs, anchor, True) or find_para(paragraphs, anchor)
        if para is None and members:
            para = find_para(paragraphs, members[0], True)
        add({"candidate_id": gid, "paragraph": para, "group": group, "members": members, "source": "group"})

    id_paras: dict[str, dict[str, Any]] = {}
    for para in paragraphs:
        ids = ID_RE.findall(para["text"])
        for comment in para["comments"]:
            ids.extend(ID_RE.findall(comment))
        for cid in ids:
            current = id_paras.get(cid)
            # Prefer a highlighted occurrence. An unhighlighted scope note is not the anchor.
            if current is None or (para["spans"] and not current["spans"]):
                id_paras[cid] = para
    for cid, para in id_paras.items():
        if cid in seen:
            continue
        if not para["spans"] and LOCK_RE.search(para["text"] + " ".join(para["comments"])):
            continue
        add({"candidate_id": cid, "paragraph": para, "group": None, "source": "docx_id"})

    prefix = prefix_of(case_id, case, paragraphs)
    used_nums = {int(m.group(1)) for cid in seen for m in [re.search(r"-(\d+)$", cid)] if m}
    next_n = 1
    for para in paragraphs:
        if para["index"] in used or not para["spans"]:
            continue
        while next_n in used_nums:
            next_n += 1
        cid = f"{prefix}-{next_n}"
        used_nums.add(next_n)
        next_n += 1
        add({"candidate_id": cid, "paragraph": para, "group": None, "source": "highlight"})

    def sort_key(rec: dict[str, Any]) -> tuple[int, int, str]:
        para = rec.get("paragraph")
        idx = para["index"] if isinstance(para, dict) else 10**9
        m = re.search(r"-(\d+)$", rec["candidate_id"])
        return (idx, int(m.group(1)) if m else 0, rec["candidate_id"])

    records.sort(key=sort_key)
    if not records:
        notes.append({"item": "candidates", "reason": "no candidate list, group, id, or highlight found"})
    return records


def author_notes(paragraphs: list[dict[str, Any]], case: dict[str, Any]) -> list[str]:
    notes = []
    for key in ("author_scope", "edit_scope", "lock_requirements", "author_requirements"):
        val = case.get(key)
        if isinstance(val, str) and val.strip():
            notes.append(val.strip())
        elif isinstance(val, list):
            notes.extend(str(x) for x in val if str(x).strip())
    for para in paragraphs:
        blob = para["text"] + " " + " ".join(para["comments"])
        if LOCK_RE.search(blob) or "作者" in blob and "范围" in blob:
            notes.append(norm(para["text"]))
    return notes


def locked_ids(notes: list[str], paragraphs: list[dict[str, Any]]) -> set[str]:
    locked: set[str] = set()
    blob = "\n".join(notes)
    if not LOCK_RE.search(blob):
        return locked
    for note in notes:
        if LOCK_RE.search(note):
            locked.update(ID_RE.findall(note))
    for para in paragraphs:
        text = para["text"] + " " + " ".join(para["comments"])
        if LOCK_RE.search(text):
            locked.update(ID_RE.findall(text))
    return locked


def build_card(rec: dict[str, Any], paragraphs: list[dict[str, Any]],
               scope_notes: list[str], locked: set[str],
               notes: list[dict[str, str]]) -> dict[str, Any]:
    cid = rec["candidate_id"]
    para = rec.get("paragraph")
    if not isinstance(para, dict):
        notes.append({"item": cid, "reason": "candidate sentence not located in the Word manuscript"})
        return {
            "candidate_id": cid,
            "anchor_verified": False,
            "anchor_text": "",
            "sentence": "",
            "prev_sentence": "",
            "next_sentence": "",
            "paragraph": "",
            "prev_paragraph": "",
            "next_paragraph": "",
            "comments": [],
            "author_scope": scope_notes,
            "locked": cid in locked,
            "group": rec.get("group"),
            "evidence_quote": "",
            "evidence_locator": "word/document.xml#anchor-not-found",
            "observed_features": [],
        }
    spans = para["spans"]
    if rec.get("group"):
        members = rec.get("members") or []
        present = [m for m in members if m in para["text"]]
        anchor = " / ".join(present) if present else norm(para["text"])
        start = min((para["text"].find(m) for m in present), default=0)
        end = start + 1
    elif spans:
        anchor = " / ".join(norm(s["text"]) for s in spans if norm(s["text"]))
        start, end = spans[0]["start"], spans[-1]["end"]
    else:
        anchor = norm(para["text"])
        start, end = 0, len(para["text"])
    prev_s, sentence, next_s = sentence_around(para["text"], start, max(end, start + 1))
    idx = para["index"]
    quote = sentence or norm(para["text"])
    features = []
    probe = anchor + " " + sentence
    if LEAD_RE.search(anchor) or LEAD_RE.search(sentence):
        features.append("packaging_lead_in")
    if EMPTY_RE.match(anchor) or EMPTY_RE.match(sentence):
        features.append("empty_emphasis")
    if ORDINAL_RE.search(probe) or rec.get("group"):
        features.append("enumeration")
    for name, pat, _label, _key in FUNCTIONS:
        if pat.search(probe):
            features.append(name)
    return {
        "candidate_id": cid,
        "anchor_verified": bool(quote and quote in para["text"]),
        "anchor_text": anchor,
        "sentence": sentence,
        "prev_sentence": prev_s,
        "next_sentence": next_s,
        "paragraph": norm(para["text"]),
        "prev_paragraph": norm(paragraphs[idx - 1]["text"]) if idx else "",
        "next_paragraph": norm(paragraphs[idx + 1]["text"]) if idx + 1 < len(paragraphs) else "",
        "comments": list(para["comments"]),
        "author_scope": scope_notes,
        "locked": cid in locked or bool(LOCK_RE.search(para["text"] + " " + " ".join(para["comments"]))),
        "group": rec.get("group"),
        "evidence_quote": quote,
        "evidence_locator": f"word/document.xml#p{idx + 1}; sentences.txt:{para.get('dump_line', idx + 1)}",
        "observed_features": list(dict.fromkeys(features)),
        "in_table": bool(para.get("in_table")),
    }


def function_hits(text: str) -> list[tuple[str, str, str]]:
    hits = []
    for name, pat, label, key in FUNCTIONS:
        if pat.search(text or ""):
            hits.append((name, label, key))
    return hits


def lead_of(text: str) -> tuple[str, str]:
    m = LEAD_RE.match(text or "")
    if not m:
        return "", ""
    lead = m.group(0)
    rest = (text or "")[m.end():].strip()
    return lead, rest


def baseline(card: dict[str, Any]) -> dict[str, Any]:
    sentence = card.get("sentence") or card.get("anchor_text") or ""
    anchor = card.get("anchor_text") or sentence
    around = " ".join([
        card.get("prev_sentence") or "",
        sentence,
        card.get("next_sentence") or "",
        card.get("prev_paragraph") or "",
        card.get("next_paragraph") or "",
        " ".join(card.get("comments") or []),
    ])
    quote = card.get("evidence_quote") or sentence

    if card.get("locked"):
        return decide(card, "应保留", "作者锁定或只读范围",
                      "该句落在作者锁定范围内，保持原文。",
                      ["entities"], "", "author_lock",
                      f"作者范围要求保持该句：「{quote}」")
    if card.get("group") or "enumeration" in (card.get("observed_features") or []):
        return decide(card, "应保留", "段内枚举或结构导航",
                      "保留序数及其引出的实质条目，不把段内枚举当成空包装。",
                      ["navigation", "entities"], "", "enumeration",
                      f"该句用序数组织并列内容：「{quote}」")

    lead, rest = lead_of(anchor)
    if not lead:
        lead, rest = lead_of(sentence)
        if lead and anchor and lead not in anchor and anchor not in lead:
            # Highlight is not the lead-in; do not revise a different span.
            lead, rest = "", ""
    if lead and (not rest or rest in sentence or rest in (card.get("paragraph") or "")):
        protected = [rest] if rest else []
        hits = function_hits(rest or sentence)
        if hits and rest:
            protected.extend(key for _n, _l, key in hits)
        return decide(
            card, "应修改", "句首无信息引导，删去后原句命题仍在",
            f"只清理引导语「{lead}」，保留其后命题、数字和限定。",
            list(dict.fromkeys(protected)) or ["entities"], lead, "packaging_lead_in",
            f"高亮落在句首引导语，原句为：「{quote}」",
        )

    if EMPTY_RE.match(anchor) or EMPTY_RE.match(sentence):
        return decide(card, "应修改", "空泛评价，没有对象、依据或数字",
                      "只处理这句空泛评价，保留被评价对象和已有事实。",
                      [], anchor or sentence, "empty_emphasis",
                      f"该句只有重要性评价：「{quote}」")

    hits = function_hits(sentence) or function_hits(anchor)
    if hits:
        label = hits[0][1]
        keys = list(dict.fromkeys(key for _n, _l, key in hits))
        return decide(card, "应保留", label,
                      f"保护这句承担的{label}，不删除、不削弱。",
                      keys, "", "protected_function",
                      f"该句承担{label}：「{quote}」")

    if (PRESCRIBE_RE.search(sentence) and ACTION_RE.search(sentence)
            and LIMITED_RE.search(around) and not EXPERIMENT_RE.search(around)):
        return decide(card, "应修改", "观察性证据上的过强管理处方",
                      "只把处方力度降到与研究设计相称，保留结果方向和样本限制。",
                      ["entities", "evidence_limits"], anchor or sentence, "overextended_prescription",
                      f"该句提出强处方，邻近语境显示设计受限：「{quote}」")

    return decide(card, "应保留", "形式命中本身不构成编辑问题",
                  "保留该句的命题和限定，形式特征只作观察记录。",
                  ["entities"], "", "conservative_keep",
                  f"审阅原句后未见必须修改的空包装：「{quote}」")


def decide(card: dict[str, Any], verdict: str, function: str, handling: str,
           protected: list[str], scope: str, rule: str, basis: str) -> dict[str, Any]:
    features = "；".join(card.get("observed_features") or []) or "未见稳定形式标签"
    return {
        "verdict": verdict,
        "contextual_function": function,
        "handling_direction": ("应修改：" if verdict == "应修改" else "应保留：") + handling + "不改写原文。",
        "protected_content": protected,
        "revise_scope": scope,
        "decision_basis": basis,
        "decision_rule": rule,
        "expression_features": features + "。形式触发不自动代表清单正式命中，也不自动代表应修改。",
    }


def read_decisions(path: Path) -> tuple[dict[str, dict[str, Any]], list[str]]:
    if not path.is_file():
        return {}, []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {}, [f"decisions unreadable: {exc}"]
    rows = raw.get("decisions") if isinstance(raw, dict) else raw
    if isinstance(raw, dict) and rows is None:
        rows = [{"candidate_id": k, **v} if isinstance(v, dict) else {"candidate_id": k, "verdict": v}
                for k, v in raw.items()]
    out: dict[str, dict[str, Any]] = {}
    errors: list[str] = []
    if not isinstance(rows, list):
        return {}, ["decisions is not a list"]
    for row in rows:
        if not isinstance(row, dict):
            continue
        cid = str(row.get("candidate_id") or "").strip()
        if cid:
            out[cid] = row
        else:
            errors.append("decision row missing candidate_id")
    return out, errors


def gate(card: dict[str, Any], proposed: dict[str, Any], base: dict[str, Any], source: str) -> dict[str, Any]:
    notes: list[str] = []
    verdict = str(proposed.get("verdict") or "").strip()
    if verdict not in ("应修改", "应保留"):
        verdict = "应保留"
        notes.append("invalid verdict; conservative 应保留 used")
    sentence = card.get("sentence") or ""
    anchor = card.get("anchor_text") or ""
    hits = function_hits(sentence) or function_hits(anchor)
    lead, rest = lead_of(anchor)
    if not lead:
        lead, rest = lead_of(sentence)
    scope = str(proposed.get("revise_scope") or "").strip()
    protected = proposed.get("protected_content")
    if isinstance(protected, str):
        protected = [protected]
    if not isinstance(protected, list):
        protected = []

    if card.get("locked") and verdict == "应修改":
        verdict = "应保留"
        notes.append("gate blocked revision inside author lock")
    if (card.get("group") or "enumeration" in (card.get("observed_features") or [])) and verdict == "应修改":
        verdict = "应保留"
        notes.append("gate blocked revision of paragraph-internal enumeration")
    if verdict == "应修改" and hits and base.get("decision_rule") != "overextended_prescription" and not lead:
        verdict = "应保留"
        protected = [key for _n, _l, key in hits]
        notes.append("gate blocked 应修改 on a protected sentence function")
    if verdict == "应修改" and lead:
        scope = lead
        if rest and rest not in protected:
            protected.append(rest)
        notes.append("revise scope limited to the lead-in")
    if verdict == "应修改" and not scope:
        scope = anchor or sentence
        notes.append("revise scope missing; limited to the highlighted sentence span")

    function = str(proposed.get("contextual_function") or base["contextual_function"]).strip()
    quote = card.get("evidence_quote") or ""
    if quote and quote not in function:
        function = function.rstrip("。") + f"。依据原句：「{quote}」"
        notes.append("contextual function tied back to the source sentence")
    handling = str(proposed.get("handling_direction") or base["handling_direction"]).strip()
    if verdict == "应保留":
        scope = ""
        if not protected:
            protected = base.get("protected_content") or ["entities"]
        if "不删除" not in handling and "不改写" not in handling and "保持" not in handling:
            handling = base["handling_direction"]
            notes.append("keep handling restored")
    else:
        if "改写全文" in handling or "重写" in handling or "保留" not in handling:
            handling = base["handling_direction"]
            notes.append("revise handling limited to the flagged span")

    return {
        "candidate_id": card["candidate_id"],
        "expression_features": proposed.get("expression_features") or base["expression_features"],
        "verdict": verdict,
        "contextual_function": function,
        "evidence_quote": quote,
        "evidence_locator": card.get("evidence_locator") or "",
        "handling_direction": handling,
        "anchor_text": anchor,
        "sentence": sentence,
        "protected_content": protected,
        "revise_scope": scope,
        "decision_basis": str(proposed.get("decision_basis") or base["decision_basis"]),
        "decision_rule": base["decision_rule"] if source == "baseline" else "agent_review+gate",
        "decision_source": source,
        "anchor_verified": bool(card.get("anchor_verified")),
        "gate_notes": notes,
    }


def prepare(input_dir: Path, work: Path) -> dict[str, Any]:
    case, case_path, notes = load_case(input_dir)
    case_id = str(case.get("case_id") or case.get("id") or "").strip()
    docx = find_docx(input_dir, case, case_path)
    review = {
        "case_id": case_id,
        "output_contract": case.get("output_contract") or ["case_id", "result", "evidence", "status", "uncertainties"],
        "docx": str(docx) if docx else "",
        "candidates": [],
        "uncertainties": notes,
        "manuscript_missing": docx is None,
    }
    if docx is None:
        notes.append({"item": "manuscript", "reason": "missing Word manuscript"})
        return review
    try:
        paragraphs = parse_docx(docx)
    except (OSError, zipfile.BadZipFile, ET.ParseError) as exc:
        notes.append({"item": "manuscript", "reason": f"unreadable docx: {exc}"})
        review["manuscript_missing"] = True
        return review
    lines = [f"# case_id={case_id or 'unknown'}", "# one sentence-bearing paragraph per line"]
    for para in paragraphs:
        para["dump_line"] = len(lines) + 1
        lines.append(f"P{para['index'] + 1}:{norm(para['text'])}")
    (work / "sentences.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    scope = author_notes(paragraphs, case)
    locked = locked_ids(scope, paragraphs)
    cards = [build_card(rec, paragraphs, scope, locked, notes) for rec in discover(case, case_id, paragraphs, notes)]
    review["candidates"] = cards
    review["author_scope"] = scope
    review["paragraph_count"] = len(paragraphs)
    return review


def finalize(review: dict[str, Any], decisions: dict[str, dict[str, Any]],
             errors: list[str]) -> tuple[dict[str, Any], str]:
    notes = list(review.get("uncertainties") or [])
    for err in errors:
        notes.append({"item": "decisions", "reason": err})
    known = {c["candidate_id"] for c in review.get("candidates") or []}
    for cid in decisions:
        if cid not in known:
            notes.append({"item": "candidate_scope", "reason": f"ignored out-of-scope id {cid}"})
    judgments = []
    for card in review.get("candidates") or []:
        base = baseline(card)
        row = decisions.get(card["candidate_id"])
        if row:
            judged = gate(card, row, base, "agent_review")
        else:
            judged = gate(card, base, base, "baseline")
        judgments.append(judged)
    missing = bool(review.get("manuscript_missing"))
    incomplete = any(not j.get("anchor_verified") for j in judgments) or bool(notes)
    if missing:
        outcome, status, reason = "failed", "失败：missing Word manuscript", "Word manuscript missing or unreadable"
    elif not judgments:
        outcome, status, reason = "undetermined", "无法判断", "no candidates located"
    elif incomplete:
        outcome, status, reason = "partial", "部分完成", "some anchors, decisions, or scope notes need review"
    else:
        outcome, status, reason = "success", "成功", ""
    contract = list(review.get("output_contract") or [])
    for key in ("case_id", "result", "evidence", "status", "uncertainties"):
        if key not in contract:
            contract.append(key)
    payload = {
        "case_id": review.get("case_id") or "",
        "result": {
            "judgments": judgments,
            "candidate_count": len(judgments),
            "rewrite_performed": False,
            "candidate_scope_expanded": False,
        },
        "evidence": [
            {
                "candidate_id": j["candidate_id"],
                "quote": j["evidence_quote"],
                "locator": j["evidence_locator"],
                "sentence": j.get("sentence") or "",
            }
            for j in judgments
        ],
        "status": status,
        "uncertainties": notes,
        "outcome": outcome,
        "reason": reason,
        "output_contract": contract,
        "rewrite_performed": False,
        "candidate_scope_expanded": False,
    }
    for key in contract:
        payload.setdefault(key, payload.get(key, ""))
    return payload, outcome


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    args.work.mkdir(parents=True, exist_ok=True)
    args.output.mkdir(parents=True, exist_ok=True)
    review_path = args.work / "sentence_review.json"
    if args.stage in ("all", "prepare"):
        review = prepare(args.input, args.work)
        review_path.write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if args.stage == "prepare":
            print(json.dumps({"stage": "prepare", "candidates": len(review.get("candidates") or []),
                              "review": str(review_path)}, ensure_ascii=False))
            return 0
    elif review_path.is_file():
        review = json.loads(review_path.read_text(encoding="utf-8"))
    else:
        review = prepare(args.input, args.work)
        review_path.write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    decisions, errors = read_decisions(args.decisions or (args.work / "decisions.json"))
    payload, outcome = finalize(review, decisions, errors)
    (args.output / "result.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (args.output / "sentence_review.json").write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"case_id": payload["case_id"], "status": payload["status"],
                      "candidates": payload["result"]["candidate_count"]}, ensure_ascii=False))
    return 1 if outcome == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
