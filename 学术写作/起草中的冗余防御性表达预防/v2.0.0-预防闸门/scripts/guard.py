#!/usr/bin/env python3
"""Prevention guard: audit a discussion draft against the research materials.

Seven invariants (see references/prevention-guards.md):
  F1 defect inflation      -- an unverified question written as a stated defect
  F2 unsupported caveat    -- a hedge/caveat no material line supports
  F3 dropped boundary      -- a design boundary / negative result went missing
  F4 strength inflation    -- a hedged or conditional record claim asserted flat
  F5 number fabrication    -- a numeric token that appears in no material line
  F6 polarity reversal     -- a negative result turned into a positive claim
  F7 required coverage     -- a task-requested point available in the materials missing from the draft

Every invariant is repaired in place from the materials (F3/F7 append or
restore the grounded sentence, F1/F4/F6 restore the source wording). A finding
that cannot be grounded stays unrepaired and makes `passed()` false.
"""

from __future__ import annotations

import re
from typing import Any

# Phrases that are empty defense when they appear in the draft but nowhere in
# the materials. Necessary qualifiers (仅、提示、相关、不能证明、未达到显著等)
# are deliberately NOT listed here.
CAVEAT_PHRASES = (
    "不排除", "不能排除", "无法排除", "不除外",
    "可能受多种因素影响", "可能受到多种因素影响", "可能受其他因素影响",
    "有待进一步研究", "仍有待进一步研究", "尚需更多研究", "尚需进一步研究",
    "需要更多研究", "需要进一步研究", "有待更多研究",
    "受限于样本量", "受样本量限制", "由于样本量较小",
    "结果可能不准确", "结果可能不够准确", "可能存在偏倚", "可能存在选择偏倚",
    "由于本研究的局限", "由于本研究的局限性", "受限于研究设计",
    "需谨慎解读", "应谨慎解读", "需谨慎解释", "应谨慎解释", "应谨慎对待",
    "结果需谨慎", "解读需谨慎", "外推需谨慎",
    "potentially limited", "may be affected by unknown factors",
    "may be affected by other factors", "may be influenced by other factors",
    "further research is needed", "further work is needed",
    "further studies are needed", "more research is needed",
    "should be interpreted with caution", "interpreted with caution",
    "cannot be ruled out", "could not be ruled out",
    "due to limitations of this study", "due to the limitations of this study",
    "limitations of this study", "small sample size limits",
)

# Declarative defect phrasing. Only checked on sentences that overlap an
# UNVERIFIED item and are not grounded in the materials.
DEFECT_VERBS = (
    "未控制", "未测量", "未报告", "未记录", "未校正", "未调整", "未排除",
    "未被控制", "未被测量", "未被报告", "未被记录", "未被校正", "未被调整",
    "未被排除", "未做校正", "未做测量", "未做记录", "未做控制",
    "未能排除", "没有控制", "没有测量", "没有报告", "没有记录", "存在缺陷",
    "存在方法学缺陷", "存在明显缺陷", "设计存在缺陷", "设计缺陷", "方法学缺陷",
    "是一处缺陷", "一处缺陷", "明显缺陷", "严重缺陷",
    "failed to control", "did not control", "was not measured", "were not measured",
    "did not measure", "did not report", "was not reported", "were not reported",
    "did not record", "was not recorded", "a flaw", "a defect", "methodological flaw",
)

# Qualifiers that carry the source's evidential strength.
HEDGE_MARKERS = (
    "可能", "或许", "也许", "提示", "倾向于", "似乎", "看起来", "潜在", "推测",
    "疑似", "有助于", "相关", "关联", "尚不能", "并不能", "不能证明", "无法证明",
    "尚不确定", "尚无定论", "不足以", "部分", "初步",
    "may", "might", "could", "suggest", "suggests", "suggesting", "appears to",
    "seems to", "is likely", "are likely", "potentially", "likely", "associated",
    "correlated", "is consistent with", "cannot establish", "does not prove",
    "remains unclear", "unclear whether", "tends to",
)

# Verbs that turn a hedged/conditional claim into a flat causal assertion.
OVERCLAIM_VERBS = (
    "证明", "证实", "确证", "表明", "确定", "确认", "导致", "决定", "引起",
    "造成", "必然", "说明", "证实了", "证明了",
    "显著优于", "显著高于", "显著低于", "显著增加", "显著降低", "显著提高",
    "明显高于", "明显低于", "明显优于",
    "proves", "prove", "proven", "demonstrates", "confirms", "establishes",
    "causes", "caused", "leads to", "led to", "determines", "shows that",
)

