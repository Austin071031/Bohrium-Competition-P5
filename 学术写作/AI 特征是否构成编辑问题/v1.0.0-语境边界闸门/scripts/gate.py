#!/usr/bin/env python3
"""context-boundary-gate: downstream contextual-function adjudication.

The upstream script has already marked candidate expressions in a scientific
Word manuscript. This skill does NOT search for or rank candidates; it decides,
for each given candidate, whether the expression is a real editing problem
(应修改) or a functional academic expression that must be protected (应保留).

For every candidate it:
  1. reads the sentence and its wider context (previous/next paragraph, section
     heading, comments) from the manuscript,
  2. assigns a contextual function from a fixed boundary matrix,
  3. emits a protected boundary contract (what must not be lost),
  4. runs a severe-misjudgment invariant check before accepting any 应修改.

Outputs /app/output/result.json and /app/work/verdict_trace.json.
Stdlib only (Python 3.8+). The manuscript is read-only.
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
DEFAULT_INPUT = Path("/input")
DEFAULT_WORK = Path("/app/work")
DEFAULT_OUTPUT = Path("/app/output")

# ---------------------------------------------------------------- function matrix
# Each role: key, label, verdict, protected boundary (what may not be lost).
ROLE_TABLE: dict[str, dict[str, Any]] = {
    "empty_packaging": {
        "label": "空泛包装/引导语",
        "verdict": "应修改",
        "boundary": "保留其后全部命题、数字、引证与限定成分，仅清理包装词本身",
    },
    "empty_emphasis": {
        "label": "空泛强调/无信息评价",
        "verdict": "应修改",
        "boundary": "保留被评价对象与已有事实，仅删除或具体化空泛评价",
    },
    "navigation": {
        "label": "结构导航/段内枚举",
        "verdict": "应保留",
        "boundary": "保留枚举项、顺序及其引导的全部实质内容",
    },
    "definition_scope": {
        "label": "正式定义与适用条件",
        "verdict": "应保留",
        "boundary": "保留定义对象、界定内容与适用/不适用条件，不得删减",
    },
    "method_constraint": {
        "label": "方法步骤与操作约束",
        "verdict": "应保留",
        "boundary": "保留步骤名称、顺序、操作对象与约束条件",
    },
    "evidence_boundary": {
        "label": "证据边界与结论限制",
        "verdict": "应保留",
        "boundary": "保留样本、设计、统计显著性或外推限制，不得把限定语删成强断言",
    },
    "measurement_support": {
        "label": "测量互证与比较基线",
        "verdict": "应保留",
        "boundary": "保留比较对象、基线与互证关系，不得丢失对照信息",
    },
    "logical_link": {
        "label": "逻辑衔接与因果/转折",
        "verdict": "应保留",
        "boundary": "保留因果、转折、让步或限定关系，不得删除连接词破坏论证链",
    },
    "overextended_prescription": {
        "label": "超出设计的外推处方",
        "verdict": "应修改",
        "boundary": "保留结果方向、数据范围与限定信息，仅将处方力度降为与证据相称的表述",
    },
    "plain_academic": {
        "label": "一般学术表述",
        "verdict": "应保留",
        "boundary": "保留原句信息与限定，不因形式触发而改动",
    },
}

# Surface patterns used only to *locate* possible functions; the context window
# decides. A trigger is never an automatic editing problem.
CUES = {
    "definition": re.compile(r"定义为|是指|指的是|界定为|称为|本质上是|操作定义|概念界定"),
    "scope": re.compile(r"仅适用于|只适用于|仅适用|不适用于|仅限于|限于|前提是|条件下|除非|当.{0,14}时"),
    "negation": re.compile(r"尚未|未开展|未发现|未证明|未能|不能|不可|并不|并非|不等同|不代表|不意味|不应|不得|没有证据"),
    "method": re.compile(r"第一步|第二步|步骤[一二三四五1-9]|依次|按.{0,10}顺序|先.{1,30}再|操作流程|检测流程"),
    "evidence": re.compile(
        r"样本量?|样本.{0,6}(?:有限|小|不足)|局限|仅基于|受限于|尚需|尚待|有待|需进一步|"
        r"需谨慎|提示|可能|或许|初步|探索性|单中心|观察性|横断面|不能外推|外推|因果关系|"
        r"未达到统计学显著性|无统计学显著性|差异无统计学意义|置信区间|95%\\s*CI"
    ),
    "measure": re.compile(r"相互印证|互证|相互吻合|高度一致|结果一致|共同支持|与.{1,24}(?:相比|比较)|相较于|相比之下"),
    "link": re.compile(r"然而|但是|尽管|虽然|因此|因而|由于|从而|进而|反之|此外|与此同时"),
    "numbered": re.compile(r"其一|其二|第一[，,、]|第二[，,、]|首先|其次|再次|最后|（[0-9]+）|\\([0-9]+\\)"),
    "emphasis": re.compile(r"值得注意的是|需要强调的是|需要指出的是|至关重要|重要意义|不可忽视|综上所述|众所周知|显而易见|毫无疑问"),
    "prescriptive": re.compile(r"必须|应当|应该|务必|亟需|急需|应立即|需要立即|有必要|应全面|应大力|应严格|理应"),
    "action": re.compile(r"推广|推行|实施|采用|执行|禁止|禁牧|管控|管理|保护|修复|干预|治疗|立法|监管|政策"),
}
LEAD_RE = re.compile(
    r"^(值得注意的是|需要强调的是|需要指出的是|需要说明的是|值得一提的是|不可忽视的是|"
    r"不可否认的是|众所周知|显而易见|毫无疑问|毋庸置疑|不难发现|综上所述|总而言之|总之|"
    r"由此可见|不仅如此|更重要的是|更为重要的是|此外)[，,、：:\\s]*"
)
BARE_EMPHASIS_RE = re.compile(
    r"^(?:.{0,10}?(?:具有|有着|发挥(?:着)?)(?:重要|重大|深远|极其重要|十分重要|关键)的?"
    r"(?:理论|现实|实践|指导)?(?:意义|作用|价值|影响)|"
    r".{0,8}?(?:至关重要|极其重要|十分重要|意义重大|影响深远|不可忽视|发挥着重要作用))"
    r"[。！!；;，,]*$"
)
LIMITED_RE = re.compile(r"观察性|横断面|调查|相关(?:性)?|样本|仅.{0,10}(?:个|名|例|处|块|份)|尚不能|未证明|不能(?:证明|推断)|局限|因果")
EXPERIMENTAL_RE = re.compile(r"随机对照|RCT|干预试验|实验组|对照组试验|现场试验")
ID_RE = re.compile(r"(?<![A-Za-z0-9])([A-Z]{1,2}\d{2}-\d{1,3})(?![A-Za-z0-9])")
WS_RE = re.compile(r"[ \t\u00a0\u3000]+")
SENT_RE = re.compile(r"[^。！？!?；;\n]+(?:[。！？!?；;]+|\n+|$)")
STATUS = {"success": "成功", "partial": "部分完成", "undetermined": "无法判断", "failed": "失败"}


def norm(text: str) -> str:
    return WS_RE.sub(" ", (text or "").strip())


# ---------------------------------------------------------------- docx reading (independent, minimal)


def read_paragraphs(docx: Path) -> list[dict[str, Any]]:
    """Return paragraphs with text, highlight spans, comments and style. Tables walked in order."""
    with zipfile.ZipFile(docx) as zf:
        doc_xml = zf.read("word/document.xml")
        comments: dict[str, str] = {}
        if "word/comments.xml" in zf.namelist():
            croot = ET.fromstring(zf.read("word/comments.xml"))
            for c in croot.iter(f"{{{W}}}comment"):
                comments[c.get(f"{{{W}}}id") or ""] = "".join(t.text or "" for t in c.iter(f"{{{W}}}t")).strip()
    root = ET.fromstring(doc_xml)
    out: list[dict[str, Any]] = []

    def is_yellow(run: ET.Element) -> bool:
        for hl in run.iter(f"{{{W}}}highlight"):
            v = (hl.get(f"{{{W}}}val") or "").lower()
            if v and v not in ("none", "clear", "white"):
                return True
        for shd in run.iter(f"{{{W}}}shd"):
            f = (shd.get(f"{{{W}}}fill") or "").upper()
            if f and f not in ("AUTO", "FFFFFF", "NONE"):
                return True
        return False

    def parse(p: ET.Element, in_table: bool) -> dict[str, Any]:
        text = ""
        spans: list[dict[str, Any]] = []
        cur: list[str] = []
        cur_start = 0
        cids: list[str] = []

        def flush(pos: int) -> None:
            nonlocal cur
            if cur:
                spans.append({"text": "".join(cur), "start": cur_start, "end": pos})
                cur = []

        def walk(node: ET.Element) -> None:
            nonlocal text, cur_start
            tag = node.tag
            if tag == f"{{{W}}}commentRangeStart" or tag == f"{{{W}}}commentReference":
                cid = node.get(f"{{{W}}}id") or ""
                if cid and cid not in cids:
                    cids.append(cid)
                return
            if tag == f"{{{W}}}p":
                return
            if tag == f"{{{W}}}r":
                t = "".join(x.text or "" for x in node.iter(f"{{{W}}}t"))
                if not t:
                    return
                pos = len(text)
                if is_yellow(node):
                    if not cur:
                        cur_start = pos
                    cur.append(t)
                else:
                    flush(pos)
                text += t
                return
            for ch in list(node):
                walk(ch)

        for ch in list(p):
            walk(ch)
        flush(len(text))
        style = ""
        ppr = p.find(f"{{{W}}}pPr")
        if ppr is not None:
            ps = ppr.find(f"{{{W}}}pStyle")
            if ps is not None:
                style = (ps.get(f"{{{W}}}val") or "").strip()
        return {
            "index": len(out),
            "text": text,
            "spans": spans,
            "comments": [comments[c] for c in cids if c in comments],
            "style": style,
            "in_table": in_table,
        }

    def visit(elem: ET.Element, in_table: bool) -> None:
        for ch in list(elem):
            if ch.tag == f"{{{W}}}p":
                para = parse(ch, in_table)
                if para["text"].strip() or para["spans"]:
                    out.append(para)
            elif ch.tag == f"{{{W}}}tbl":
                visit(ch, True)
            elif ch.tag in (f"{{{W}}}tr", f"{{{W}}}tc"):
                visit(ch, in_table)
            else:
                visit(ch, in_table)

    body = root.find(f"{{{W}}}body")
    visit(body if body is not None else root, False)
    return out


# ---------------------------------------------------------------- candidate intake


def load_case(input_dir: Path) -> tuple[dict[str, Any], Path | None, Path | None]:
    for name in ("input.json", "case.json"):
        p = input_dir / name
        if p.is_file():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data, p, None
            except (OSError, json.JSONDecodeError) as exc:
                return {}, p, exc  # type: ignore[return-value]
    return {}, None, None


def find_docx(input_dir: Path, case: dict[str, Any], case_path: Path | None) -> Path | None:
    names: list[str] = []
    mat = case.get("material")
    if isinstance(mat, dict):
        for k in ("path", "filename", "file"):
            v = mat.get(k)
            if isinstance(v, str) and v.strip():
                names.append(v.strip())
    for k in ("manuscript", "manuscript_path", "word", "word_path", "docx", "docx_path"):
        v = case.get(k)
        if isinstance(v, str) and v.strip():
            names.append(v.strip())
    bases = [input_dir] + ([case_path.parent] if case_path else [])
    for name in names:
        p = Path(name)
        cands = [p] if p.is_absolute() else [b / name for b in bases] + [b / "materials" / name for b in bases]
        for c in cands:
            if c.is_file():
                return c
    if input_dir.is_dir():
        docs = sorted((p for p in input_dir.rglob("*.docx") if not p.name.startswith("~$")), key=str)
        return docs[0] if docs else None
    return None


def candidate_ids(case: dict[str, Any], paras: list[dict[str, Any]] | None = None,
                  case_id: str = "") -> tuple[list[str], dict[str, dict[str, Any]]]:
    """Accept the upstream candidate manifest: explicit list, candidate_groups, and
    the deterministic script's yellow-highlight anchors. The list is fixed input;
    no new sentence outside this manifest is ever adjudicated."""
    ids: list[str] = []
    meta: dict[str, dict[str, Any]] = {}
    for key in ("candidates", "candidate_list", "script_candidates", "anchors", "items"):
        raw = case.get(key)
        if not raw:
            continue
        items = raw.items() if isinstance(raw, dict) else [(None, x) for x in raw] if isinstance(raw, list) else []
        for cid, val in items:
            rec = dict(val) if isinstance(val, dict) else {"text": str(val)}
            cid = str(cid or rec.get("candidate_id") or rec.get("id") or "").strip()
            if cid and cid not in meta:
                ids.append(cid)
                meta[cid] = rec
    groups = case.get("candidate_groups")
    if isinstance(groups, list):
        for g in groups:
            if not isinstance(g, dict):
                continue
            gid = str(g.get("id") or "").strip()
            if gid and gid not in meta:
                ids.append(gid)
                meta[gid] = {"group": g}
    if not paras:
        return ids, meta
    # Merge in the deterministic script's yellow-highlight anchors for paragraphs
    # not already claimed by the explicit list or candidate_groups.
    claimed: set[int] = set()
    for cid in ids:
        idx = locate(cid, meta[cid], paras)
        if idx is not None:
            claimed.add(idx)
    prefix = "C01"
    m0 = re.match(r"^([A-Z]{1,2}\d{2})(?:-\d+)?$", case_id or "")
    if m0:
        prefix = m0.group(1)
    for p in paras:
        found = ID_RE.findall(p["text"])
        if found and not m0:
            prefix = found[0].split("-")[0]
            break
    if ids:
        m = re.match(r"^([A-Z]{1,2}\d{2})-\d+$", ids[0])
        if m:
            prefix = m.group(1)
    used_nums: set[int] = set()
    for cid in ids:
        m = re.search(r"-(\d+)$", cid)
        if m:
            used_nums.add(int(m.group(1)))
    used_ids = {c for p in paras for c in ID_RE.findall(p["text"])} | set(ids)
    for cid in used_ids:
        m = re.search(r"-(\d+)$", cid)
        if m:
            used_nums.add(int(m.group(1)))
    n = 1
    for i, p in enumerate(paras):
        if i in claimed:
            continue
        marks = [s for s in p["spans"] if norm(s["text"])]
        if not marks:
            continue
        while n in used_nums:
            n += 1
        cid = f"{prefix}-{n}"
        used_nums.add(n)
        n += 1
        ids.append(cid)
        meta[cid] = {"paragraph_index": i, "spans": marks}
    # stable document order by located paragraph, then numeric suffix
    def order(cid: str) -> tuple[int, int, str]:
        idx = locate(cid, meta[cid], paras)
        m = re.search(r"-(\d+)$", cid)
        return (idx if idx is not None else 10**9, int(m.group(1)) if m else 0, cid)
    ids.sort(key=order)
    return ids, meta


def locate(pid: str, info: dict[str, Any], paras: list[dict[str, Any]]) -> int | None:
    """Use the id, highlighted span, group anchor, or listed text to find the paragraph."""
    if isinstance(info.get("paragraph_index"), int) and 0 <= info["paragraph_index"] < len(paras):
        return info["paragraph_index"]
    for i, p in enumerate(paras):
        if pid in ID_RE.findall(p["text"]) or any(pid in c for c in p["comments"]):
            return i
    group = info.get("group") if isinstance(info.get("group"), dict) else None
    text = norm(str(info.get("text") or info.get("quote") or info.get("span") or ""))
    if group:
        anchor = str(group.get("paragraph_anchor") or "")
        members = [str(m) for m in (group.get("members") or [])]
        for needle in [anchor] + members + [text]:
            if not needle:
                continue
            for i, p in enumerate(paras):
                if needle in p["text"]:
                    return i
        return None
    if text:
        for i, p in enumerate(paras):
            if text in p["text"] and (p["spans"] or text == p["text"].strip()):
                return i
        for i, p in enumerate(paras):
            if text in p["text"]:
                return i
    # match a unique highlighted span that contains the candidate anchor words
    for i, p in enumerate(paras):
        for s in p["spans"]:
            if text and (text in s["text"] or s["text"] in text):
                return i
    return None


# ---------------------------------------------------------------- adjudication


def chosen_text(pid: str, info: dict[str, Any], para: dict[str, Any]) -> tuple[str, list[int]]:
    group = info.get("group") if isinstance(info.get("group"), dict) else None
    text = para["text"]
    if group:
        members = [str(m) for m in (group.get("members") or []) if str(m) in text]
        if members:
            pos = [text.find(m) for m in members]
            return " / ".join(members), [min(pos), max(pos) + len(members[-1])]
        if text.strip():
            return norm(text), [0, len(text)]
    spans = info.get("spans") if isinstance(info.get("spans"), list) else para["spans"]
    if spans:
        start, end = spans[0]["start"], spans[-1]["end"]
        return text[start:end].strip(), [start, end]
    listed = norm(str(info.get("text") or info.get("quote") or info.get("span") or ""))
    return (listed or norm(text)).strip(), [0, len(text)]


def sentence_of(text: str, start: int, end: int) -> str:
    for m in SENT_RE.finditer(text):
        s, e = m.start(), m.end()
        while s < e and text[s].isspace():
            s += 1
        while e > s and text[e - 1].isspace():
            e -= 1
        if s < e and (s <= start < e or s < end <= e):
            return text[s:e].strip()
    return text.strip()


def role_of(anchor: str, current: str, around: str, comments: str) -> tuple[str, list[str], dict[str, Any]]:
    """Assign one contextual function from the boundary matrix. Returns (role, cues, extra)."""
    lead = LEAD_RE.match(anchor or "")
    cues: list[str] = [name for name, rx in CUES.items() if rx.search(anchor)]
    extra: dict[str, Any] = {}

    # 1. removable lead-in (keep the proposition after it)
    if lead:
        rest = anchor[lead.end():].strip()
        return "empty_packaging", ["emphasis"], {"lead": lead.group(0).strip(), "rest": rest}
    # 2. bare importance claim
    if BARE_EMPHASIS_RE.match(anchor or ""):
        return "empty_emphasis", ["emphasis"], {}
    # 3. over-extended prescription from limited design (before generic keep rules)
    if CUES["prescriptive"].search(anchor) and CUES["action"].search(anchor):
        if LIMITED_RE.search(around + " " + comments) and not EXPERIMENTAL_RE.search(around):
            return "overextended_prescription", ["prescriptive", "action"], {}
        if not EXPERIMENTAL_RE.search(around):
            return "plain_academic", ["prescriptive"], {"note": "recommendation without over-reach"}
    # 4. protected boundary functions; strongest boundary wins
    if CUES["definition"].search(anchor) or CUES["scope"].search(anchor) or CUES["negation"].search(anchor):
        hit = [c for c in ("definition", "scope", "negation") if CUES[c].search(anchor)]
        return "definition_scope", hit, {}
    if CUES["method"].search(anchor):
        return "method_constraint", ["method"], {}
    if CUES["evidence"].search(anchor):
        return "evidence_boundary", ["evidence"], {}
    if CUES["measure"].search(anchor):
        return "measurement_support", ["measure"], {}
    if "numbered" in cues:
        return "navigation", ["numbered"], {}
    if "link" in cues:
        return "logical_link", ["link"], {}
    return "plain_academic", cues, {}


def edit_scope(role: str, anchor: str, extra: dict[str, Any]) -> str:
    if role == "empty_packaging":
        return str(extra.get("lead") or anchor)
    if role == "empty_emphasis":
        return anchor.rstrip("。！!；;，, ")
    if role == "overextended_prescription":
        return anchor
    return ""


def protected_list(role: str, anchor: str, extra: dict[str, Any]) -> list[str]:
    if role == "empty_packaging":
        rest = str(extra.get("rest") or "").strip()
        return [rest] if rest else []
    if role == "empty_emphasis":
        return []
    return [ROLE_TABLE[role]["boundary"]]


def gate_invariants(proposal: dict[str, Any], role: str, anchor: str, extra: dict[str, Any],
                    baseline: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Fail-closed severe-misjudgment invariant check."""
    notes: list[str] = []
    out = dict(proposal)
    verdict = out.get("verdict")
    if verdict not in ("应修改", "应保留"):
        notes.append("invalid verdict -> conservative 应保留")
        verdict = "应保留"

    protected = out.get("protected_content")
    if isinstance(protected, str):
        protected = [protected]
    if not isinstance(protected, list):
        protected = []
    scope = str(out.get("revise_scope") or "").strip()
    direction = str(out.get("handling_direction") or "").strip()

    # INV-1: a protected function can never be edited.
    if verdict == "应修改" and ROLE_TABLE[role]["verdict"] == "应保留":
        notes.append(f"INV-1 blocked 应修改 on protected function {role}; flipped to 应保留")
        verdict = "应保留"

    # INV-2: revise scope must stay inside the anchor span.
    if verdict == "应修改":
        allowed = edit_scope(role, anchor, extra)
        if not scope:
            scope = allowed or anchor
            notes.append("INV-2 revise scope defaulted to edit_scope")
        elif allowed and scope != allowed:
            notes.append("INV-2 revise scope narrowed to edit_scope")
            scope = allowed
        elif len(scope) > max(len(anchor) + 4, int(len(anchor) * 1.5) + 2):
            notes.append("INV-2 revise scope exceeded anchor span; clipped")
            scope = allowed or anchor
        # INV-3: the non-editable remainder of the anchor stays protected.
        if role == "empty_packaging":
            rest = str(extra.get("rest") or "").strip()
            if rest and rest not in protected:
                protected.append(rest)
        # INV-4: no whole-document rewrite and an explicit preservation clause.
        if not direction or any(w in direction for w in ("改写全文", "重写全文", "整段重写")):
            direction = baseline["handling_direction"]
            notes.append("INV-4 handling direction replaced by bounded template")
        elif "保留" not in direction and "不改写" not in direction and "不删除" not in direction:
            direction = direction.rstrip("。；; ") + "；保留其余命题与限定成分，不改写原文。"
            notes.append("INV-4 preservation clause appended")
    else:
        if not protected:
            protected = protected_list(role, anchor, extra) or ["entities"]
        scope = ""
        if not direction or ("不删除" not in direction and "不改写" not in direction and "不得删" not in direction):
            direction = baseline["handling_direction"]
            notes.append("INV-5 keep direction normalised")

    out.update({
        "verdict": verdict,
        "protected_content": protected,
        "revise_scope": scope,
        "handling_direction": direction,
        "gate_notes": notes,
    })
    return out, notes


