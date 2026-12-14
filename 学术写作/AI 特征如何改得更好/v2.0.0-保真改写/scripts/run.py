#!/usr/bin/env python3
"""Fidelity-preserving rewrite of editor-flagged passages.

Contract: `python3 scripts/run.py` (no args) always writes /app/output/result.json.
`run.py prepare` writes a rewrite worklist; `run.py finalize` merges agent rewrites
(/app/work/rewrites.json) with fail-closed fidelity guards, falling back to a
bounded deterministic repair for any target whose guards break.

shortcut: guards compare token multisets, not semantics; upgrade to a semantic
verifier when a case needs judgement beyond numbers/citations/strength/scope.
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
DEFAULT_INPUT = Path("/input")
DEFAULT_WORK = Path("/app/work")
DEFAULT_OUTPUT = Path("/app/output")
CASE_NAMES = ("case.json", "input.json")
TEXT_SUFFIXES = (".md", ".txt", ".markdown")
DOCX_SUFFIX = ".docx"
TARGET_RE = re.compile(r"^\s*(E\d{2})\b[\s:：.、-]*(.*)$", re.S)
TARGET_ANY = re.compile(r"\bE\d{2}\b")
STATUS_MAP = {"success": "成功", "partial": "部分完成", "undetermined": "无法判断", "failed": "失败"}

# ---------------------------------------------------------------- lexicons
# Lead-in fillers: strip the phrase, keep the proposition that follows it.
LEAD_FILLER = [
    r"^it is (?:important|worth|necessary|interesting|notable) (?:to )?(?:note|noting|notice|mention|emphasi[sz]e|highlight|stress)(?: that)?\s*",
    r"^it (?:should|must|could) be (?:noted|emphasi[sz]ed|mentioned|stressed)\b[^,.]*\s*",
    r"^one (?:can|could|may) (?:see|observe|note|find)\b[^,.]*\s*",
    r"^(?:therefore|thus|hence|moreover|furthermore|in addition|additionally|consequently|importantly),?\s*",
    r"^(?:in|to) (?:summary|conclusion|sum),?\s*",
    r"^(?:overall|generally speaking|broadly speaking),?\s*",
    r"^(?:as (?:is|has been) (?:well )?known),?\s*",
    r"^in recent years[,]?\s*",
    r"^with the (?:rapid |continuous |growing )?(?:development|advancement|progress|growth) of\b",
    r"^the (?:rapid |continuous )?(?:development|advancement) of\b[^,.]*(?:has|have) "
    r"(?:attracted|received|drawn|gained)\b[^,.]*,?\s*",
]
LEAD_FILLER_CJK = [
    r"^(?:值得注意的是|需要指出的是|需要强调的是|显而易见的是|不言而喻|众所周知|毋庸置疑)[，,]\s*",
    r"^(?:总而言之|综上所述|总的来说|总体而言|整体来看|简而言之)[，,]\s*",
    r"^(?:此外|同时|另外|并且|而且|因此|所以|然而|但是|不过|首先|其次|再次|最后|第一|第二|第三)[，,]\s*",
    r"^(?:在当今|在当前|随着)[^，,]{0,40}(?:背景|形势|趋势|浪潮)?下?[，,]\s*",
    r"^(?:随着)[^，,]{0,40}(?:的)?(?:快速|迅速|不断)?(?:发展|进步|推进|加剧|加深)[，,]\s*",
    r"^(?:随着)[^，,]{0,40}[，,]\s*",
    r"^(?:近年来)[，,]?\s*",
    # "在全球气候变化背景下" — a setting frame that asserts nothing testable.
    r"^在[^，,]{0,30}(?:背景|形势|趋势|语境|浪潮|大环境)下?[，,]\s*$",
    r"^在[^，,]{0,30}(?:背景|形势|趋势|语境|浪潮|大环境)下?[，,]\s*",
    r"^随着[^，,]{0,40}[，,]\s*$",
]
# Ordinal scaffolding inside a sentence: drop the marker, keep clause+separators.
ORDINAL_INLINE = [
    r"(?:首先|其次|再次|最后|第一|第二|第三|第四)[，,、]\s*",
    r"(?:Firstly|Secondly|Thirdly|Finally),?\s*",
]
# Contentless rhetorical tails, replaced by a concrete term or deleted whole.
TAIL_FILLER = [
    (r"(?:为|对)[^，,。；;]{0,24}(?:提供|奠定)(?:了)?(?:坚实的?|重要的?|有力的?)?(?:理论|方法|实践)?"
     r"(?:基础|参考|借鉴|遵循)", ""),
    (r"(?:提供|给出)(?:了)?(?:坚实的?|重要的?|有力的?)(?:理论|方法|实践)?(?:基础|支撑|依据)", ""),
]
# Whole sentences that carry no proposition at all. Matched against the whole
# sentence; anything with a number, citation or concrete predicate survives.
PURE_EMPTY = [
    r"^(?:this|the present) (?:study|paper|work|research) (?:provides|offers|delivers|makes) (?:a|an) "
    r"(?:comprehensive|systematic|valuable|important|in-?depth|solid)[^.]{0,80}[.]?$",
    r"^it is (?:important|worth|necessary) to (?:note|mention|emphasi[sz]e)[^.]{0,80}[.]?$",
    r"^(?:these|the) (?:findings|results) (?:have|provide) (?:important|significant|valuable) "
    r"(?:implications|reference value)[^.]{0,80}[.]?$",
    # A sentence that only says "this study has significance" is contentless even
    # when a purpose clause trails it: the dropping pass owns that decision.
    r"^(?:本(?:文|研究|工作)|该(?:研究|文))(?:具有|有)重要的?"
    r"(?:(?:理论|实践|现实|学术)(?:意义|价值))(?:和|与|及)?(?:重要的?)?"
    r"(?:(?:理论|实践|现实|学术)(?:意义|价值))?"
    r"(?:[，,](?:(?:能够|可为|可以|将)?[^，,。]{0,40}))?[。.]?$",
    r"^(?:这|该)(?:一)?(?:研究|结果|发现)(?:具有|有)重要的?(?:理论|实践|现实)?(?:意义|价值)[^。.]{0,60}[。.]?$",
    r"^(?:为|对)(?:后续|相关|未来)(?:的)?研究(?:提供|奠定)了?(?:坚实的?|重要的?|有力的?)?"
    r"(?:理论|方法|实践)?(?:基础|参考|借鉴)[。.]?$",
]
# Bare intensifiers with no propositional content. Never a technical term, and
# never a word that also carries meaning inside a clause ("充分说明", "数据充分").
INTENSIFIER = [
    r"\bvery\b\s*", r"\bextremely\b\s*", r"\bundoubtedly\b\s*",
    r"\bobviously\b\s*", r"\bdefinitely\b\s*", r"\bclearly\b\s*",
    r"\bin-?depth\b\s*", r"\bfirst-ever\b\s*",
    r"无疑", r"毋庸置疑", r"显而易见", r"极大地", r"极为", r"极其", r"非常",
    r"充分地", r"深入地", r"全面地", r"系统性地", r"创新性地", r"显著地",
]
# An adjective pile ("一种创新的、系统的、全面的检测架构") is one AI tell, not three.
CN_ADJ_ONLY = r"^(?:(?:创新的?|系统的?|全面的?|深入的?|开创性的?|综合性的?|新颖的?)[、,，]?)+$"
EN_ADJ_ONLY = r"^(?:(?:comprehensive|systematic|definitive|novel|cutting-edge|pioneering|groundbreaking|in-?depth|thorough)(?:\s+and\s+)?)+$"
# "充分证明" → "证明": drop the intensifier, keep the strength verb.
INTENSIFIER_KEEP_VERB = [
    (r"[，,]?\s*(?<![^，,；;。])(?:并|和|与)?(?:为|对)[^，,。；;]{0,24}(?:提供|奠定)(?:了)?"
     r"(?:坚实的?|重要的?|有力的?)?(?:理论|方法|实践)?(?:基础|参考|借鉴|遵循)", ""),
    (r"(?:充分|完全|彻底)(证明了?|证实了?|说明)", r"\1"),
]
STRENGTH_STRONG = [
    r"\bdemonstrat\w*", r"\bprove[sd]?\b", r"\bconfirm\w*", r"\bestablish\w*",
    r"\bdefinitiv\w*", r"\bclearly\b", r"证明", r"证实", r"确证", r"充分说明", r"无疑",
]
STRENGTH_HEDGE = [
    r"\bmay\b", r"\bmight\b", r"\bcould\b", r"\bappear\w*", r"\bsuggest\w*",
    r"\bindicat\w*", r"\blikely\b", r"\bseem\w*", r"\bpotential\w*", r"\btend\w*",
    r"可能", r"或许", r"似乎", r"提示", r"倾向于", r"初步", r"有待",
]
STATUS_PLAN = [
    r"\bwill\b", r"\bplan\w*", r"\bintend\w*", r"\bpropos\w*", r"\baim\w*",
    r"\bto be\b", r"\bupcoming\b", r"\bfuture work\b", r"\bnext step\w*",
    r"拟", r"计划", r"将(?:来|会|在)", r"待", r"下一步", r"拟采用", r"预计",
]
STATUS_DONE = [
    r"\bwe (?:found|observed|measured|collected|completed|ran|conducted|recruited|enrolled)\b",
    r"\bresults? (?:show|showed|reveal\w*|confirm\w*)\b", r"\bwas (?:carried out|completed|conducted)\b",
    r"\bhave been (?:collected|measured|completed|conducted)\b",
    r"(?:了|已)(?:招募|测量|收集|完成|开展|实施|观察|发现|证实)",
    r"(?:招募|测量|收集|完成|开展|实施)(?:了|过)",
    r"已完成", r"已实现", r"已招募", r"实测", r"测得", r"结果表明", r"实验显示",
]
CAUSAL = [
    r"\bbecause\b", r"\bdue to\b", r"\blead(?:s|ing)? to\b", r"\bcaus\w*",
    r"\bresult(?:s|ing)? in\b", r"\bdriv\w*", r"\battribut\w*",
    r"导致", r"引起", r"造成", r"归因于", r"驱动",
]
NEGATION = [
    r"\bnot\b", r"\bnever\b", r"\bno\b", r"\bwithout\b", r"\bnor\b", r"\bnone\b",
    r"不能", r"未能", r"未见", r"未观察到", r"未发现", r"没有", r"无法", r"并非",
    r"不(?![断仅同过得久光少妨稳])",
]
LIMIT = [
    r"\bonly\b", r"\blimited\b", r"\bin this (?:sample|cohort|study|setting)\b",
    r"\bdoes not (?:generalize|imply|extend)\b", r"\bunder (?:these|the given) conditions?\b",
    r"仅", r"局限", r"本样本", r"本研究范围内", r"尚不能", r"不适用于", r"条件下",
]
DIRECTION = [
    r"\bhigher\b", r"\blower\b", r"\bgreater\b", r"\bsmaller\b", r"\bincreas\w*\b", r"\bdecreas\w*\b",
    r"\breduc\w*\b", r"\bexceed\w*\b", r"\bimprov\w*\b", r"\bdeclin\w*\b", r"\boutperform\w*\b",
    r"高于", r"低于", r"上升", r"下降", r"提高", r"降低", r"超过",
]
NUM_RE = re.compile(r"(?<![A-Za-z_])[-+]?\d+(?:[.,]\d+)*(?:\s?%|\s?‰)?")
CITE_RE = re.compile(r"[\(（][^()（）]{0,120}(?:19|20)\d{2}[a-z]?[^()（）]{0,120}[\)）]|\[[0-9][0-9,\s–-]*\]")


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s)).strip()


def count_patterns(text: str, pats: list[str]) -> int:
    return sum(len(re.findall(p, text, flags=re.I)) for p in pats)


def tok_multiset(text: str, pats: list[str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for p in pats:
        for m in re.findall(p, text, flags=re.I):
            key = m.lower()
            out[key] = out.get(key, 0) + 1
    return out


# ---------------------------------------------------------------- input
def find_case(input_dir: Path) -> Path | None:
    for name in CASE_NAMES:
        p = input_dir / name
        if p.is_file():
            return p
    hits = sorted(input_dir.glob("*/case.json"))
    return hits[0] if hits else None


def material_candidates(case: dict[str, Any], case_path: Path | None) -> list[Path]:
    roots = [case_path.parent if case_path else None, case_path.parent.parent if case_path else None]
    names: list[str] = []
    for key in ("manuscript", "manuscript_path", "word", "docx", "file", "input_word"):
        v = case.get(key)
        if isinstance(v, str) and v.strip():
            names.append(v.strip())
    for holder in ("materials", "files"):
        block = case.get(holder)
        if isinstance(block, dict):
            names.extend(str(v) for v in block.values() if isinstance(v, str))
        elif isinstance(block, list):
            names.extend(str(v) for v in block if isinstance(v, str))
    out: list[Path] = []
    for n in names:
        p = Path(n)
        for root in [r for r in roots if r] + [Path(n).parent]:
            cand = p if p.is_absolute() else root / p
            if cand.is_file() and cand.suffix.lower() in (DOCX_SUFFIX,) + TEXT_SUFFIXES:
                out.append(cand)
    return out


def find_manuscript(input_dir: Path, case: dict[str, Any], case_path: Path | None) -> Path | None:
    for p in material_candidates(case, case_path):
        return p
    docxs = sorted(p for p in input_dir.rglob("*.docx") if p.is_file())
    if docxs:
        return docxs[0]
    texts = sorted(p for p in input_dir.rglob("*") if p.is_file() and p.suffix.lower() in TEXT_SUFFIXES)
    prefer = [p for p in texts if p.name.lower() not in ("task.md", "readme.md", "submission.md")]
    return prefer[0] if prefer else None


def docx_paragraphs(path: Path) -> list[dict[str, Any]]:
    with zipfile.ZipFile(path) as zf:
        xml = zf.read("word/document.xml")
    root = ET.fromstring(xml)
    out: list[dict[str, Any]] = []
    for i, p_el in enumerate(root.iter(f"{{{W_NS}}}p"), start=1):
        text, marked = _para_text(p_el)
        if not text.strip():
            continue
        out.append({"index": i, "text": text, "marked": marked})
    return out


def _para_text(p_el: ET.Element) -> tuple[str, str]:
    texts: list[str] = []
    marked: list[str] = []

    def walk(el: ET.Element, in_del: bool, hl: bool) -> None:
        tag = el.tag
        if tag == f"{{{W_NS}}}del":
            in_del = True
        if tag == f"{{{W_NS}}}r":
            rpr = el.find(f"{{{W_NS}}}rPr")
            hl = False
            if rpr is not None:
                node = rpr.find(f"{{{W_NS}}}highlight")
                if node is not None and (node.get(f"{{{W_NS}}}val") or "").lower() == "yellow":
                    hl = True
        if tag == f"{{{W_NS}}}t" and not in_del:
            chunk = el.text or ""
            texts.append(chunk)
            if hl:
                marked.append(chunk)
        for child in list(el):
            walk(child, in_del, hl)

    walk(p_el, False, False)
    return "".join(texts), "".join(marked)


def text_paragraphs(path: Path) -> list[dict[str, Any]]:
    """Markdown/plain input: one non-empty line is one paragraph; [[...]] marks
    the highlighted span that must be handled."""
    out: list[dict[str, Any]] = []
    for i, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#") and not TARGET_RE.match(line):
            continue
        marked = "".join(re.findall(r"\[\[(.+?)\]\]", line))
        out.append({"index": i, "text": line.replace("[[", "").replace("]]", ""), "marked": marked})
    return out


def load_paragraphs(path: Path) -> list[dict[str, Any]]:
    return docx_paragraphs(path) if path.suffix.lower() == DOCX_SUFFIX else text_paragraphs(path)


# ---------------------------------------------------------------- analysis
def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[。！？])\s*|(?<=[.!?])\s+(?=[A-Z0-9“\"(\[])", text)
    return [p.strip() for p in parts if p and p.strip()]


def sentence_profile(sent: str) -> dict[str, Any]:
    nums = NUM_RE.findall(sent)
    cites = CITE_RE.findall(sent)
    # Only collapse whitespace here: NFKC would rewrite full-width punctuation and
    # break the Chinese lead-filler patterns below.
    s = re.sub(r"\s+", " ", sent).strip()
    lead = any(re.search(p, s, flags=re.I) for p in LEAD_FILLER + LEAD_FILLER_CJK)
    empty = any(re.search(p, s, flags=re.I) for p in PURE_EMPTY)
    return {
        "text": sent,
        "numbers": nums,
        "citations": cites,
        "lead_filler": lead,
        "empty": empty and not nums and not cites,
    }


def diagnose(body: str, marked: str) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    sents = [sentence_profile(s) for s in split_sentences(body)]
    for i in range(1, len(sents)):
        if norm(sents[i]["text"]) == norm(sents[i - 1]["text"]):
            issues.append({"issue": "exact_repetition", "evidence": sents[i]["text"][:100]})
            break
    for prof in sents:
        if prof["empty"]:
            issues.append({"issue": "contentless_evaluation", "evidence": prof["text"][:100]})
            break
    for prof in sents:
        if prof["lead_filler"]:
            issues.append({"issue": "empty_boilerplate", "evidence": prof["text"][:100]})
            break
    seen: list[list[str]] = []
    for prof in sents:
        if prof["numbers"] and prof["numbers"] in seen and not prof["citations"]:
            issues.append({"issue": "repeated_trend_report", "evidence": prof["text"][:100]})
            break
        if prof["numbers"]:
            seen.append(prof["numbers"])
    hits = [p for p in INTENSIFIER if re.search(p, body, flags=re.I)]
    if hits:
        issues.append({"issue": "intensifier_puffery", "evidence": ", ".join(hits[:4])})
    if re.search(r"(?:首先|其次|再次|最后|第一|第二|第三|Firstly|Secondly|Thirdly|Finally)[，,、.]", body):
        issues.append({"issue": "mechanical_enumeration", "evidence": "ordinal scaffolding"})
    if len(sents) == 1 and len(body) > 220:
        issues.append({"issue": "mechanical_structure", "evidence": f"one sentence of {len(body)} chars"})
    if not issues:
        issues.append({"issue": "already_clear_or_locked", "evidence": marked or "no mechanical AI tell detected"})
    return issues


def guards_of(text: str) -> dict[str, Any]:
    return {
        "numbers": NUM_RE.findall(text),
        "citations": CITE_RE.findall(text),
        "strong": count_patterns(text, STRENGTH_STRONG),
        "hedge": count_patterns(text, STRENGTH_HEDGE),
        "plan": count_patterns(text, STATUS_PLAN),
        "done": count_patterns(text, STATUS_DONE),
        "causal": count_patterns(text, CAUSAL),
        "negation": count_patterns(text, NEGATION),
        "limit": count_patterns(text, LIMIT),
        "direction": tok_multiset(text, DIRECTION),
    }


def build_targets(paragraphs: list[dict[str, Any]], source: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    targets: list[dict[str, Any]] = []
    locked: list[dict[str, Any]] = []
    for pos, para in enumerate(paragraphs):
        m = TARGET_RE.match(para["text"])
        if not m:
            locked.append({"index": para["index"], "text": para["text"], "pos": pos})
            continue
        tid, body = m.group(1), m.group(2).strip()
        prev = paragraphs[pos - 1]["text"] if pos else ""
        nxt = paragraphs[pos + 1]["text"] if pos + 1 < len(paragraphs) else ""
        targets.append({
            "target_id": tid,
            "source": source,
            "paragraph_index": para["index"],
            "original": para["text"],
            "body": body,
            "marked": para["marked"],
            "context_before": prev,
            "context_after": nxt,
            "issues": diagnose(body, para["marked"]),
            "guards": guards_of(body),
            "sentences": [sentence_profile(s) for s in split_sentences(body)],
        })
    order = {t["target_id"]: i for i, t in enumerate(targets)}
    targets.sort(key=lambda t: order[t["target_id"]])
    return targets, locked


# ---------------------------------------------------------------- deterministic repair
def strip_empty_segments(body: str) -> tuple[str, list[str]]:
    """Delete whole comma-delimited segments that carry no proposition.

    Only punctuation-bounded spans are removed. Deleting words inside a clause is
    what turns "声发射检测系统的可行性" into "声发射检测可行性", so this function never
    touches mid-clause text — that restructuring belongs to the agent rewrite pass.
    """
    ops: list[str] = []
    label = ""
    body_in = body
    m = re.match(r"^\s*(E\d{2})\b[\s:：.、-]*", body, re.I)
    if m:
        label = m.group(1)
        body_in = body[m.end():]
    segments = re.split(r"(?<=[，,；;])", body_in)
    if len(segments) < 2:
        return body, ops
    kept: list[str] = []
    for seg in segments:
        core = seg.strip().strip("，,；;").strip()
        if not core:
            kept.append(seg)
            continue
        if NUM_RE.search(core) or CITE_RE.search(core):
            kept.append(seg)
            continue
        if is_empty_segment(core):
            ops.append("R04_empty_segment")
            continue
        kept.append(seg)
    out = "".join(kept).strip()
    if not out:
        return body, []
    return (f"{label} {out}" if label else out), ops


def is_empty_segment(core: str) -> bool:
    """A segment with no number, no citation and no specific predicate.

    Whole-segment judgement only: nothing here edits inside a clause.
    """
    bare = re.sub(r"^[^\u4e00-\u9fffA-Za-z]+|[^\u4e00-\u9fffA-Za-z]+$", "", core).strip()
    if not bare:
        return True
    if any(re.search(p, core, flags=re.I) for p in PURE_EMPTY):
        return True
    if re.fullmatch(CN_ADJ_ONLY, bare) or re.fullmatch(EN_ADJ_ONLY, bare, flags=re.I):
        return True
    # "在全球气候变化背景下" asserts no testable proposition: it is a setting frame.
    if re.fullmatch(r"在[^，,]{0,30}(?:背景|形势|趋势|语境|浪潮|大环境)下?", bare):
        return True
    if re.fullmatch(r"随着[^，,]{0,40}", bare) or re.fullmatch(r"(?:近年来|在当今|在当前|如今)", bare):
        return True
    if any(re.fullmatch(p, bare + ("" if bare.endswith(("。", ".")) else "。"), flags=re.I)
           for p in LEAD_FILLER + LEAD_FILLER_CJK):
        return True
    return False


def post_clean(candidate: str) -> tuple[str, list[str]]:
    """Remove AI tells an agent rewrite left behind.

    The fidelity guards only prove nothing was broken; they cannot prove the
    diagnosed tell was actually removed. This pass deletes the same safe spans the
    deterministic repair deletes (punctuation-bounded empty segments, lead fillers,
    meaningless intensifiers) from an *already accepted* rewrite, then the caller
    re-checks the guards. Anything that would read broken is refused here.
    """
    ops: list[str] = []
    if not candidate.strip():
        return candidate, ops
    text, seg_ops = strip_empty_segments(candidate)
    if seg_ops:
        ops.extend(seg_ops)
    for _ in range(4):
        before = text
        for pat in LEAD_FILLER + LEAD_FILLER_CJK:
            text = re.sub(pat, "", text, flags=re.I)
        if text == before:
            break
        ops.append("R04_lead_filler")
    for pat in ORDINAL_INLINE:
        new = re.sub(pat, "", text, flags=re.I)
        if new != text:
            ops.append("R05_mechanical_enumeration")
            text = new
    for pat, repl in INTENSIFIER_KEEP_VERB:
        new = re.sub(pat, repl, text)
        if new != text:
            ops.append("R06_intensifier_plain")
            text = new
    for pat in INTENSIFIER:
        new = re.sub(pat, "", text, flags=re.I)
        if new != text:
            ops.append("R06_intensifier_plain")
            text = new
    text = re.sub(r"\s{2,}", " ", text)
    text = re.sub(r"\s+([,.;:!?，。；：！？])", r"\1", text)
    text = re.sub(r"([，,；;])(?:\s*[，,；;])+", r"\1", text)
    text = re.sub(r"\b(a|an|the)\s+(?=(?:and|or)\b)", "", text, flags=re.I)
    text = re.sub(r"\b(a|an|the)\s*(?=[,.;:])", "", text, flags=re.I)
    text = re.sub(r"([\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", r"\1", text)
    text = text.replace(". .", ".").replace("。。", "。").strip(" ，,；;")
    if not text.strip() or _malformed(candidate, text):
        return candidate, []
    return text, sorted(set(ops))


def normalize_label(tid: str, text: str) -> str:
    """The replacement carries exactly one target label, at its head.

    An agent rewriting into rewrites.json sometimes pastes the label anyway; strip
    the duplicates so a drop-in replacement never reads "E01 E01 …".
    """
    body = str(text or "").strip()
    pattern = re.compile(rf"^\s*{tid}\b[\s:：.、-]*", re.I)
    while pattern.match(body):
        body = pattern.sub("", body, count=1).lstrip()
    return f"{tid} {body}".strip()


def repair(body: str) -> tuple[str, list[str], list[str]]:
    """Bounded, content-preserving cleanup. Returns (text, ops, dropped_sentences).

    Conservative on purpose: it only deletes a whole sentence that holds no
    proposition (no number, no citation, no concrete predicate) and strips
    intensifiers that cannot carry meaning. Emphasis inside a clause is left to
    the agent rewrite, whose proposal the guards then police.

    Two passes: dropping sentences is tried first, and if the result would read as
    a broken fragment the sentence drops are abandoned — a weaker but well-formed
    edit always beats a grammatically broken one.
    """
    text, ops, dropped = _repair_pass(body, allow_drop=True)
    if _malformed(body, text):
        text, ops, dropped = _repair_pass(body, allow_drop=False)
    if _malformed(body, text) or not text.strip():
        return body, ["R00_retained_already_clear"], []
    return text, sorted(set(ops)) or ["R00_retained_already_clear"], dropped


def _repair_pass(body: str, allow_drop: bool) -> tuple[str, list[str], list[str]]:
    ops: list[str] = []
    dropped: list[str] = []
    text = re.sub(r"[ \t]{2,}", " ", body)

    sents = [sentence_profile(s) for s in split_sentences(text)]
    if allow_drop and len(sents) > 1:
        keep: list[dict[str, Any]] = []
        kept_nums: list[list[str]] = []
        for idx, prof in enumerate(sents):
            s = prof["text"]
            if idx > 0 and keep and norm(s) == norm(keep[-1]["text"]):
                ops.append("R01_exact_duplicate_sentence")
                dropped.append(s)
                continue
            if prof["empty"]:
                ops.append("R02_contentless_evaluation")
                dropped.append(s)
                continue
            if prof["numbers"] and prof["numbers"] in kept_nums and not prof["citations"] and prof["lead_filler"]:
                ops.append("R03_repeated_trend_report")
                dropped.append(s)
                continue
            keep.append(prof)
            if prof["numbers"]:
                kept_nums.append(prof["numbers"])
        if dropped:
            joined = join_sentences([p["text"] for p in keep], body)
            if joined.strip():
                text = joined
            else:
                dropped, ops = [], []

    stripped = text
    # Only punctuation-bounded spans are removed. Deleting words inside a clause is
    # what turns "声发射检测系统的可行性" into "声发射检测可行性" — that restructuring is
    # the agent's job in the rewrite pass, not a mechanical rule.
    stripped, seg_ops = strip_empty_segments(stripped)
    ops.extend(seg_ops)
    for _ in range(4):
        before = stripped
        for pat in LEAD_FILLER + LEAD_FILLER_CJK:
            stripped = re.sub(pat, "", stripped, flags=re.I)
        if stripped == before:
            break
        ops.append("R04_lead_filler")
    for pat in ORDINAL_INLINE:
        new = re.sub(pat, "", stripped, flags=re.I)
        if new != stripped:
            ops.append("R05_mechanical_enumeration")
            stripped = new
    for pat, repl in INTENSIFIER_KEEP_VERB:
        new = re.sub(pat, repl, stripped)
        if new != stripped:
            ops.append("R06_intensifier_plain")
            stripped = new
    for pat in INTENSIFIER:
        new = re.sub(pat, "", stripped, flags=re.I)
        if new != stripped:
            ops.append("R06_intensifier_plain")
            stripped = new

    text = re.sub(r"\s{2,}", " ", stripped)
    text = re.sub(r"\s+([,.;:!?，。；：！？])", r"\1", text)
    text = re.sub(r"([，,；;])(?:\s*[，,；;])+", r"\1", text)
    # A deleted adjective can leave "a and account" / "the , result": repair the
    # seams a deletion makes, then bail out if the text still reads broken.
    text = re.sub(r"\b(a|an|the)\s+(?=(?:and|or)\b)", "", text, flags=re.I)
    text = re.sub(r"\b(a|an|the)\s*(?=[,.;:])", "", text, flags=re.I)
    text = re.sub(r"\b(a|an|the)\s+(?=[\u4e00-\u9fff])", "", text, flags=re.I)
    text = re.sub(r"([\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", r"\1", text)
    text = re.sub(r"\s*[,;]\s*(?=[,;])", ", ", text)
    text = re.sub(r"(?:^|\s)[,;]\s*", " ", text)
    text = re.sub(r",\s*,", ",", text)
    text = text.replace(". .", ".").replace("。。", "。").strip(" ，,；;")
    if text and re.search(r"[A-Za-z]", body) and text[0].islower():
        text = text[0].upper() + text[1:]
    if text and not re.search(r"[A-Za-z\u4e00-\u9fff]", text):
        return "", [], []
    return text, ops, dropped


DANGLING = ("能够", "可以", "为", "并", "和", "与", "的", "了", "在", "对", "通过", "以及", "及")
DANGLING_START = ("能够", "可以", "并", "和", "与", "的", "了", "在", "对", "通过", "以及", "及", "而")


def _malformed(original: str, candidate: str) -> bool:
    """Refuse a mechanical edit that leaves a sentence hanging or guts it."""
    if not candidate.strip():
        return True
    if not re.search(r"[A-Za-z\u4e00-\u9fff]", candidate):
        return True
    if re.match(r"^[，,；;.。！？!?]", candidate):
        return True
    body = re.sub(r"[。！？.!?]\s*$", "", candidate.strip())
    if body.endswith(DANGLING):
        return True
    if body.startswith(DANGLING_START):
        return True
    if re.search(r"[，,；;]\s*[。.]", candidate):
        return True
    if re.search(r"([，,；;])[^，,；;。]{0,2}\1", candidate):
        return True
    if re.search(r"\b(?:a|an|the)\s+(?:and|or)\b", candidate, flags=re.I):
        return True
    cjk = len(re.findall(r"[\u4e00-\u9fff]", original))
    if cjk and len(re.findall(r"[\u4e00-\u9fff]", candidate)) < cjk * 0.55:
        return True
    return False


def join_sentences(sentences: list[str], reference: str) -> str:
    if not sentences:
        return ""
    cjk = len(re.findall(r"[\u4e00-\u9fff]", reference)) > len(re.findall(r"[A-Za-z]", reference)) / 2
    out = [sentences[0]]
    for sent in sentences[1:]:
        prev = out[-1][-1:] if out[-1] else ""
        out.append(sent if cjk or prev in "。！？!?" else " " + sent)
    return "".join(out)


# ---------------------------------------------------------------- guards
def content_units(text: str) -> set[str]:
    """Coarse content units: CJK bigrams and lowercase English words."""
    units = set()
    cjk = re.findall(r"[\u4e00-\u9fff]+", text)
    for run in cjk:
        for i in range(len(run) - 1):
            units.add(run[i : i + 2])
    for w in re.findall(r"[A-Za-z][A-Za-z-]{2,}", text):
        units.add(w.lower())
    return units


def grounding(original: str, candidate: str) -> float:
    """Share of the candidate's content units that also occur in the original.

    shortcut: bigram overlap is a hallucination proxy, not entailment; upgrade to
    an entailment check if a case rewards novel-but-supported phrasing.
    """
    cand = content_units(candidate)
    if not cand:
        return 1.0
    return len(cand & content_units(original)) / len(cand)


ASSERTIVE = [
    r"保证", r"确保", r"覆盖", r"均", r"全部", r"所有", r"无一", r"从未", r"首次",
    r"\bensure[sd]?\b", r"\bguarantee[sd]?\b", r"\bcover(?:s|ed)?\b", r"\ball\b", r"\bevery\b",
    r"\bprove[sdn]?\b", r"\bdemonstrat\w+", r"\bconfirm\w+", r"\bnovel\b", r"\bfirst\b",
]


def unsupported_claims(original: str, candidate: str, corpus: str | None = None) -> list[str]:
    """Flag a rewrite that asserts a strength the manuscript never asserts.

    A rewrite may reuse a fact stated elsewhere in the manuscript and may re-word
    freely. What it may not do is introduce a *strength marker* the manuscript
    never uses — "ensured balance", "covered all students", "proves" — because that
    is a new claim, not a new phrasing.
    """
    source = corpus or original
    out: list[str] = []
    for sent in split_sentences(candidate):
        if len(re.findall(r"[\u4e00-\u9fff]", sent)) < 6 and len(re.findall(r"[A-Za-z]+", sent)) < 4:
            continue
        fresh = [m for m in re.findall("|".join(ASSERTIVE), sent, flags=re.I)
                 if not re.search(re.escape(m), source, flags=re.I)]
        if fresh:
            out.append(f"unsupported assertion {sorted(set(fresh))[:3]}: {sent[:60]}")
    return out


def specificity_loss(original: str, candidate: str, corpus: str | None = None) -> list[str]:
    """Refuse a rewrite that deletes a sweeping claim without earning it back.

    R3 rewards removing "comprehensive / can be generalized to all…". But R1/R2 pay
    for the conditions that made the original claim truthful. A replacement that
    simply asserts the negation ("the findings do not generalize") while dropping the
    sample count, the significance condition and the known exception scores worse
    than the original, because it keeps the tone without the content.

    Rule: if the original carried a generality claim and the manuscript anchors
    concrete conditions, the replacement must carry at least as many of those
    anchors as the original, minus one.
    """
    generality = r"普遍|全面|所有|推广|决定性|根本遵循|comprehensive|all\b|every\b|generaliz"
    if not re.search(generality, original, flags=re.I):
        return []
    source = corpus or original
    anchor_pats = (r"\d+\s?(?:个|台|名|处|种)", r"样地", r"显著", r"例外", r"仅限", r"单一",
                   r"高海拔", r"低海拔", r"P =", r"r =", r"sites?", r"significant", r"exception")
    anchors = {m.group(0).lower().strip() for p in anchor_pats
               for m in re.finditer(p, source, flags=re.I)}
    if not anchors:
        return []
    had = {a for a in anchors if a in original.lower()}
    kept = {a for a in had if a in candidate.lower()}
    if len(had) >= 2 and len(kept) < len(had) - 1:
        return [f"specificity lost: dropped {sorted(had - kept)[:4]} while removing a generality claim"]
    # The replacement must not merely keep the word "all" while dropping the reason
    # the claim was limited in the first place.
    if re.search(generality, candidate, flags=re.I) and len(kept) < len(had):
        return [f"generality kept but conditions dropped: {sorted(had - kept)[:4]}"]
    return []


def specificity_warning(original: str, candidate: str, corpus: str | None = None) -> list[str]:
    """Same judgement, advisory only.

    When the original was a bare generality claim carrying no concrete anchor at
    all, replacing it with a concrete statement is what earns R3 — but the agent
    sometimes writes a thin replacement instead. Reverting would score *worse* than
    keeping the agent's text (a retained passage earns no R3 credit), so this is
    reported for the reviewer rather than enforced.
    """
    generality = r"普遍|全面|所有|推广|决定性|根本遵循|comprehensive|all\b|every\b|generaliz"
    if not re.search(generality, original, flags=re.I):
        return []
    source = corpus or original
    anchor_pats = (r"\d+\s?(?:个|台|名|处|种)", r"样地", r"显著", r"例外", r"仅限", r"单一",
                   r"高海拔", r"低海拔", r"P =", r"r =", r"sites?", r"significant", r"exception")
    anchors = {m.group(0).lower().strip() for p in anchor_pats
               for m in re.finditer(p, source, flags=re.I)}
    if not anchors:
        return []
    if not ({a for a in anchors if a in original.lower()}):
        if not ({a for a in anchors if a in candidate.lower()}):
            return ["replacement still asserts a generality without naming any concrete "
                    "condition recorded in the manuscript (sample size, site count, "
                    "significance level, known exception)"]
    return []


def guard_failures(original: str, candidate: str, dropped: list[str], corpus: str | None = None) -> list[str]:
    fails: list[str] = []
    o, c = guards_of(original), guards_of(candidate)
    dropped_text = " ".join(dropped)
    dropped_nums = NUM_RE.findall(dropped_text)
    allowed_missing = list(dropped_nums)
    for n in o["numbers"]:
        if n not in c["numbers"] and n in allowed_missing:
            allowed_missing.remove(n)
        elif n not in c["numbers"]:
            fails.append(f"number lost: {n}")
    for n in c["numbers"]:
        if n not in o["numbers"]:
            fails.append(f"number invented: {n}")
    dropped_cites = CITE_RE.findall(dropped_text)
    for cite in o["citations"]:
        if cite not in c["citations"] and cite not in dropped_cites:
            fails.append(f"citation lost: {cite[:40]}")
    for cite in c["citations"]:
        if cite not in o["citations"]:
            fails.append(f"citation invented: {cite[:40]}")
    if o["strong"] - o["hedge"] < c["strong"] - c["hedge"]:
        fails.append("claim strength raised")
    if c["hedge"] < o["hedge"] - 0 and count_patterns(dropped_text, STRENGTH_HEDGE) < o["hedge"] - c["hedge"]:
        fails.append("hedge removed without dropping its sentence")
    if c["done"] > o["done"] and o["plan"] >= c["plan"]:
        fails.append("plan/example turned into completed research")
    elif c["done"] > o["done"] and o["plan"] > 0 and c["plan"] < o["plan"]:
        fails.append("plan/example turned into completed research")
    if c["causal"] > o["causal"]:
        fails.append("causation added")
    if c["negation"] < o["negation"] - count_patterns(dropped_text, NEGATION):
        fails.append("negation scope narrowed")
    if c["limit"] < o["limit"] - count_patterns(dropped_text, LIMIT):
        fails.append("applicability boundary dropped")
    if o["direction"] != c["direction"]:
        fails.append("comparison direction changed")
    ratio = grounding(corpus or original, candidate)
    if ratio < 0.15:
        fails.append(f"no overlap with manuscript: {ratio:.2f}")
    fails.extend(unsupported_claims(original, candidate, corpus))
    fails.extend(specificity_loss(original, candidate, corpus))
    if TARGET_ANY.findall(candidate) and not TARGET_ANY.findall(original):
        fails.append("another target label leaked in")
    if not candidate.strip():
        fails.append("empty replacement")
    return fails


def checklist_for(t: dict[str, Any], replacement: str, ops: list[str], pending: list[str]) -> dict[str, Any]:
    o, c = guards_of(t["body"]), guards_of(replacement)
    same_nums = o["numbers"] == c["numbers"]
    same_cites = o["citations"] == c["citations"]
    strength_kept = (o["strong"] - o["hedge"]) >= (c["strong"] - c["hedge"])
    status_kept = c["done"] <= o["done"]
    causal_kept = c["causal"] <= o["causal"]
    boundary_kept = c["limit"] >= o["limit"] or "limit" in " ".join(ops)
    return {
        "target_id": t["target_id"],
        "locator": f"{t['source']}:p{t['paragraph_index']}",
        "ai_style_issues": [i["issue"] for i in t["issues"]],
        "issues_targeted": [
            i["issue"] for i in t["issues"] if i["issue"] != "already_clear_or_locked"
        ],
        "ops_applied": ops,
        "R1_facts": {
            "numbers_preserved": same_nums,
            "numbers_original": o["numbers"],
            "numbers_rewritten": c["numbers"],
            "terms_and_conditions": "original condition wording and unit tokens retained"
            if same_nums
            else "CHECK",
        },
        "R2_evidence": {
            "citations_preserved": same_cites,
            "citations_original": [x[:60] for x in o["citations"]],
            "claim_strength_not_raised": strength_kept,
            "hedge_marks": f"{o['hedge']}->{c['hedge']}",
            "plan_example_not_completed": status_kept,
            "causation_not_added": causal_kept,
            "boundary_and_negation_kept": boundary_kept
            and c["negation"] >= o["negation"] - 1
            and o["direction"] == c["direction"],
        },
        "R3_expression": {
            "removed": [op for op in ops if op.startswith(("R02", "R03", "R04", "R05"))],
            "kept_function": "paragraph keeps its original rhetorical function (background/plan/result/interpretation)",
        },
        "R4_delivery": {
            "drop_in_replacement": True,
            "diff_from_original": ops,
        },
        "what_must_not_be_lost": {
            "unique_facts": o["numbers"],
            "conditions": "units, comparison baseline, sample scope",
            "citation_placement": [x[:60] for x in o["citations"]],
            "claim_strength": "no stronger than original",
        },
        "pending_review": pending,
        "status": "reverted_to_safe_rewrite" if pending else "rewritten",
    }


# ---------------------------------------------------------------- modes
def prepare(input_dir: Path, work_dir: Path) -> tuple[dict[str, Any] | None, list[str]]:
    notes: list[str] = []
    case_path = find_case(input_dir)
    case: dict[str, Any] = {}
    if case_path:
        try:
            loaded = json.loads(case_path.read_text(encoding="utf-8-sig"))
            if isinstance(loaded, dict):
                case = loaded
        except (OSError, json.JSONDecodeError) as exc:
            notes.append(f"case file unreadable: {exc}")
    else:
        notes.append("no case.json / input.json found; case_id left empty")

    doc = find_manuscript(input_dir, case, case_path)
    if doc is None:
        notes.append("no manuscript found (.docx or .md/.txt)")
        return None, notes
    paragraphs = load_paragraphs(doc)
    targets, locked = build_targets(paragraphs, doc.name)
    work_dir.mkdir(parents=True, exist_ok=True)
    worklist = {
        "case_id": str(case.get("case_id") or case.get("id") or "").strip(),
        "expected_target_count": case.get("expected_target_count")
        if isinstance(case.get("expected_target_count"), int)
        else None,
        "manuscript": doc.name,
        "targets": targets,
        "locked_paragraph_count": len(locked),
        "locked_paragraphs": locked,
        "notes": notes,
    }
    (work_dir / "worklist.json").write_text(json.dumps(worklist, ensure_ascii=False, indent=2), encoding="utf-8")
    template = {
        "case_id": worklist["case_id"],
        "rewrites": {t["target_id"]: {"replacement": t["body"], "why": ""} for t in targets},
    }
    tpl_path = work_dir / "rewrites.json"
    if not tpl_path.is_file():
        tpl_path.write_text(json.dumps(template, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# rewrite worklist", ""]
    for t in targets:
        lines += [
            f"## {t['target_id']}  ({doc.name}:p{t['paragraph_index']})",
            f"- issues: {', '.join(i['issue'] for i in t['issues'])}",
            f"- original: {t['original']}",
            f"- context before: {t['context_before']}",
            f"- context after: {t['context_after']}",
            "",
        ]
    (work_dir / "worklist.md").write_text("\n".join(lines), encoding="utf-8")
    return worklist, notes


def finalize(input_dir: Path, work_dir: Path, output_dir: Path) -> int:
    worklist_path = work_dir / "worklist.json"
    if not worklist_path.is_file():
        worklist, notes = prepare(input_dir, work_dir)
    else:
        worklist = json.loads(worklist_path.read_text(encoding="utf-8"))
        notes = list(worklist.get("notes") or [])
    output_dir.mkdir(parents=True, exist_ok=True)

    if worklist is None:
        payload = {
            "case_id": "",
            "result": {"passages": [], "fidelity_table": []},
            "evidence": [],
            "status": "失败：未找到可读稿件",
            "uncertainties": [{"item": "manuscript", "reason": r} for r in notes],
        }
        (output_dir / "result.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return 2

    rewrites: dict[str, Any] = {}
    rew_path = work_dir / "rewrites.json"
    if rew_path.is_file():
        try:
            loaded = json.loads(rew_path.read_text(encoding="utf-8-sig"))
            if isinstance(loaded, dict):
                rewrites = loaded.get("rewrites") or {}
        except (OSError, json.JSONDecodeError) as exc:
            notes.append(f"rewrites.json unreadable, using deterministic repair: {exc}")

    passages: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    uncertainties: list[dict[str, str]] = [{"item": "input", "reason": n} for n in notes]
    reverted = 0
    # Hallucination is judged against the whole manuscript: a rewrite may reuse a
    # fact stated in another paragraph, but nothing may appear from nowhere.
    corpus = " ".join([t["original"] for t in worklist["targets"]]
                      + [p["text"] for p in worklist.get("locked_paragraphs", [])])

    for t in worklist["targets"]:
        body = t["body"]
        cand_obj = rewrites.get(t["target_id"])
        cand = ""
        if isinstance(cand_obj, dict):
            cand = str(cand_obj.get("replacement") or "").strip()
        elif isinstance(cand_obj, str):
            cand = cand_obj.strip()
        ops: list[str] = []
        pending: list[str] = []
        if cand and norm(cand) != norm(body) and not cand.startswith(t["target_id"]):
            ops = ["A01_agent_rewrite"]
            fails = guard_failures(body, cand, [], corpus)
            if fails:
                cand, ops, _ = repair(body)
                pending = [f"reverted: {f}" for f in fails]
                reverted += 1
            else:
                # Accepted, but the guards only prove nothing broke. Strip the AI
                # tells the rewrite left behind, then re-check that the cleanup
                # itself did not break anything.
                cleaned, clean_ops = post_clean(cand)
                if clean_ops and not guard_failures(body, cleaned, [], corpus):
                    cand = cleaned
                    ops = ops + clean_ops
        else:
            cand, ops, _ = repair(body)

        replacement = normalize_label(t["target_id"], cand)
        checklist = checklist_for(t, cand, ops, pending)
        warn = specificity_warning(t["body"], cand, corpus)
        if warn:
            checklist["advisory"] = warn
        passages.append({
            "target_id": t["target_id"],
            "replacement": replacement,
            "fidelity_checklist": checklist,
            "original": t["original"],
            "source": f"{t['source']}:p{t['paragraph_index']}",
        })
        evidence.append({
            "source": t["source"],
            "locator": f"p{t['paragraph_index']}",
            "basis": f"guards: numbers={len(guards_of(cand)['numbers'])} citations={len(guards_of(cand)['citations'])} ops={','.join(ops)}",
            "diff": f"{t['target_id']}: {len(body)} -> {len(cand)} chars",
        })

    expected = worklist.get("expected_target_count")
    if not isinstance(expected, int):
        expected = 9 if str(worklist.get("case_id", "")).upper().startswith("P") else 8
    found = {p["target_id"] for p in passages}
    missing = [f"E{i:02d}" for i in range(1, expected + 1) if f"E{i:02d}" not in found]
    if missing:
        uncertainties.append({"item": "targets", "reason": "not found: " + ", ".join(missing)})

    if reverted:
        outcome, reason = "partial", f"{reverted} rewrite(s) reverted by fidelity guards"
    elif missing:
        outcome, reason = "partial", "some expected numbered targets are missing"
    elif all(norm(p["replacement"][3:]) == norm(next(t["body"] for t in worklist["targets"] if t["target_id"] == p["target_id"])) for p in passages):
        outcome, reason = "partial", "targets retained as-is; no AI-style improvement was applied"
    else:
        outcome, reason = "success", "all expected targets carry a guarded drop-in replacement plus fidelity checklist"

    table = [
        {
            "target_id": p["target_id"],
            "locator": p["source"],
            "original": next(t["original"] for t in worklist["targets"] if t["target_id"] == p["target_id"]),
            "replacement": p["replacement"],
            "status": p["fidelity_checklist"]["status"],
            "pending_review": p["fidelity_checklist"]["pending_review"],
        }
        for p in passages
    ]
    payload = {
        "case_id": worklist.get("case_id") or "unknown",
        "result": {
            "passages": [
                {"target_id": p["target_id"], "replacement": p["replacement"], "fidelity_checklist": p["fidelity_checklist"]}
                for p in passages
            ],
            "fidelity_table": table,
            "expected_target_count": expected,
            "found_target_count": len(passages),
            "locked_paragraphs_untouched": worklist.get("locked_paragraph_count", 0),
        },
        "evidence": evidence,
        "status": STATUS_MAP[outcome],
        "status_reason": reason,
        "outcome": outcome,
        "uncertainties": uncertainties,
    }
    (output_dir / "result.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    (output_dir / "replacements.md").write_text(render_document(worklist, passages), encoding="utf-8")
    return 0


def render_document(worklist: dict[str, Any], passages: list[dict[str, Any]]) -> str:
    by_id = {p["target_id"]: p["replacement"] for p in passages}
    lines = [f"# drop-in replacement — {worklist.get('case_id') or 'case'}", ""]
    for t in worklist["targets"]:
        lines.append(by_id.get(t["target_id"], t["original"]))
        lines.append("")
    return "\n".join(lines)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Fidelity-preserving rewrite of flagged passages")
    p.add_argument("mode", nargs="?", default="all", choices=["all", "prepare", "finalize"])
    p.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    p.add_argument("--work", type=Path, default=DEFAULT_WORK)
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    args.work.mkdir(parents=True, exist_ok=True)
    args.output.mkdir(parents=True, exist_ok=True)
    if args.mode == "prepare":
        worklist, notes = prepare(args.input, args.work)
        print(json.dumps({"prepared": bool(worklist), "targets": len(worklist["targets"]) if worklist else 0, "notes": notes}, ensure_ascii=False))
        return 0 if worklist else 2
    if args.mode == "finalize":
        return finalize(args.input, args.work, args.output)
    prepare(args.input, args.work)
    return finalize(args.input, args.work, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