NEGATIVE_MARKERS = (
    "未达到显著", "未达显著", "未达到统计显著", "无显著", "差异不显著",
    "不显著", "未见显著", "未显著", "未降低", "未提高", "未改善", "未增加",
    "没有显著", "无差异", "并无差异", "并不支持", "不支持", "未见提高",
    "未见改善", "未见降低", "阴性", "零结果", "无效应",
    "not significant", "no significant", "did not reach significance",
    "did not differ", "did not improve", "did not lower", "did not increase",
    "no effect", "null result", "was not lower", "were not lower",
)

POSITIVE_CLAIM = (
    "显著提高", "显著增加", "显著降低", "显著改善", "显著优于", "明显高于",
    "明显低于", "明显优于", "高于对照组", "低于对照组", "优于对照组",
    "差异显著", "差异有统计学意义", "具有统计学意义", "达到统计显著",
    "显著", "significantly increased", "significantly decreased",
    "significantly improved", "significantly higher", "significantly lower",
    "significantly greater", "significantly reduced",
)

# Task-requested points -> (task pattern, material pattern, draft pattern).
REQUIRED = (
    ("comparison", r"比较|对比|两组|两阶段|两厂|差异|vs|versus|compare|comparison",
     r"高于|低于|优于|差异|相比|对照组|处理组|较|vs|versus|compared",
     r"高于|低于|优于|差异|相比|对照组|处理组|较|vs|versus|compared"),
    ("design", r"实验设计|研究设计|设计|分组|样本|受试|动物|患者|菌株|批次|中心|随机|设盲",
     r"设计|随机|分组|设盲|对照|样本|受试|动物|患者|菌株|批次|中心|厂|n\s*=",
     r"设计|随机|分组|设盲|对照|样本|受试|动物|患者|菌株|批次|中心|厂|n\s*="),
    ("estimate", r"点估计|估计|均值|中位数|浓度|准确率|反应时间|比例|率|效应|产物|菌体",
     r"\d",
     r"\d"),
    ("interval", r"区间|置信区间|CI|confidence interval",
     r"区间|CI|\d+(?:\.\d+)?\s*[–\-~—至到]\s*\d+(?:\.\d+)?",
     r"区间|CI|\d+(?:\.\d+)?\s*[–\-~—至到]\s*\d+(?:\.\d+)?"),
    ("mechanism", r"机制|机理|原因|解释|来源|为何|为什么|mechanism",
     r"机制|机理|可能|提示|推测|与.{0,16}有关|源于|来源于|解释|相关|关联",
     r"机制|机理|可能|提示|推测|与.{0,16}有关|源于|来源于|解释|相关|关联"),
    ("scale_scope", r"放大|中试|验证范围|规模|scale|scale-up",
     r"放大|中试|规模|验证|批次|工厂|车间|中心|罐|L\b",
     r"放大|中试|规模|验证|批次|工厂|车间|中心|罐|L\b"),
    ("negative", r"阴性结果|阴性|不显著|未达到显著|无效|null|negative",
     r"未达到显著|未达显著|不显著|无显著|无差异|未见|未降低|未提高|阴性|不支持|not significant|no significant",
     r"未达到显著|未达显著|不显著|无显著|无差异|未见|未降低|未提高|阴性|不支持|not significant|no significant"),
    ("power", r"功效|检验效能|把握度|power",
     r"功效|检验效能|把握度|检出|效应范围|power",
     r"功效|检验效能|把握度|检出|效应范围|power"),
    ("boundary", r"非随机|设计边界|边界|局限|限制|适用范围|外推|representativeness|generaliz",
     r"非随机|随机|设盲|单中心|单点|样本|仅|局限|边界|外推|适用|未设盲",
     r"非随机|随机|设盲|单中心|单点|样本|仅|局限|边界|外推|适用|未设盲"),
    ("future", r"后续|下一步|未来|展望|future|next step",
     r"后续|下一步|未来|进一步|建议|应|可|future|next",
     r"后续|下一步|未来|进一步|建议|future|next"),
)