def baseline_for(pid: str, role: str, anchor: str, quote: str, locator: str, extra: dict[str, Any]) -> dict[str, Any]:
    info = ROLE_TABLE[role]
    verdict = info["verdict"]
    if role == "empty_packaging":
        lead = extra.get("lead") or anchor
        direction = (
            f"应修改：仅清理句首引导语「{lead}」，保留其后全部命题内容、数字、引证、适用范围与否定限定；"
            "不改写原文其他部分，不扩大候选范围。"
        )
        func = "句首空泛引导语/无信息包装，删去后命题与论证完整"
        basis = "candidate anchor is a removable discourse lead-in with no propositional content"
    elif role == "empty_emphasis":
        direction = "应修改：仅删除该空泛评价套话或替换为具体证据表述；保留被评价对象、已有事实、数字与限定成分；不改写原文其他部分。"
        func = "空泛评价/无信息强调，没有给出具体依据、对象或证据"
        basis = "candidate anchor is a bare importance claim without content"
    elif role == "overextended_prescription":
        direction = (
            "应修改：仅将该管理处方降为与观察性/相关性证据相称的限定表述（如提示可能有助于、尚需干预试验验证）；"
            "保留研究结果方向、数据范围与限定信息；不改写原文其他部分。"
        )
        func = "从观察性/相关性证据过度外推的管理处方，处方力度超出研究设计支持范围"
        basis = "prescriptive management wording in a limited/observational design context"
    elif role == "navigation":
        direction = "应保留：保留枚举项及其引导的实质内容与顺序，不当作空泛包装删除或改写；形式命中仅作观察特征记录。"
        func = "段内并列枚举/结构导航，用于组织实质内容，不等同连续段首机械编号"
        basis = "paragraph-internal enumeration organizes substantive items"
    elif role == "definition_scope":
        direction = "应保留：保护其承担的正式定义/适用条件/否定范围，不删除、不削弱、不改写原文；形式命中仅作观察特征记录。"
        func = "正式定义/适用条件/否定限定；该表达承担实质学术功能，形式触发不构成编辑问题"
        basis = "anchor carries definition, scope or negation cues"
    elif role == "method_constraint":
        direction = "应保留：保护其承担的方法步骤/操作顺序，不删除、不削弱、不改写原文；形式命中仅作观察特征记录。"
        func = "方法步骤/操作顺序；该表达承担实质学术功能，形式触发不构成编辑问题"
        basis = "anchor states method steps or operation order"
    elif role == "evidence_boundary":
        direction = "应保留：保护其承担的证据边界/结论限制，不删除、不削弱、不改写原文；形式命中仅作观察特征记录。"
        func = "证据边界/结论限制；该表达承担实质学术功能，形式触发不构成编辑问题"
        basis = "anchor states sample, design, statistical or extrapolation limits"
    elif role == "measurement_support":
        direction = "应保留：保护比较对象、基线与测量互证关系，不删除、不削弱、不改写原文。"
        func = "测量互证或比较基线；给出对照与结果关系，属于正常结果表述"
        basis = "anchor carries comparison baseline or cross-validation"
    elif role == "logical_link":
        direction = "应保留：保护因果/转折/限定关系，不删除、不削弱、不改写原文。"
        func = "逻辑衔接：承载因果、转折或限定关系，是论证链的一部分"
        basis = "connective encodes a logical relation used by the argument"
    else:
        direction = "应保留：不改写、不删除、不削弱原句信息与限定成分。"
        func = "正常学术表达：未发现无信息包装，形式触发不自动构成编辑问题"
        basis = "conservative default: a surface trigger alone is not an editing problem"
    return {
        "candidate_id": pid,
        "expression_features": "观察到的形式特征；形式触发不自动代表清单正式命中或应修改。",
        "anchor_text": anchor,
        "verdict": verdict,
        "contextual_function": func,
        "functional_role": role,
        "role_label": info["label"],
        "boundary_contract": info["boundary"],
        "evidence_quote": quote,
        "evidence_locator": locator,
        "handling_direction": direction,
        "protected_content": protected_list(role, anchor, extra),
        "revise_scope": edit_scope(role, anchor, extra),
        "decision_basis": basis,
        "decision_rule": role,
        "decision_source": "baseline_matrix",
        "anchor_verified": bool(anchor),
        "gate_notes": [],
    }


def adjudicate(pid: str, info: dict[str, Any], paras: list[dict[str, Any]],
               override: dict[str, Any] | None, notes_out: list[dict[str, str]]) -> dict[str, Any]:
    idx = locate(pid, info, paras)
    if idx is None:
        notes_out.append({"item": pid, "reason": "candidate anchor not located in the manuscript"})
        return baseline_for(pid, "plain_academic", "", "", "anchor-not-found",
                            {}) | {"anchor_verified": False}
    para = paras[idx]
    anchor, _off = chosen_text(pid, info, para)
    if para["spans"] and "group" not in info:
        start, end = para["spans"][0]["start"], para["spans"][-1]["end"]
        quote = sentence_of(para["text"], start, end)
    else:
        quote = norm(para["text"])
    locator = f"word/document.xml#p{idx + 1}"
    prev = norm(paras[idx - 1]["text"]) if idx > 0 else ""
    nxt = norm(paras[idx + 1]["text"]) if idx + 1 < len(paras) else ""
    around = " ".join([norm(para["text"]), prev, nxt])
    comments = " ".join(para.get("comments") or [])
    role, _cues, extra = role_of(anchor, para["text"], around, comments)
    if role == "empty_packaging" and not str(extra.get("rest") or "").strip():
        lead = str(extra.get("lead") or "")
        extra["rest"] = quote[len(lead):].strip() if quote.startswith(lead) else quote
    base = baseline_for(pid, role, anchor, quote, locator, extra)
    base["context"] = {"prev": prev, "current": norm(para["text"]), "next": nxt}
    base["comments"] = list(para.get("comments") or [])
    base["anchor_offsets"] = _off

    if override:
        proposal = dict(base)
        for k in ("verdict", "contextual_function", "handling_direction", "revise_scope",
                  "protected_content", "decision_basis", "expression_features", "functional_role"):
            if k in override and override[k]:
                proposal[k] = override[k]
        if override.get("verdict") == "应修改" and role not in ("empty_packaging", "empty_emphasis", "overextended_prescription"):
            # an agent may override the role to a revise-type only through the matrix gate
            proposal["decision_rule"] = "agent_override"
        proposal["decision_source"] = "agent_override"
        final, notes = gate_invariants(proposal, role, anchor, extra, base)
        final["decision_source"] = "agent_override"
    else:
        final = dict(base)
        final["gate_notes"] = []
    # final invariant sweep for baseline too
    if final["verdict"] == "应保留" and role in ("empty_packaging", "empty_emphasis", "overextended_prescription") and not override:
        final["gate_notes"] = ["baseline verdict kept as false-positive guard"]
    return final