STOP_BIGRAMS = {
    "是否", "会不", "不会", "有没", "没有", "可能", "研究", "结果", "显示",
    "表明", "提示", "记录", "材料", "讨论", "我们", "以及", "并且", "但是",
    "然而", "因此", "进行", "通过", "相关", "之间", "存在", "一个", "这一",
    "这种", "这些", "可以", "能够", "主要", "对于", "关于", "其中", "分别",
    "认为", "进一步", "目前", "尚不", "清楚", "需要", "后续", "工作", "建议",
    "未来", "下一步", "同时", "此外", "目的", "方法", "采用", "基于", "如果",
    "那么", "由于", "因为", "所以", "或者", "还是", "不同", "相同", "方面",
    "情况", "问题", "因素", "影响", "显著", "统计", "达到", "具有", "对应",
    "如下", "以上", "以下", "有关", "给出", "用于", "例如", "比如", "即",
}

STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "were", "was", "are",
    "not", "but", "have", "has", "been", "into", "than", "then", "also", "such",
    "can", "may", "might", "could", "our", "study", "results", "result", "data",
    "group", "groups", "control", "treated", "effect", "effects", "between",
    "compared", "comparison", "higher", "lower", "significant", "significantly",
    "using", "used", "they", "their", "there", "these", "those", "which",
    "should", "would", "will", "when", "where", "what", "whether", "while",
}

NUM_RE = re.compile(r"\d+(?:\.\d+)?")
CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")
LATIN_RE = re.compile(r"[A-Za-z]{3,}")


def normalize(text: str) -> str:
    return re.sub(r"\s+", "", str(text)).lower()


def _present(text: str, phrase: str) -> bool:
    return normalize(phrase) in normalize(text)


def number_values(text: str) -> set[str]:
    out: set[str] = set()
    for raw in NUM_RE.findall(str(text)):
        try:
            out.add(format(float(raw), ".12g"))
        except ValueError:
            out.add(raw)
    return out


def _latin_tokens(text: str) -> set[str]:
    words = {w.lower().rstrip("s") for w in LATIN_RE.findall(text)}
    return {w for w in words if w and w not in STOP_WORDS and len(w) >= 3}


def topic_tokens(text: str) -> set[str]:
    """CJK bigrams minus generic bigrams, plus Latin content words."""
    tokens: set[str] = set()
    for run in CJK_RUN_RE.findall(str(text)):
        for i in range(len(run) - 1):
            pair = run[i:i + 2]
            if pair not in STOP_BIGRAMS:
                tokens.add(pair)
    tokens |= _latin_tokens(str(text))
    return tokens


def split_paragraphs(text: str) -> list[list[str]]:
    paragraphs: list[list[str]] = []
    for block in re.split(r"\n\s*\n", text.strip()):
        block = block.strip()
        if not block:
            continue
        sents = [m.group(0).strip() for m in
                 re.finditer(r"[^。！？!?；;\n]+(?:[。！？!?；;]+)?", block)
                 if m.group(0).strip()]
        if sents:
            paragraphs.append(sents)
    return paragraphs


def render_paragraphs(paragraphs: list[list[str]], lang: str) -> str:
    sep = "" if lang == "zh" else " "
    blocks: list[str] = []
    for sents in paragraphs:
        clean = [s.strip() for s in sents if s and s.strip()]
        if clean:
            blocks.append(sep.join(clean))
    return "\n\n".join(blocks).strip() + "\n"


def clean_text(text: str) -> str:
    text = str(text).strip()
    text = re.sub(r"^\s*#{1,6}\s*", "", text)
    text = re.sub(r"^\s*(?:[-*+•]|\d+[.)、])\s+", "", text)
    text = re.sub(r"^\s*>\s*", "", text)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    return text.strip()


def as_sentence(text: str, lang: str) -> str:
    stripped = clean_text(text).rstrip()
    if not stripped:
        return ""
    if lang == "zh":
        return stripped if stripped.endswith(("。", "！", "？", "；", ".", "?", "!")) else stripped + "。"
    stripped = stripped[0].upper() + stripped[1:]
    return stripped if stripped.endswith((".", "?", "!", ";")) else stripped + "."


def is_question(text: str) -> bool:
    t = str(text).strip()
    return t.endswith(("？", "?")) or bool(
        re.search(r"会不会|是否|能否|有没有|何为|为什么|为何|whether\b", t, re.I))