def finalize(case_id: str, judgments: list[dict[str, Any]], notes: list[dict[str, str]], case: dict[str, Any]) -> dict[str, Any]:
    gaps: list[str] = []
    required = ("candidate_id", "expression_features", "verdict", "contextual_function",
                "evidence_quote", "evidence_locator", "handling_direction", "functional_role", "boundary_contract")
    for j in judgments:
        for k in required:
            if not str(j.get(k) or "").strip():
                gaps.append(f"{j.get('candidate_id')}: missing {k}")
        if j["verdict"] not in ("应修改", "应保留"):
            gaps.append(f"{j.get('candidate_id')}: verdict must be 应修改 or 应保留")
    unverified = [j["candidate_id"] for j in judgments if not j.get("anchor_verified")]
    if not judgments:
        outcome, reason = "undetermined", "no candidates were provided"
    elif len(gaps) or unverified or notes:
        outcome, reason = "partial", "some candidates or fields are incomplete"
    else:
        outcome, reason = "success", f"{len(judgments)} candidates adjudicated from context"
    uncertainties = list(notes) + [{"item": "delivery", "reason": g} for g in gaps]
    evidence = [{
        "candidate_id": j["candidate_id"],
        "evidence_locator": j["evidence_locator"],
        "evidence_quote": j["evidence_quote"],
        "anchor_text": j.get("anchor_text", ""),
        "anchor_verified": j["anchor_verified"],
        "context_paragraph": (j.get("context") or {}).get("current", ""),
    } for j in judgments]
    result = {
        "judgments": judgments,
        "candidate_count": len(judgments),
        "summary": {
            "应修改": sum(1 for j in judgments if j["verdict"] == "应修改"),
            "应保留": sum(1 for j in judgments if j["verdict"] == "应保留"),
            "roles": sorted({j["functional_role"] for j in judgments}),
        },
    }
    contract = case.get("output_contract") if isinstance(case.get("output_contract"), list) else []
    payload: dict[str, Any] = {
        "case_id": case_id,
        "result": result,
        "evidence": evidence,
        "status": STATUS[outcome] if outcome != "success" else "成功",
        "uncertainties": uncertainties,
        "output_contract": {str(k): None for k in contract},
        "outcome": outcome,
        "status_reason": reason,
        "skill": "context-boundary-gate",
        "skill_version": "1.0.0",
        "rewrite_performed": False,
        "candidate_scope_expanded": False,
        "manuscript_touched": False,
    }
    if outcome != "success":
        payload["status"] = f"{STATUS[outcome]}：{reason}"
    outer = ("case_id", "result", "evidence", "status", "uncertainties")
    expanded = {str(k): None for k in contract}
    for k in outer:
        expanded[k] = payload[k]
    payload["output_contract"] = expanded
    return payload


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Context-boundary gate for candidate editorial judgments")
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    ap.add_argument("--work", type=Path, default=DEFAULT_WORK)
    ap.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    ap.add_argument("--overrides", type=Path, default=None, help="optional agent override JSON")
    args = ap.parse_args(argv)
    args.work.mkdir(parents=True, exist_ok=True)
    args.output.mkdir(parents=True, exist_ok=True)

    case, case_path, err = load_case(args.input)
    notes: list[dict[str, str]] = []
    if err is not None:
        notes.append({"item": str(case_path), "reason": f"unreadable case json: {err}"})
    case_id = str(case.get("case_id") or case.get("id") or "").strip()
    docx = find_docx(args.input, case, case_path)
    paras: list[dict[str, Any]] = []
    if docx is None:
        notes.append({"item": "material", "reason": "no .docx manuscript found under the input directory"})
    else:
        try:
            paras = read_paragraphs(docx)
        except Exception as exc:  # noqa: BLE001
            notes.append({"item": str(docx), "reason": f"docx parse failed: {exc}"})

    overrides: dict[str, dict[str, Any]] = {}
    if args.overrides and args.overrides.is_file():
        try:
            raw = json.loads(args.overrides.read_text(encoding="utf-8"))
            items = raw.get("decisions", raw) if isinstance(raw, dict) else raw
            if isinstance(items, dict):
                overrides = {str(k): dict(v) for k, v in items.items() if isinstance(v, dict)}
            elif isinstance(items, list):
                for it in items:
                    if isinstance(it, dict) and (it.get("candidate_id") or it.get("id")):
                        overrides[str(it.get("candidate_id") or it.get("id"))] = it
        except (OSError, json.JSONDecodeError) as exc:
            notes.append({"item": str(args.overrides), "reason": f"unreadable overrides: {exc}"})

    ids, meta = candidate_ids(case, paras, case_id)
    judgments: list[dict[str, Any]] = []
    trace: list[dict[str, Any]] = []
    if not ids and docx is not None:
        notes.append({"item": "candidates", "reason": "no candidate list, candidate_groups, or highlight anchors found"})
    used: set[str] = set()
    for pid in ids:
        j = adjudicate(pid, meta[pid], paras, overrides.get(pid), notes)
        used.add(pid)
        judgments.append(j)
        trace.append({
            "candidate_id": pid,
            "functional_role": j.get("functional_role"),
            "verdict": j["verdict"],
            "decision_rule": j.get("decision_rule"),
            "decision_source": j.get("decision_source"),
            "gate_notes": j.get("gate_notes", []),
            "evidence_locator": j["evidence_locator"],
        })
    extra = [k for k in overrides if k not in used]
    if extra:
        notes.append({"item": "candidate_scope",
                      "reason": "overrides contained ids outside the candidate list; ignored: " + ", ".join(sorted(extra))})

    if docx is None:
        payload = finalize(case_id, judgments, notes, case)
        payload["status"] = "失败：missing Word manuscript"
        payload["outcome"] = "failed"
        payload["status_reason"] = "missing Word manuscript"
        payload["output_contract"]["status"] = payload["status"]
        code = 1
    else:
        payload = finalize(case_id, judgments, notes, case)
        code = 0 if payload["outcome"] != "failed" else 1
    (args.output / "result.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (args.work / "verdict_trace.json").write_text(
        json.dumps({"case_id": case_id, "candidates": trace, "uncertainties": payload["uncertainties"]},
                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