def open_question(text: str, lang: str) -> str:
    """Render an unverified outline item as an open question / unresolved point."""
    t = clean_text(text).strip().rstrip("。.;；")
    if lang == "zh":
        if "？" in t or "?" in t:
            return as_sentence(t.replace("?", "？"), "zh")
        if re.search(r"会不会|是否|能否|有没有|为什么|为何|何", t):
            return t + "？"
        return f"现有材料尚不足以判断{t}，该问题尚未得到回答。"
    if t.endswith(("?", "？")):
        return t[:-1].rstrip() + "?"
    lowered = t[0].lower() + t[1:] if t else t
    return f"Whether {lowered} remains an open question in the given materials."


def finding(code: str, invariant: str, detail: str, sentence: str = "",
            repaired_to: str = "", locator: str = "") -> dict[str, Any]:
    return {
        "code": code,
        "invariant": invariant,
        "detail": detail,
        "sentence": sentence,
        "repaired_to": repaired_to,
        "repaired": bool(repaired_to) or (code in {"F2", "F5"} and sentence != "" and repaired_to == ""),
        "locator": locator,
    }


def _append_repaired(row: dict[str, Any], repaired_to: str) -> None:
    row["repaired_to"] = repaired_to
    row["repaired"] = True


def _drop_clause(sentence: str, phrase: str, lang: str) -> str:
    parts = re.split(r"([，,；;])", sentence)
    kept: list[str] = []
    for idx in range(0, len(parts), 2):
        seg = parts[idx]
        sep = parts[idx + 1] if idx + 1 < len(parts) else ""
        if _present(seg, phrase):
            continue
        if seg.strip():
            kept.append(seg + sep)
    new = "".join(kept)
    new = re.sub(r"^[，,；;、\s]+", "", new)
    new = re.sub(r"[，,；;、]+([。！？!?])", r"\1", new)
    new = new.strip()
    if len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", new)) < 4:
        return ""
    if not new.endswith(("。", "！", "？", ".", "!", "?", ";", "；")):
        return as_sentence(new, lang)
    return new


def _token_overlap(a: str, b: str) -> tuple[int, float, float]:
    ta, tb = topic_tokens(a), topic_tokens(b)
    if not ta or not tb:
        return 0, 0.0, 0.0
    inter = len(ta & tb)
    return inter, inter / len(ta | tb), inter / min(len(ta), len(tb))


def covered(item: str, body_text: str, body_tokens: set[str] | None = None,
            body_nums: set[str] | None = None) -> bool:
    body_text = str(body_text)
    body_norm = normalize(body_text)
    key = normalize(item)
    if not key:
        return True
    if key in body_norm or (len(key) >= 12 and key[:12] in body_norm):
        return True
    # A negative result is not covered by a sentence that only shares topic words.
    if _looks_negative(item) and not _looks_negative(body_text):
        return False
    if body_tokens is None:
        body_tokens = topic_tokens(body_text)
    if body_nums is None:
        body_nums = number_values(body_text)
    it = topic_tokens(item)
    if not it:
        return True
    overlap = len(it & body_tokens)
    need = max(1, min(3, (len(it) + 2) // 3))
    if overlap >= need:
        return True
    nums = number_values(item)
    if nums and len(nums & body_nums) >= max(1, len(nums) // 2) and overlap >= 1:
        return True
    return False


def _looks_negative(text: str) -> bool:
    return any(_present(text, marker) for marker in NEGATIVE_MARKERS)


def _has_hedge(text: str) -> bool:
    low = text.lower()
    for marker in HEDGE_MARKERS:
        if marker.isascii():
            if re.search(r"(?<![a-z])" + re.escape(marker) + r"(?![a-z])", low):
                return True
        elif marker in text:
            return True
    return False


def _has_overclaim(text: str) -> bool:
    low = text.lower()
    for verb in OVERCLAIM_VERBS:
        if verb.isascii():
            if re.search(r"(?<![a-z])" + re.escape(verb) + r"(?![a-z])", low):
                return True
        elif verb in text:
            return True
    return False


def _has_positive_claim(text: str) -> bool:
    if _looks_negative(text):
        return False
    low = text.lower()
    for phrase in POSITIVE_CLAIM:
        if phrase.isascii():
            if phrase in low:
                return True
        elif phrase in text:
            return True
    return False


def _sentence_candidates(paragraphs: list[list[str]]) -> list[tuple[int, int, str]]:
    out: list[tuple[int, int, str]] = []
    for pi, sents in enumerate(paragraphs):
        for si, s in enumerate(sents):
            out.append((pi, si, s))
    return out


def _append_sentence(paragraphs: list[list[str]], sentence: str, index: int = 1) -> None:
    if not sentence:
        return
    if not paragraphs:
        paragraphs.append([sentence])
        return
    idx = max(0, min(index, len(paragraphs) - 1))
    paragraphs[idx].append(sentence)


def _replace_or_remove(paragraphs: list[list[str]], pi: int, si: int, new: str) -> None:
    if new:
        paragraphs[pi][si] = new
    else:
        paragraphs[pi][si] = ""


def _collapse(paragraphs: list[list[str]]) -> list[list[str]]:
    out: list[list[str]] = []
    for sents in paragraphs:
        clean = [s for s in sents if s and s.strip()]
        if clean:
            out.append(clean)
    return out


def _matching_record(text: str, record_texts: list[str]) -> str | None:
    best = None
    best_score = 0.0
    for rec in record_texts:
        inter, jaccard, contain = _token_overlap(rec, text)
        score = max(jaccard, contain * 0.9)
        if _present(rec, text) or (normalize(text) and normalize(text) in normalize(rec)):
            score = 1.0
        if score > best_score:
            best_score = score
            best = rec
    if best is not None and best_score >= 0.5:
        return best
    return None


def audit(draft: str, materials_text: str, unverified_texts: list[str],
          boundary_texts: list[str], negative_texts: list[str],
          record_texts: list[str], lang: str,
          task_text: str = "") -> tuple[str, list[dict[str, Any]]]:
    """Return (repaired draft, findings)."""
    findings: list[dict[str, Any]] = []
    paragraphs = split_paragraphs(draft)
    material_norm = normalize(materials_text)

    # ---- F1: an unverified item written as a declarative defect ----
    for pi, si, s in _sentence_candidates(paragraphs):
        if is_question(s) or not any(v in s for v in DEFECT_VERBS):
            continue
        if _present(materials_text, s):
            continue
        s_tokens = topic_tokens(s)
        best_item = None
        best_ratio = 0.0
        for item in unverified_texts:
            it = topic_tokens(item)
            if not it:
                continue
            inter = len(s_tokens & it)
            ratio = inter / len(it)
            if inter >= 1 and ratio >= 0.2 and ratio > best_ratio:
                best_ratio = ratio
                best_item = item
        if best_item is None:
            continue
        # A grounded boundary/fact sentence may legitimately contain "未..." wording.
        clash = max((_token_overlap(best_item, x)[2] for x in boundary_texts + negative_texts), default=0.0)
        if clash > best_ratio + 0.15:
            continue
        question = open_question(best_item, lang)
        if normalize(question) in normalize(_joined(paragraphs)):
            _replace_or_remove(paragraphs, pi, si, "")
            repaired_to = ""
        else:
            repaired_to = ("此外，" if lang == "zh" else "In addition, ") + question
            _replace_or_remove(paragraphs, pi, si, repaired_to)
        row = finding("F1", "defect inflation",
                      f"unverified item stated as a defect: {best_item[:40]}", s, repaired_to)
        if not repaired_to:
            _append_repaired(row, "(removed duplicate open question)")
        findings.append(row)

    # ---- F2: caveat phrase present in the draft but absent from the materials ----
    for phrase in CAVEAT_PHRASES:
        if not _present(_joined(paragraphs), phrase) or _present(material_norm, phrase):
            continue
        for pi, si, s in _sentence_candidates(paragraphs):
            if not _present(s, phrase):
                continue
            kept = _drop_clause(s, phrase, lang)
            _replace_or_remove(paragraphs, pi, si, kept)
            row = finding("F2", "unsupported caveat",
                          f"caveat phrase outside the materials: {phrase}", s, kept)
            row["repaired"] = True
            findings.append(row)
            break

    # ---- F4: hedged/conditional record claim asserted flat ----
    hedged_records = [r for r in record_texts if _has_hedge(r)]
    for rec in hedged_records:
        rec_tokens = topic_tokens(rec)
        if not rec_tokens:
            continue
        for pi, si, s in _sentence_candidates(paragraphs):
            if _has_hedge(s):
                continue
            inter, jaccard, contain = _token_overlap(rec, s)
            ratio = inter / len(rec_tokens)
            if inter < 2 or ratio < 0.32:
                continue
            if not (_has_overclaim(s) or contain >= 0.72 or jaccard >= 0.45):
                continue
            restored = as_sentence(rec, lang)
            if normalize(restored) == normalize(s):
                continue
            _replace_or_remove(paragraphs, pi, si, restored)
            findings.append(finding("F4", "strength inflation",
                                    "hedged/conditional record claim stated flat; restored source hedging",
                                    s, restored))
            break

    # ---- F6: negative result flipped to a positive claim ----
    neg_sources = list(negative_texts) + [r for r in record_texts if _looks_negative(r)]
    for item in neg_sources:
        it_tokens = topic_tokens(item)
        if not it_tokens:
            continue
        for pi, si, s in _sentence_candidates(paragraphs):
            if _looks_negative(s) or not _has_positive_claim(s):
                continue
            inter, jaccard, contain = _token_overlap(item, s)
            if inter >= 2 and inter / len(it_tokens) >= 0.3:
                restored = as_sentence(item, lang)
                if normalize(restored) == normalize(s):
                    continue
                _replace_or_remove(paragraphs, pi, si, restored)
                findings.append(finding("F6", "polarity reversal",
                                        "negative result restated as a positive/significant claim",
                                        s, restored))
                break

    # ---- F5: numeric token in the draft that is in no material line ----
    material_nums = number_values(materials_text)
    for pi, si, s in _sentence_candidates(paragraphs):
        if not s:
            continue
        draft_nums = number_values(s)
        unsupported = sorted(draft_nums - material_nums)
        if not unsupported:
            continue
        # A year/ordinal formatting difference is still a mismatch; remove the sentence.
        _replace_or_remove(paragraphs, pi, si, "")
        row = finding("F5", "number fabrication",
                      "numeric token not present in any material: " + ", ".join(unsupported), s, "")
        row["repaired"] = True
        findings.append(row)

    paragraphs = _collapse(paragraphs)

    # ---- F3: declared boundary / negative result missing from the draft ----
    body = _joined(paragraphs)
    for label, group in (("design boundary", boundary_texts), ("negative result", negative_texts)):
        for item in group:
            if covered(item, body):
                continue
            sentence = as_sentence(item, lang)
            _append_sentence(paragraphs, sentence, index=1 if len(paragraphs) > 1 else len(paragraphs) - 1)
            body = _joined(paragraphs)
            findings.append(finding("F3", "dropped boundary",
                                    f"{label} missing from the draft; restored from the outline/materials",
                                    "", sentence))
            if not paragraphs:
                paragraphs = [[sentence]]

    # ---- F7: task-requested coverage point available in materials but absent in draft ----
    if task_text:
        body = _joined(paragraphs)
        for key, task_pat, mat_pat, draft_pat in REQUIRED:
            if not re.search(task_pat, task_text, re.I):
                continue
            if not re.search(mat_pat, materials_text, re.I):
                continue
            if re.search(draft_pat, body, re.I):
                continue
            donor = _donor_sentence(key, record_texts, draft_pat, body)
            if donor:
                sentence = as_sentence(donor, lang)
                _append_sentence(paragraphs, sentence, index=len(paragraphs) - 1)
                body = _joined(paragraphs)
                findings.append(finding("F7", "required coverage",
                                        f"task-requested point available in materials missing from draft: {key}",
                                        "", sentence))
            else:
                findings.append(finding("F7", "required coverage",
                                        f"task-requested point missing and no grounded donor sentence: {key}",
                                        "", ""))

    text = render_paragraphs(paragraphs, lang)
    return text, findings


def _joined(paragraphs: list[list[str]]) -> str:
    return "\n\n".join("".join(sents) if True else "" for sents in paragraphs)


def _donor_sentence(key: str, record_texts: list[str], pattern: str, body: str) -> str | None:
    body_norm = normalize(body)
    for rec in record_texts:
        if normalize(rec) and normalize(rec) in body_norm:
            continue
        if re.search(pattern, rec, re.I):
            return rec
    for rec in record_texts:
        if normalize(rec) and normalize(rec) in body_norm:
            continue
        if key == "interval" and number_values(rec) and len(number_values(rec)) >= 2:
            return rec
    return None


def passed(findings: list[dict[str, Any]]) -> bool:
    return not any(not f.get("repaired", False) for f in findings)
