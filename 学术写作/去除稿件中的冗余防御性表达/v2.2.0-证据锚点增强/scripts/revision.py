#!/usr/bin/env python3
"""Material-grounded revision of a scientific discussion (stdlib only).

Layers, all deterministic:
1. Text analysis: blocks -> sentences -> clauses; parentheses are atomic.
2. Routing: every clause gets a label — protected (fact, necessary_limit,
   negative_result, recommendation) or defensive (set_up_then_deny,
   unfounded_doubt, empty_caveat) from bilingual trigger patterns plus a ground
   test against the research record and editorial text.
3. Bounded edit: defensive clauses/sentences are removed; mixed sentences keep
   their grounded clauses; no new wording is invented; any defensive wording
   that overlaps a number or a scientific boundary is kept verbatim and
   reported as unresolved instead of being cut.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from patterns import (
    EMPTY_CAVEAT_EN,
    EMPTY_CAVEAT_ZH,
    SETUP_DENY_EN,
    SETUP_DENY_ZH,
    UNFOUNDED_EN,
    UNFOUNDED_ZH,
)

# ---------------------------------------------------------------------------
# Numbers and tokens
# ---------------------------------------------------------------------------

NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")


def numerals(text: str) -> List[str]:
    seen: List[str] = []
    for match in NUM_RE.finditer(text or ""):
        token = match.group(0).replace(",", "")
        if token not in seen:
            seen.append(token)
    return seen


STOP_EN = {
    "this", "these", "those", "that", "with", "from", "which", "were", "was",
    "have", "been", "than", "then", "also", "such", "here", "there", "when",
    "into", "each", "both", "does", "did", "not", "but", "and", "for", "the",
    "their", "they", "them", "would", "could", "might", "may", "can", "cannot",
    "about", "over", "under", "between", "among", "within", "after", "before",
    "during", "study", "results", "result", "findings", "finding", "however",
    "therefore", "thus", "although", "though", "while", "whereas", "because",
    "since", "more", "most", "less", "very", "only", "some", "other", "others",
    "present", "reported", "report", "reports", "based", "using", "used", "use",
    "all", "any", "every", "always", "should", "remain", "readers",
}

STOP_ZH = {
    "我们", "本研", "研究", "结果", "因此", "但是", "然而", "同时", "总体",
    "而言", "此外", "这一", "一个", "可能", "可以", "具有", "以及", "进行",
    "通过", "对于", "其中", "的是", "这些", "那些", "并且", "或者", "如果",
    "因为", "所以", "虽然", "尽管", "不过", "显示", "表明", "说明", "作者",
    "本文", "上述", "下列", "如下", "所有", "任何",
}


def content_tokens(text: str) -> Set[str]:
    text = text or ""
    toks: Set[str] = set()
    for num in numerals(text):
        toks.add("#" + num)
    low = text.lower()
    for word in re.findall(r"[a-z][a-z'-]{2,}", low):
        if word.endswith("'s"):
            word = word[:-2]
        if word not in STOP_EN:
            toks.add(word)
    for run in re.findall(r"[\u4e00-\u9fff]+", text):
        if len(run) == 1:
            toks.add(run)
        else:
            for i in range(len(run) - 1):
                bg = run[i:i + 2]
                if bg not in STOP_ZH:
                    toks.add(bg)
    return toks


def overlap_ratio(tokens: Iterable[str], ref_tokens: Set[str]) -> float:
    tokens = list(tokens)
    if not tokens:
        return 0.0
    return len([t for t in tokens if t in ref_tokens]) / len(tokens)


def is_cjk(text: str) -> bool:
    return bool(re.search(r"[\u4e00-\u9fff]", text or ""))


# ---------------------------------------------------------------------------
# Blocks, sentences, clauses
# ---------------------------------------------------------------------------

def parse_blocks(text: str) -> List[Dict[str, str]]:
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    blocks: List[Dict[str, str]] = []
    buf: List[str] = []

    def join_wrapped(lines: List[str]) -> str:
        out = ""
        for line in lines:
            if not out:
                out = line
            elif is_cjk(out[-1:]) or is_cjk(line[:1]):
                out += line
            else:
                out += " " + line
        return out.strip()

    def flush() -> None:
        nonlocal buf
        if buf:
            blocks.append({"type": "paragraph", "text": join_wrapped(buf)})
            buf = []

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            flush()
            continue
        if line.startswith("#"):
            flush()
            blocks.append({"type": "heading", "text": line})
            continue
        buf.append(line)
    flush()
    return blocks


ABBREV = {
    "e.g", "i.e", "vs", "fig", "figs", "no", "dr", "mr", "ms", "mrs", "al",
    "etc", "cf", "resp", "approx", "ca", "eq", "ref", "st", "vol", "pp",
}
CLOSING = "”’\"')]）】》"


def split_sentences(text: str) -> List[str]:
    text = (text or "").strip()
    if not text:
        return []
    sents: List[str] = []
    buf: List[str] = []
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        buf.append(ch)
        if ch in "。！？":
            while i + 1 < n and text[i + 1] in CLOSING:
                i += 1
                buf.append(text[i])
            s = "".join(buf).strip()
            if s:
                sents.append(s)
            buf = []
            i += 1
            while i < n and text[i] in " \t":
                i += 1
            continue
        if ch == ".":
            nxt = text[i + 1] if i + 1 < n else ""
            before = "".join(buf[:-1]).rstrip()
            if nxt.isdigit():
                i += 1
                continue
            last_word_match = re.search(r"([A-Za-z.]+)$", before)
            last_word = last_word_match.group(1).lower() if last_word_match else ""
            if (
                last_word in ABBREV
                or before.lower().endswith("et al")
                or re.search(r"(?:^|\s)[A-Z]\.$", before)
            ):
                i += 1
                continue
            j = i + 1
            while j < n and text[j] in CLOSING:
                j += 1
            if j >= n or text[j].isspace():
                s = "".join(buf).strip()
                if s:
                    sents.append(s)
                buf = []
                i += 1
                while i < n and text[i].isspace():
                    i += 1
                continue
        i += 1
    tail = "".join(buf).strip()
    if tail:
        sents.append(tail)
    return sents


def join_sentences(sentences: List[str]) -> str:
    out = ""
    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue
        if not out:
            out = sent
        elif out[-1:] in "。！？；：":
            out += sent
        elif is_cjk(out[-1:]) and is_cjk(sent[:1]):
            out += sent
        else:
            out += " " + sent
    return out


CLAUSE_LEAD_RE = re.compile(
    r"""
    (?P<lead>
        \s*[;；]\s*
      | ,?\s*\b(?:but|however|yet|so|although|though|while|whereas|because|since|nevertheless|nonetheless|and\s+yet)\b\s*,?\s+
      | \s*,\s+and\s+
      | \s*,\s+which\s+
      | [，；]\s*(?:但是|但|然而|不过|因此|所以|同时|而|虽然|尽管)\s*
      | \s*[，,]\s*(?=鉴于|考虑到|由于|基于|随着|针对)
    )
    """,
    re.IGNORECASE | re.VERBOSE,
)


def _paren_delta(text: str) -> int:
    return (text.count("(") + text.count("（")) - (text.count(")") + text.count("）"))


def split_clauses(sentence: str) -> List[Tuple[str, str]]:
    """Return [(clause_text, lead_before_clause)]; parentheses stay atomic."""
    sentence = (sentence or "").strip()
    if not sentence:
        return []
    pieces: List[Tuple[str, str]] = []
    pos = 0
    lead = ""
    depth = 0
    for match in CLAUSE_LEAD_RE.finditer(sentence):
        span_start, span_end = match.span()
        depth += _paren_delta(sentence[pos:span_start])
        if depth > 0:
            continue
        sep = match.group(0)
        part = sentence[pos:span_start].strip()
        if part:
            pieces.append((part, lead))
        depth += _paren_delta(sep)
        lead = sep
        pos = span_end
    tail = sentence[pos:].strip()
    if tail:
        pieces.append((tail, lead))
    if not pieces:
        pieces = [(sentence, "")]
    return pieces


def split_segments(text: str) -> List[str]:
    """Split at commas/semicolons outside parentheses and numeric separators."""
    parts: List[str] = []
    buf: List[str] = []
    depth = 0
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in "([（{":
            depth += 1
        elif ch in ")]）}":
            depth = max(0, depth - 1)
        if ch in ",，;；" and depth == 0:
            prev = text[i - 1] if i > 0 else ""
            nxt = text[i + 1] if i + 1 < n else ""
            if ch == "," and (prev.isdigit() and nxt.isdigit()):
                buf.append(ch)
                i += 1
                continue
            seg = "".join(buf).strip()
            if seg:
                parts.append(seg)
            buf = []
            i += 1
            while i < n and text[i].isspace():
                i += 1
            continue
        buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts or [text.strip()]


def strip_terminal(text: str) -> str:
    return re.sub(r"[\s,，;；:：\.。!！?？]+$", "", text.strip())


def terminal_of(sentence: str) -> str:
    s = sentence.rstrip()
    for mark in ("。", "！", "？"):
        if s.endswith(mark):
            return mark
    for mark in (".", "!", "?"):
        if s.endswith(mark):
            return mark
    return "。" if is_cjk(s) else "."


DANGLING_EN_RE = re.compile(
    r"^(?:because|although|though|despite|while|whereas|since|given|if|when|"
    r"as|due\s+to|owing\s+to|with|without|for|in|by|after|before|during|"
    r"to|unlike|including|such\s+as)\b",
    re.IGNORECASE,
)
DANGLING_ZH_RE = re.compile(r"^(?:由于|因为|尽管|虽然|鉴于|基于|随着|通过|为了|在|对|对于|作为)")
SUBORDINATOR_EN_RE = re.compile(
    r"^(?:although|though|while|whereas|because|since|if|when|even\s+though)\s+",
    re.IGNORECASE,
)
SUBORDINATOR_ZH_RE = re.compile(r"^(?:虽然|尽管|因为|由于|鉴于|考虑到|即使)")
# Prepositional leads introduce a modifier, not a clause: keeping the modifier
# as a standalone sentence would be a fragment, so such survivors are held.
PREP_LEAD_EN_RE = re.compile(
    r"^(?:despite|given|due\s+to|owing\s+to|unlike|as|with|without|in|by|for|"
    r"after|before|during|through|via|among|across|over|under)\b",
    re.IGNORECASE,
)
PREP_LEAD_ZH_RE = re.compile(r"^(?:随着|通过|为了|在|对|对于|作为|基于|经过)")


LEAD_FILLER_RE = re.compile(
    r"^(?:it\s+should\s+be\s+noted\s+that|it\s+is\s+worth\s+noting\s+that|"
    r"it\s+is\s+important\s+to\s+(?:note|emphasize|stress|highlight|mention)"
    r"(?:,?\s*however,?)?\s+that|it\s+should\s+be\s+(?:emphasized|stressed)\s+that|"
    r"there\s+is\s+no\s+denying\s+that|it\s+cannot\s+be\s+denied\s+that|"
    r"it\s+is\s+undeniable\s+that|there\s+is\s+no\s+doubt\s+that|"
    r"notably|overall|taken\s+together|in\s+summary)\s*[,:]?\s*"
    r"|^(?:需注意的是|值得注意的是|需要注意的是|需要指出的是|总体而言|总体来看|综上所述|"
    r"总而言之|总的来说|需要说明的是|应当指出的是)\s*[，,：:]?\s*",
    re.IGNORECASE,
)


def finish_sentence(text: str, terminal: str = ".") -> str:
    text = re.sub(r"^[\s,，;；:：]+", "", text.strip())
    text = re.sub(
        r"^(?:but|however|yet|so|and|therefore|although|though|nevertheless|nonetheless|which)\s*[,，]?\s*",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"^(?:但是|但|然而|不过|因此|所以|同时|而|虽然|尽管)\s*[,，]?\s*", "", text)
    candidate = LEAD_FILLER_RE.sub("", text, count=1).strip(" ,，:：")
    if candidate and (is_cjk(candidate) or _has_finite_verb(candidate)):
        text = candidate
    text = re.sub(r"^[\s,，;；:：]+", "", text)
    if not text:
        return ""
    if terminal in ".!?" and text[0].isalpha():
        text = text[0].upper() + text[1:]
    text = strip_terminal(text)
    if is_cjk(text) and terminal in ".!?":
        terminal = {".": "。", "!": "！", "?": "？"}[terminal]
    elif not is_cjk(text) and terminal in "。！？":
        terminal = {"。": ".", "！": "!", "？": "?"}[terminal]
    return text + terminal


# A factual clause fused with a trailing/leading caution predicate, e.g.
# "上述改善（18米，95% CI 4–32）应谨慎解读。" or "These results should be interpreted with caution."
DEFENSIVE_TAIL_EN_RE = re.compile(
    r"(?:\s*,?\s*(?:which|and|but)\b)?\s*(?:should|must|ought\s+to|need(?:s)?\s+to|can)\s+"
    r"(?:be\s+)?(?:interpreted|viewed|taken|treated|considered|read|approached|generalized|generalised|extrapolated)"
    r"(?:\s+[a-z-]+){0,4}?\s+(?:with|in)\s+(?:caution|care|reservation|reservations|skepticism|circumspection)"
    r"\s*$",
    re.IGNORECASE,
)
DEFENSIVE_TAIL_HARD_EN_RE = re.compile(
    r"\s*(?:,|;)?\s*(?:which|and|but)?\s*(?:warrants?|requires?|needs?)\s+"
    r"(?:caution|further|additional|external|independent|multi-center|larger|prospective|replication|validation)"
    r"[^.;]*$",
    re.IGNORECASE,
)
DEFENSIVE_TAIL_ZH_RE = re.compile(
    r"[，,]?\s*(?:(?:因此|但|然而|故|所以)\s*)?"
    r"(?:(?:上述|这些|该|此|其|总体)?(?:结果|发现|改善|差异|效应|结论)\s*)?"
    r"(?:仍|还|也)?(?:应|需|需要|应该|必须|宜|不宜|不可)(?:被)?"
    r"(?:谨慎|审慎|慎重)(?:地)?(?:解读|看待|对待|解释|理解|评估|推广|外推|推论)"
    r"[。.!！]*$"
)
DEFENSIVE_LEAD_ZH_RE = re.compile(
    r"^\s*(?:需|应|需要)?(?:谨慎|审慎|慎重)(?:解读|看待|对待|解释|理解|评估|推广|外推)"
    r"\s*[，,]?\s*(?:的是\s*)?"
)
DEFENSIVE_LEAD_EN_RE = re.compile(
    r"^(?:caution\s+(?:is|should\s+be)\s+(?:warranted|needed|exercised|taken)\s*,?\s*"
    r"|it\s+(?:should|must)\s+be\s+noted\s+that\s*,?\s*)",
    re.IGNORECASE,
)


# Explicit predicate/auxiliary check for a shortened clause: a plural noun
# ("slides") or a participle used as an adjective ("the observed precision")
# must not be mistaken for a finite verb.
STRICT_AUX_RE = re.compile(
    r"\b(?:is|are|was|were|be|been|being|has|have|had|do|does|did|can|could|may|might|"
    r"must|will|would|shall|should|found|warrants?|requires?)\b",
    re.IGNORECASE,
)
DET_EN = {
    "the", "a", "an", "this", "that", "these", "those", "its", "our", "their",
    "his", "her", "my", "your", "each", "every", "any", "no", "all", "some",
    "of", "in", "on", "at", "for", "with", "by", "from", "to", "as",
}


def _has_finite_predicate(text: str) -> bool:
    if STRICT_AUX_RE.search(text):
        return True
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", text)
    for idx, word in enumerate(words):
        if re.search(r"[a-z]{3,}ed$", word, re.IGNORECASE):
            prev = words[idx - 1].lower() if idx > 0 else ""
            if prev not in DET_EN:
                return True
    return False


RESULT_NOUN_EN_RE = re.compile(
    r"^(.*\b(?:improvement|reduction|increase|decrease|difference|change|benefit|effect|"
    r"precision|recall|sensitivity|specificity|accuracy|rate|risk|score|gain|outcome|"
    r"decline|rise|drop|association|response)\b[^()]*?)\s*(\([^()]*\d[^()]*\))\s*$",
    re.IGNORECASE,
)
RESULT_NOUN_ZH_RE = re.compile(
    r"^(.+?(?:改善|差异|下降|升高|提高|降低|变化|效应|精确度|准确率|敏感度|特异度|发生率|评分|风险|结果|发现))\s*（(.+)）$"
)


def _complete_result_phrase(body: str) -> str:
    """Give a verbless result noun phrase + statistics a plain copula.

    "The observed improvement (18 m, 95% CI 4 to 32)" -> "The observed improvement was 18 m (95% CI 4 to 32)".
    "上述改善（18米，95% CI 4–32）" -> "上述改善为18米（95% CI 4–32）".
    Only a copula is added; no number or claim is introduced.
    """
    text = body.strip()
    m = RESULT_NOUN_EN_RE.match(text)
    if m and not _has_finite_predicate(m.group(1)):
        inside = m.group(2)[1:-1].strip()
        parts = re.split(r"[,，]", inside, maxsplit=1)
        value = parts[0].strip()
        rest = parts[1].strip() if len(parts) > 1 else ""
        if value:
            return m.group(1).rstrip() + " was " + value + (" (" + rest + ")" if rest else "")
        return body
    m = RESULT_NOUN_ZH_RE.match(text)
    if m:
        head, inside = m.group(1), m.group(2)
        if not re.search(r"\d", inside) or "CI" not in inside:
            return body
        parts = re.split(r"[，,]", inside, maxsplit=1)
        value = parts[0].strip()
        rest = parts[1].strip() if len(parts) > 1 else ""
        if not value:
            return body
        return head + "为" + value + ("（" + rest + "）" if rest else "")
    return body


def strip_defensive_affix(clause: str) -> Tuple[str, bool]:
    """Detach a pure caution predicate fused onto a grounded clause at its edge."""
    core = strip_terminal(clause).strip()
    m = DEFENSIVE_LEAD_ZH_RE.match(core) or DEFENSIVE_LEAD_EN_RE.match(core)
    if m:
        rest = core[m.end():].strip(" ,，;；:：")
        if rest and len(rest) >= 2:
            return rest, True
    for rx in (DEFENSIVE_TAIL_EN_RE, DEFENSIVE_TAIL_HARD_EN_RE, DEFENSIVE_TAIL_ZH_RE):
        m = rx.search(core)
        if m and m.start() > 0:
            rest = core[:m.start()].strip(" ,，;；")
            if rest and len(rest) >= 2:
                return rest, True
    return clause, False


# ---------------------------------------------------------------------------
# Structural trigger patterns
# ---------------------------------------------------------------------------

UNIVERSAL_RE = re.compile(
    r"\b(?:every|all|any|always|universally|in\s+all)\b[^.;]{0,80}\b"
    r"(?:laborator(?:y|ies)|scanner|population|clinical|setting|case|situation|"
    r"dataset|condition|institution|modality|context|patient|cohort|cent(?:er|re)|"
    r"sample|environment|device|platform)s?\b",
    re.IGNORECASE,
)
DENIAL_RE = re.compile(
    r"(?:cannot|can't|can\s+not|unable\s+to|nevertheless\s+cannot|however,?\s+we\s+cannot|"
    r"we\s+cannot|do\s+not\s+claim|not\s+claim)\s+(?:actually\s+)?"
    r"(?:claim|be\s+certain|assert|state|conclude|generaliz(?:e|ed))",
    re.IGNORECASE,
)
UNIVERSAL_ZH_RE = re.compile(
    r"(?:所有|全部|任何|一切|每个|普遍)[^。；，]{0,15}"
    r"(?:人群|情况|情境|临床|场景|机构|条件|环境|设备|实验室|样本|患者|病例)"
)
DENIAL_ZH_RE = re.compile(r"(?:无法|不能|难以|不宜|不应)(?:宣称|断言|声称|认为|断定|推广|外推)")

CAUTION_RE = re.compile(
    r"\b(?:interpret|interpreted|interpretation|take|taken|treat|treated|"
    r"view|viewed|consider|considered|read|reading)\b[^.;]{0,50}"
    r"\b(?:with\s+(?:caution|care|reservation|reservations)|cautiously)\b"
    r"|\b(?:should|must|need\s+to)\s+(?:be\s+)?(?:cautious|careful)\b"
    r"|\bcaution\s+is\s+(?:needed|warranted|required|advised)\b"
    r"|(?:需|应|需要)?(?:谨慎|审慎)(?:解读|看待|对待|解释|理解|外推)",
    re.IGNORECASE,
)

UNFOUNDED_CTX_RE = re.compile(
    r"(?:not\s+measured|not\s+recorded|not\s+reported|not\s+collected|not\s+controlled|"
    r"did\s+not\s+measure|did\s+not\s+record|did\s+not\s+report|did\s+not\s+collect|"
    r"未测量|未报告|未记录|未采集|未纳入|未控制)[^。.;]{0,80}?"
    r"(?:might|could|may|overturn|reverse|undermine|question|skeptic|caution|unstable|"
    r"uncertain|confound|推翻|逆转|影响|存疑|怀疑|谨慎|无法排除|不能排除|难以排除|干扰)",
    re.IGNORECASE,
)
UNFOUNDED_CTX_REV_RE = re.compile(
    r"(?:might|could|may|possibly|potential|潜在|可能|仍可能)[^。.;]{0,80}?"
    r"(?:not\s+measured|not\s+recorded|not\s+reported|not\s+controlled|unmeasured|"
    r"未测量|未报告|未记录|未控制|未纳入|其他因素|未知因素|混杂)",
    re.IGNORECASE,
)

RECOMMENDATION_RE = re.compile(
    r"(?i)\b(?:future\s+(?:work|research|studies|study)\s+(?:could|should|would|may|might|will|can)\b|"
    r"subsequent\s+(?:work|research|studies)\s+(?:could|should|would|may|might|will)\b|"
    r"next\s+step\s+(?:is|would|should|could)\b|we\s+recommend|we\s+suggest|"
    r"(?:could|should|will|might)\s+test|could\s+examine|should\s+examine|"
    r"further\s+(?:work|research)\s+(?:could|should)\b)\b"
    r"|后续工作(?:可以|可|应)|后续研究(?:可以|可|应)|后续可以|未来工作(?:可以|可|应)|未来研究(?:可以|可|应)|"
    r"未来可以|未来可|作者建议|建议未来|建议后续|建议进一步|下一步可|下一步应|可进一步研究|应进一步研究"
)

NEGATIVE_RE = re.compile(
    r"(?i)\b(?:not\s+lower|did\s+not\s+improve|was\s+not\s+associated|were\s+not\s+associated|"
    r"no\s+significant\s+difference|did\s+not\s+differ|not\s+significant|no\s+significant|"
    r"not\s+statistically\s+significant|non[- ]?significant|failed\s+to\s+reach|"
    r"did\s+not\s+reach\s+signific|no\s+improvement|without\s+significant|"
    r"was\s+not\s+different|were\s+not\s+different|not\s+superior|not\s+better|"
    r"no\s+effect|no\s+association|not\s+supported)\b"
    r"|无显著差异|无统计学差异|无统计学意义|未达到显著|未达到统计学显著|"
    r"未显著|未降低|并未降低|并不支持|未见显著|没有显著|未发现显著|未发现差异|"
    r"无显著|不优于|未优于|未提高|未改善|差异无统计学意义"
)

LIMIT_RE = re.compile(
    r"(?i)\b(?:limitation|limitations|limited\s+by|single[- ]cent(?:er|re)|single[- ]site|"
    r"single\s+institution|non[- ]?randomi[sz]ed|not\s+randomi[sz]ed|"
    r"without\s+randomi[sz]ation|observational|retrospective|cross[- ]sectional|"
    r"follow[- ]?up|unblinded|not\s+blinded|consecutive\s+series|"
    r"small\s+sample|not\s+powered|underpowered|cannot\s+establish\s+causal|"
    r"cannot\s+infer\s+caus|does\s+not\s+establish\s+causal|cannot\s+show\s+caus|"
    r"causal\s+inference\s+(?:is|was)\s+not|no\s+causal\s+claim|"
    r"association[^.]{0,30}not\s+causation|exploratory|pilot\s+study|single[- ]arm)\b"
    r"|局限|限制|单中心|单机构|非随机|未随机|未设盲|观察性|回顾性|横断面|随访|"
    r"样本量(?:较)?小|样本量有限|不能(?:证明|确立|推断|判断)因果|无法(?:证明|确立|推断|判断)因果|"
    r"仅为相关性|仅提示相关|不宜作因果|不能作因果|探索性|单臂"
)


UNMEASURED_FACTOR_RE = re.compile(
    r"(?i)\b(?:unmeasured|unrecorded|unreported|uncontrolled|unobserved|unknown\s+factors?|"
    r"residual\s+confound\w*|other\s+factors?)\b"
    r"|未测量|未记录|未报告|未控制|未观测|未知因素|其他因素|残余混杂"
)


LIMIT_SPECIFIC_RE = re.compile(
    r"(?i)\b(?:single[- ]cent(?:er|re)|single[- ]site|single\s+institution|non[- ]?randomi[sz]ed|"
    r"not\s+randomi[sz]ed|without\s+randomi[sz]ation|observational|retrospective|cross[- ]sectional|"
    r"follow[- ]?up|unblinded|not\s+blinded|small\s+sample|not\s+powered|underpowered|"
    r"exploratory|pilot\s+study|single[- ]arm|cannot\s+(?:establish|infer|show)\s+caus|"
    r"causal\s+inference\s+(?:is|was)\s+not)\b"
    r"|单中心|单机构|非随机|未随机|未设盲|观察性|回顾性|横断面|随访|样本量(?:较)?小|样本量有限|"
    r"探索性|单臂|不能(?:证明|确立|推断|判断)因果|无法(?:证明|确立|推断|判断)因果|仅为相关性|不宜作因果"
)


def _any_phrase(text: str, phrases: Iterable[str]) -> bool:
    low = text.lower()
    return any(p in low for p in phrases)


def sentence_is_setup_deny(sentence: str) -> bool:
    if _any_phrase(sentence, SETUP_DENY_EN) or _any_phrase(sentence, SETUP_DENY_ZH):
        return True
    if UNIVERSAL_RE.search(sentence) and DENIAL_RE.search(sentence):
        return True
    if UNIVERSAL_ZH_RE.search(sentence) and DENIAL_ZH_RE.search(sentence):
        return True
    return False


def clause_defensive_type(clause: str, sentence_setup_deny: bool) -> Optional[str]:
    low = clause.lower()
    setup_hit = (
        _any_phrase(clause, SETUP_DENY_EN)
        or _any_phrase(clause, SETUP_DENY_ZH)
        or (UNIVERSAL_RE.search(clause) and DENIAL_RE.search(clause))
        or (UNIVERSAL_ZH_RE.search(clause) and DENIAL_ZH_RE.search(clause))
    )
    if setup_hit:
        return "set_up_then_deny"
    if sentence_setup_deny and (
        UNIVERSAL_RE.search(low) or DENIAL_RE.search(low)
        or UNIVERSAL_ZH_RE.search(clause) or DENIAL_ZH_RE.search(clause)
        or _any_phrase(clause, SETUP_DENY_EN) or _any_phrase(clause, SETUP_DENY_ZH)
    ):
        return "set_up_then_deny"
    if (
        _any_phrase(clause, UNFOUNDED_EN)
        or _any_phrase(clause, UNFOUNDED_ZH)
        or UNFOUNDED_CTX_RE.search(clause)
        or UNFOUNDED_CTX_REV_RE.search(clause)
    ):
        return "unfounded_doubt"
    if (
        _any_phrase(clause, EMPTY_CAVEAT_EN)
        or _any_phrase(clause, EMPTY_CAVEAT_ZH)
        or CAUTION_RE.search(clause)
    ):
        return "empty_caveat"
    return None


def clause_signals(clause: str) -> List[str]:
    signals: List[str] = []
    if RECOMMENDATION_RE.search(clause):
        signals.append("recommendation")
    if NEGATIVE_RE.search(clause):
        signals.append("negative_result")
    if LIMIT_RE.search(clause):
        signals.append("necessary_limit")
    return signals


def is_defensive_text(text: str, setup_deny: bool = False) -> bool:
    if not text:
        return False
    if sentence_is_setup_deny(text):
        return True
    if setup_deny and (
        UNIVERSAL_RE.search(text) or DENIAL_RE.search(text)
        or UNIVERSAL_ZH_RE.search(text) or DENIAL_ZH_RE.search(text)
    ):
        return True
    if (
        _any_phrase(text, UNFOUNDED_EN) or _any_phrase(text, UNFOUNDED_ZH)
        or UNFOUNDED_CTX_RE.search(text) or UNFOUNDED_CTX_REV_RE.search(text)
    ):
        return True
    if (
        _any_phrase(text, EMPTY_CAVEAT_EN)
        or _any_phrase(text, EMPTY_CAVEAT_ZH)
        or CAUTION_RE.search(text)
    ):
        return True
    return False


# ---------------------------------------------------------------------------
# Clause and sentence analysis
# ---------------------------------------------------------------------------

def _make_info(
    clause: str,
    lead: str,
    source_clause: str,
    ref_tokens: Set[str],
    record_tokens: Set[str],
    has_record: bool,
    setup_deny: bool,
) -> Dict[str, Any]:
    dtype = clause_defensive_type(clause, setup_deny)
    signals = clause_signals(clause)
    held = False
    # "存在一定局限性 / 仍有局限" is generic caveat wording, not a specific design
    # limit: only specific limits (single-center, non-randomized, follow-up, ...)
    # outrank a defensive trigger in the same clause.
    if dtype == "empty_caveat" and signals == ["necessary_limit"] and not LIMIT_SPECIFIC_RE.search(clause):
        signals = []
    # A sentence naming a concrete design limit plus "may limit generalizability"
    # states the limit itself: a necessary boundary. Doubt about an unmeasured,
    # unreported factor still loses even when a real limit is named nearby.
    if dtype == "unfounded_doubt" and LIMIT_SPECIFIC_RE.search(clause):
        dtype = None
        held = True
    # A reported limit / negative result / recommendation wins over generic
    # hedge wording in the same clause: keep the scientific boundary verbatim.
    if dtype in ("unfounded_doubt", "empty_caveat") and signals == ["negative_result"]:
        body, removed_affix = strip_defensive_affix(clause)
        if removed_affix and body and NEGATIVE_RE.search(body):
            dtype = None
            held = False
        else:
            dtype = None
            held = True
    elif dtype in ("unfounded_doubt", "empty_caveat") and signals:
        dtype = None
        held = True
    nums = numerals(clause)
    toks = content_tokens(clause)
    ground = overlap_ratio(toks, ref_tokens) if ref_tokens else 1.0
    nums_grounded = all(("#" + n) in record_tokens for n in nums) if (has_record and nums) else True
    protected = dtype is None and (bool(signals) or (bool(nums) and nums_grounded) or ground >= 0.45)
    return {
        "clause": clause,
        "lead": lead,
        "source_clause": source_clause,
        "defensive_type": dtype,
        "signals": signals,
        "numbers": nums,
        "numbers_grounded": nums_grounded,
        "ground": round(ground, 3),
        "protected": protected,
        "held": held,
    }


def _expand_clause(
    ci: Dict[str, Any],
    fallback_dtype: Optional[str],
    setup_deny: bool,
    ref_tokens: Set[str],
    record_tokens: Set[str],
    has_record: bool,
) -> Optional[List[Dict[str, Any]]]:
    """Split a clause at top-level commas when a defensive segment can be isolated.

    Returns None when the clause cannot be safely split (no comma, or a
    defensive segment still carries a number/boundary).
    """
    subs = split_segments(ci["clause"])
    if len(subs) <= 1:
        body, removed_affix = strip_defensive_affix(ci["clause"])
        if not removed_affix or not body:
            return None
        if not (ci["numbers"] or ci["signals"] or ci["defensive_type"] in ("unfounded_doubt", "empty_caveat")):
            return None
        stripped_body = re.sub(r"\([^()]*\)|（[^（）]*）", " ", body)
        if not is_cjk(body) and not _has_finite_predicate(stripped_body):
            completed_body = _complete_result_phrase(body)
            if completed_body == body or not _has_finite_predicate(
                re.sub(r"\([^()]*\)|（[^（）]*）", " ", completed_body)
            ):
                return None
            body = completed_body
        elif is_cjk(body) and not _has_finite_predicate(body):
            completed_body = _complete_result_phrase(body)
            if completed_body == body:
                return None
            body = completed_body
        kept = _make_info(body, ci["lead"], ci["clause"], ref_tokens, record_tokens, has_record, setup_deny)
        kept["defensive_type"] = None
        kept["held"] = False
        gone = {k: v for k, v in ci.items()}
        gone.update({"clause": "", "numbers": [], "signals": [], "held": False,
                     "defensive_type": fallback_dtype or "empty_caveat"})
        return [kept, gone]
    expanded: List[Dict[str, Any]] = []
    for idx, sub in enumerate(subs):
        sub_lead = ci["lead"] if idx == 0 else (", " if not is_cjk(sub) else "，")
        info = _make_info(sub, sub_lead, ci["clause"], ref_tokens, record_tokens, has_record, setup_deny)
        if info["defensive_type"] is None and fallback_dtype and is_defensive_text(sub, setup_deny):
            info["defensive_type"] = fallback_dtype
        if info["defensive_type"] and (info["numbers"] or info["signals"]):
            return None
        expanded.append(info)
    if not any(i["defensive_type"] for i in expanded):
        return None
    if not any(i["defensive_type"] is None for i in expanded):
        return None
    return expanded


def _detect_sentence_dtype(sentence: str, setup_deny: bool) -> Optional[str]:
    if setup_deny:
        return "set_up_then_deny"
    if (
        _any_phrase(sentence, UNFOUNDED_EN) or _any_phrase(sentence, UNFOUNDED_ZH)
        or UNFOUNDED_CTX_RE.search(sentence) or UNFOUNDED_CTX_REV_RE.search(sentence)
    ):
        return "unfounded_doubt"
    if (
        _any_phrase(sentence, EMPTY_CAVEAT_EN)
        or _any_phrase(sentence, EMPTY_CAVEAT_ZH)
        or CAUTION_RE.search(sentence)
    ):
        return "empty_caveat"
    return None


def _rebuild(infos: List[Dict[str, Any]], kept_idx: List[int], terminal: str) -> str:
    rebuilt = ""
    for pos, i in enumerate(kept_idx):
        ci = infos[i]
        if pos == 0:
            rebuilt = ci["clause"]
            continue
        if i == kept_idx[pos - 1] + 1:
            lead = ci["lead"].strip()
            if re.match(r"^[,，]\s*which\b", lead, re.IGNORECASE):
                rebuilt += ", which " + ci["clause"]
            elif lead[:1] in (";", "；"):
                rebuilt += ("；" if is_cjk(rebuilt[-1:]) else "; ") + ci["clause"]
            elif lead[:1] in (",", "，"):
                rebuilt += (", " if not is_cjk(rebuilt[-1:]) else "，") + ci["clause"]
            elif lead:
                rebuilt += " " + lead.strip() + " " + ci["clause"]
            else:
                rebuilt += (" " if not is_cjk(rebuilt[-1:]) else "") + ci["clause"]
        else:
            rebuilt += ("；" if is_cjk(rebuilt[-1:]) else "; ") + ci["clause"]
    return finish_sentence(rebuilt, terminal)


def _strip_subordinator(text: str) -> Tuple[str, bool]:
    """Drop a leading subordinating conjunction from a single-clause survivor."""
    text = text.strip()
    m = SUBORDINATOR_EN_RE.match(text)
    if m:
        rest = text[m.end():].strip()
        return rest, bool(rest)
    m = SUBORDINATOR_ZH_RE.match(text)
    if m:
        rest = text[m.end():].strip("，, ")
        return rest, bool(rest)
    return text, False


FINITE_EN_RE = re.compile(
    r"\b(?:is|are|was|were|be|been|has|have|had|do|does|did|can|could|may|might|"
    r"must|will|would|shall|should|suggest(?:s|ed)?|indicat(?:e|ed|es)|impl(?:y|ies|ied)|"
    r"demonstrat(?:e|ed|es)|support(?:s|ed)?|confirm(?:s|ed)?|reveal(?:s|ed)?|"
    r"show(?:s|ed)?|reach(?:es|ed)?|improv(?:e|ed|es)|achiev(?:e|ed|es)|"
    r"remain(?:ed|s)?|contain(?:s|ed)?|reduc(?:e|ed|es)|increas(?:e|ed|es)|"
    r"decreas(?:e|ed|es)|report(?:s|ed)?|us(?:e|ed|es)|compar(?:e|ed|es)|"
    r"include(?:s|d)?|observ(?:e|ed|es)|found|use|uses|used|explain(?:s|ed)?|"
    r"contribut(?:e|ed|es)|associat(?:e|ed|es)|correlat(?:e|ed|es)|warrant(?:s|ed)?|"
    r"extend(?:s|ed)?|generaliz(?:e|ed|es)|generaliz(?:e|ed|es)|apply|applies|applied)\b"
    r"|[a-z]{3,}ed\b|[a-z]{4,}s\b",
    re.IGNORECASE,
)


def _has_finite_verb(text: str) -> bool:
    """Cheap English clause check: reject a verbless fragment after stripping."""
    return bool(FINITE_EN_RE.search(text))


def _looks_like_fragment(text: str) -> bool:
    """True when a surviving clause would read as a fragment on its own."""
    core = strip_terminal(text).strip()
    if not core:
        return True
    if is_cjk(core):
        return bool(DANGLING_ZH_RE.match(core) or PREP_LEAD_ZH_RE.match(core))
    if PREP_LEAD_EN_RE.match(core) or DANGLING_EN_RE.match(core):
        return True
    return not _has_finite_verb(core)


FILLER_CLAUSE_RE = re.compile(
    r"^(?:it\s+(?:is|should\s+be|must\s+be|is\s+important\s+to\s+note\s+that)\s*"
    r"(?:important|worth|necessary|notable|noteworthy|critical|essential|useful)?\s*(?:to\s+)?"
    r"(?:note|mention|emphasize|stress|highlight|add|remember|acknowledge|recognize|bear\s+in\s+mind)"
    r"|it\s+(?:should|must)\s+be\s+(?:noted|mentioned|emphasized|stressed|highlighted|acknowledged)"
    r"|there\s+is\s+no\s+denying|it\s+cannot\s+be\s+denied|it\s+is\s+undeniable)"
    r"(?:\s+that)?$"
    r"|^(?:需注意的是|值得注意的是|需要注意的是|需要指出的是|需要说明的是|应当指出的是|"
    r"总体而言|总体来看|综上所述|总而言之|总的来说|需强调|需要强调的是)$",
    re.IGNORECASE,
)

SALVAGE_EN_RE = re.compile(
    r"^(?:despite|given|because\s+of|due\s+to|owing\s+to|in\s+light\s+of|considering|with)\s+(.+)$",
    re.IGNORECASE,
)
SALVAGE_ZH_RE = re.compile(r"^(?:在|鉴于|由于|考虑到|基于)(?:本研究|本试验|本观察)?(.+?)(?:下|中|内|期间|的基础上|的情况下)?$")


def _is_filler_clause(text: str) -> bool:
    return bool(FILLER_CLAUSE_RE.match(strip_terminal(text).strip()))


SALVAGE_ZH_OK_RE = re.compile(
    r"设计|随访|样本|中心|队列|观察|回顾|横断面|非随机|盲法|未设盲|单臂|探索性|人群|患者|机构|场景|环境|设备|时间|周期|阶段|年龄"
)


def _salvage_modifier(text: str, ref_tokens: Optional[Set[str]] = None) -> str:
    """Promote a lone modifier into a minimal neutral factual sentence.

    "Despite promising results across 240 slides" -> "The study reported promising results across 240 slides."
    "Given the single-center design" -> "The study had a single-center design."
    "在单中心设计下" -> "本研究为单中心设计。"
    Only the words already in the modifier are used; no new fact or number is added.
    """
    core = strip_terminal(text).strip()
    if not core:
        return ""
    def grounded(body_text: str) -> bool:
        if not ref_tokens:
            return False
        toks = content_tokens(body_text)
        return bool(toks) and overlap_ratio(toks, ref_tokens) >= 0.6

    if is_cjk(core):
        m = SALVAGE_ZH_RE.match(core)
        if not m:
            return ""
        body = m.group(1).strip("，, ")
        if not body or not SALVAGE_ZH_OK_RE.search(body) or not grounded(body):
            return ""
        if body.startswith(("本研究", "本试验", "本观察")):
            return body + "。"
        if body.endswith(("中", "内", "期间")):
            return "本研究于" + body + "开展。"
        return "本研究为" + body + "。"
    m = SALVAGE_EN_RE.match(core)
    if not m:
        return ""
    body = m.group(1).strip(" ,")
    body = re.sub(r"\s+of\s+(?:this|the\s+present|the\s+current)\s+(?:study|trial|analysis|cohort)$", "", body, flags=re.IGNORECASE)
    if not body or not grounded(body):
        return ""
    lead = core.split()[0].lower()
    if lead == "despite":
        return "The study reported " + body + "."
    nature = re.match(r"^(?:an?\s+)?(exploratory|retrospective|observational|prospective|pilot|preliminary)\s+nature$", body, re.IGNORECASE)
    if nature:
        return "The study was " + nature.group(1).lower() + "."
    body = re.sub(r"^(?:a|an|the)\s+", "", body, flags=re.IGNORECASE)
    body = re.sub(r"^its\s+", "", body, flags=re.IGNORECASE)
    article = "an" if body[:1].lower() in "aeiou" else "a"
    return "The study had " + article + " " + body + "."


def _unique_sources(infos: List[Dict[str, Any]]) -> List[str]:
    seen: List[str] = []
    for ci in infos:
        src = ci.get("source_clause") or ci.get("clause", "")
        if src and src not in seen:
            seen.append(src)
    return seen


def analyze_sentence(
    sentence: str,
    record_tokens: Set[str],
    editorial_tokens: Set[str],
    has_record: bool,
) -> Dict[str, Any]:
    setup_deny = sentence_is_setup_deny(sentence)
    ref_tokens = record_tokens | editorial_tokens

    # "cannot help but wonder" is one idiom, not a contrast with "but".
    guard = sentence.replace("cannot help but", "cannot help ~but~").replace(
        "could not help but", "could not help ~but~"
    )
    # "since <date/number>" and "because of" are prepositions, not clause leads.
    guard = re.sub(r"\bsince\s+(?=\d)", "since~num~ ", guard, flags=re.IGNORECASE)
    guard = re.sub(r"\bbecause\s+of\b", "because ~of~", guard, flags=re.IGNORECASE)
    raw = split_clauses(guard)
    raw = [
        (c.replace("~but~", "but").replace("~num~", "").replace("~of~", "of"),
         lead.replace("~but~", "but").replace("~num~", "").replace("~of~", "of"))
        for c, lead in raw
    ]
    infos: List[Dict[str, Any]] = [
        _make_info(text, lead, text, ref_tokens, record_tokens, has_record, setup_deny)
        for text, lead in raw
    ]

    # Sentence-level trigger that did not land on any clause: attach it to the
    # clause holding the trigger (or the first clause) and try comma isolation.
    if not any(ci["defensive_type"] for ci in infos):
        sent_dtype = _detect_sentence_dtype(sentence, setup_deny)
        if sent_dtype:
            target = 0
            for idx, ci in enumerate(infos):
                if is_defensive_text(ci["clause"], setup_deny):
                    target = idx
                    break
            expanded = _expand_clause(
                infos[target], sent_dtype, setup_deny, ref_tokens, record_tokens, has_record
            )
            if expanded is None:
                ci = infos[target]
                if ci["signals"] or ci["numbers"]:
                    ci["held"] = True
                    ci["defensive_type"] = None
                else:
                    ci["defensive_type"] = sent_dtype
            else:
                infos = infos[:target] + expanded + infos[target + 1:]

    # Expand defensive clauses that carry numbers so protected numbers are not cut.
    expanded_infos: List[Dict[str, Any]] = []
    for ci in infos:
        if ci["defensive_type"] and ci["numbers"]:
            expanded = _expand_clause(
                ci, ci["defensive_type"], setup_deny, ref_tokens, record_tokens, has_record
            )
            if expanded is None:
                ci["held"] = True
                ci["defensive_type"] = None
            else:
                expanded_infos.extend(expanded)
                continue
        expanded_infos.append(ci)
    infos = expanded_infos

    defensive = [ci for ci in infos if ci["defensive_type"]]
    protected = [ci for ci in infos if ci["protected"] and not ci["defensive_type"]]

    row: Dict[str, Any] = {
        "sentence": sentence,
        "clauses": [ci["clause"] for ci in infos],
        "clause_labels": [
            {
                "clause": ci["clause"],
                "defensive_type": ci["defensive_type"],
                "signals": ci["signals"],
                "protected": ci["protected"],
                "held": ci["held"],
                "ground": ci["ground"],
                "numbers": ci["numbers"],
            }
            for ci in infos
        ],
        "action": "keep",
        "edited_sentence": sentence,
        "removed_clauses": [],
        "disposition": "unclassified",
        "basis": "",
        "protected_span": sentence,
        "numbers": numerals(sentence),
    }

    all_nums_grounded = (
        all(("#" + n) in record_tokens for n in row["numbers"])
        if (has_record and row["numbers"]) else True
    )
    sentence_ground = overlap_ratio(content_tokens(sentence), ref_tokens) if ref_tokens else 1.0

    # ---- No defensive clause: protected factual content -------------------
    if not defensive:
        if any(ci["held"] for ci in infos):
            row["disposition"] = "unresolved_defensive"
            row["basis"] = "defensive wording overlaps a grounded number or boundary; kept verbatim"
            return row
        if RECOMMENDATION_RE.search(sentence):
            row["disposition"] = "recommendation"
            row["basis"] = "author-stated next step"
        elif NEGATIVE_RE.search(sentence):
            row["disposition"] = "negative_result"
            row["basis"] = "negative finding present in the material"
        elif LIMIT_RE.search(sentence) and (
            not has_record or sentence_ground >= 0.3 or all_nums_grounded
        ):
            row["disposition"] = "necessary_limit"
            row["basis"] = "reported design limit or boundary"
        elif (row["numbers"] and all_nums_grounded) or sentence_ground >= 0.5:
            row["disposition"] = "fact"
            row["basis"] = "reported result or material fact"
        else:
            row["disposition"] = "unclassified"
            row["basis"] = "no defensive trigger; kept conservatively"
        return row

    # ---- Mixed sentence: keep non-defensive clauses, drop defensive ones ----
    if any(not ci["defensive_type"] for ci in infos):
        held = [ci for ci in infos if ci["held"]]
        if held:
            row["disposition"] = "unresolved_defensive"
            row["basis"] = "defensive clause still carries numbers or a boundary; kept verbatim"
            return row
        kept_idx = [i for i, ci in enumerate(infos) if not ci["defensive_type"]]
        terminal = terminal_of(sentence)
        # A leftover pure filler clause ("It is important to note") is not a fact.
        kept_idx = [i for i in kept_idx if not _is_filler_clause(infos[i]["clause"])]
        if not kept_idx:
            if any(ci["signals"] or ci["held"] for ci in defensive):
                row["disposition"] = "unresolved_defensive"
                row["basis"] = "defensive wording sits with a limit; kept verbatim"
                return row
            row["action"] = "remove"
            row["edited_sentence"] = ""
            row["removed_clauses"] = [row["sentence"]]
            row["disposition"] = defensive[0]["defensive_type"] or "empty_caveat"
            row["basis"] = "sentence is defensive wording plus filler; removed"
            row["protected_span"] = ""
            return row
        first_idx = kept_idx[0]
        first_lead = infos[first_idx]["lead"].strip()
        if first_idx > 0 and (
            re.search(r"\bwhich\b", first_lead, re.IGNORECASE)
            or first_lead.lower().startswith("and")
        ):
            row["disposition"] = "unresolved_defensive"
            row["basis"] = "dropping the leading clause would leave an incomplete sentence; kept verbatim"
            return row
        rebuilt = _rebuild(infos, kept_idx, terminal)
        edited_core = strip_terminal(rebuilt)
        if not re.search(r"[;；,，]", edited_core):
            stripped, did_strip = _strip_subordinator(edited_core)
            if did_strip and stripped:
                rebuilt = finish_sentence(stripped, terminal)
                edited_core = strip_terminal(rebuilt)
        if _looks_like_fragment(edited_core):
            salvaged = _salvage_modifier(edited_core, record_tokens if has_record else ref_tokens)
            if salvaged and not _looks_like_fragment(salvaged):
                rebuilt = finish_sentence(strip_terminal(salvaged), terminal)
                edited_core = strip_terminal(rebuilt)
        if _looks_like_fragment(edited_core):
            row["disposition"] = "unresolved_defensive"
            row["basis"] = "remaining clause is a fragment; kept verbatim"
            return row
        collected_nums = numerals(rebuilt)
        lost_numbers = [
            n for ci in infos if not ci["defensive_type"] for n in ci["numbers"]
            if n not in collected_nums
        ]
        if rebuilt and not lost_numbers and not is_defensive_text(rebuilt, setup_deny):
            row["action"] = "remove_clause"
            row["edited_sentence"] = rebuilt
            row["removed_clauses"] = _unique_sources(defensive)
            row["disposition"] = "mixed_defensive"
            row["basis"] = "removed %s clause; kept grounded clause" % defensive[0]["defensive_type"]
            row["protected_span"] = rebuilt
            return row
        row["disposition"] = "unresolved_defensive"
        row["basis"] = "defensive wording overlaps a grounded clause; kept verbatim"
        return row

    # ---- Every clause is defensive: remove the sentence --------------------
    if any(ci["signals"] or ci["held"] for ci in defensive):
        row["disposition"] = "unresolved_defensive"
        row["basis"] = "defensive wording sits with a limit/negative/recommendation; kept verbatim"
        return row
    # A defensive sentence that opens with a grounded design modifier
    # ("Given the single-center design, ... caution.") keeps that modifier as a
    # neutral standalone sentence instead of losing the reported design fact.
    segs = split_segments(sentence)
    if len(segs) >= 2 and SALVAGE_EN_RE.match(strip_terminal(segs[0]).strip()) or (
        len(segs) >= 2 and is_cjk(segs[0]) and SALVAGE_ZH_RE.match(strip_terminal(segs[0]).strip())
    ):
        salvaged = _salvage_modifier(segs[0], record_tokens if has_record else ref_tokens)
        if salvaged and not _looks_like_fragment(salvaged):
            row["action"] = "remove_clause"
            row["edited_sentence"] = finish_sentence(strip_terminal(salvaged), terminal_of(sentence))
            row["removed_clauses"] = [row["sentence"]]
            row["disposition"] = "mixed_defensive"
            row["basis"] = "kept grounded design modifier; removed %s tail" % defensive[0]["defensive_type"]
            row["protected_span"] = row["edited_sentence"]
            return row
    row["action"] = "remove"
    row["edited_sentence"] = ""
    row["removed_clauses"] = [row["sentence"]]
    dominant = defensive[0]["defensive_type"]
    row["disposition"] = dominant
    row["basis"] = {
        "set_up_then_deny": "over-broad universal claim set up and then denied",
        "unfounded_doubt": "doubt about a factor the materials do not report as a limitation",
        "empty_caveat": "generic caution/further-research boilerplate with no material basis",
    }.get(dominant, "redundant defensive wording")
    row["protected_span"] = ""
    return row


# ---------------------------------------------------------------------------
# Whole-document revision
# ---------------------------------------------------------------------------

DANGLING_CONNECTIVE_RE = re.compile(
    r"^(?:However|Nevertheless|Nonetheless|Therefore|Thus|Hence|Moreover|Furthermore|"
    r"In\s+contrast|By\s+contrast|Consequently|Still|Yet)\s*,\s*"
    r"|^(?:然而|但是|但|因此|所以|此外|同时|另外|相比之下)\s*[，,]\s*",
)


def _heal_transition(sentence: str) -> str:
    """Drop a sentence-initial connective whose antecedent sentence was removed."""
    healed = DANGLING_CONNECTIVE_RE.sub("", sentence.strip(), count=1)
    if not healed:
        return sentence
    if healed[0].isalpha():
        healed = healed[0].upper() + healed[1:]
    return healed


def revise_text(
    text: str,
    record_text: str,
    editorial_text: str,
    has_record: bool,
) -> Tuple[str, List[Dict[str, Any]], List[str]]:
    record_tokens = content_tokens(record_text) if has_record else set()
    editorial_tokens = content_tokens(editorial_text)
    blocks = parse_blocks(text)
    ledger: List[Dict[str, Any]] = []
    unresolved: List[str] = []
    out_blocks: List[str] = []
    sent_index = 0

    for block in blocks:
        if block["type"] == "heading":
            out_blocks.append(block["text"])
            continue
        kept: List[str] = []
        prev_removed = False
        for sent in split_sentences(block["text"]):
            sent_index += 1
            row = analyze_sentence(sent, record_tokens, editorial_tokens, has_record)
            row["index"] = sent_index
            ledger.append(row)
            if row["action"] == "keep":
                kept_sent = _heal_transition(sent) if prev_removed else sent
                if kept_sent != sent:
                    row["edited_sentence"] = kept_sent
                    row["transition_healed"] = True
                kept.append(kept_sent)
                if row["disposition"] == "unresolved_defensive":
                    unresolved.append(
                        "sentence %d kept verbatim: %s" % (sent_index, row["basis"])
                    )
            elif row["action"] == "remove_clause":
                kept.append(row["edited_sentence"])
            prev_removed = row["action"] == "remove"
        if kept:
            # Salvaging a boundary from a removed caveat drops the sentence's
            # "In ..." casing; normalize a lowercase leading article only.
            fixed: List[str] = []
            for sent in kept:
                if sent.startswith(("本研究", "The study")):
                    sent = sent[0].upper() + sent[1:]
                fixed.append(sent)
            out_blocks.append(join_sentences(fixed))
    revised = "\n\n".join(out_blocks).strip()
    if revised:
        revised += "\n"
    return revised, ledger, unresolved


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------

def protected_spans(ledger: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    spans: List[Dict[str, Any]] = []
    for row in ledger:
        if row.get("action") == "remove_clause":
            span = (row.get("protected_span") or row.get("edited_sentence") or "").strip()
            if span:
                spans.append({"row": row, "span": span})
            continue
        if row.get("action") != "keep":
            continue
        if row.get("disposition") in (
            "fact", "necessary_limit", "negative_result", "recommendation",
            "unclassified", "unresolved_defensive",
        ):
            span = (row.get("protected_span") or row.get("sentence") or "").strip()
            if span:
                spans.append({"row": row, "span": span})
    return spans


def span_survives(span: str, candidate_text: str) -> bool:
    cand_nums = set(numerals(candidate_text))
    for n in numerals(span):
        if n not in cand_nums:
            return False
    toks = content_tokens(span)
    if not toks:
        return span.strip() in candidate_text
    ratio = overlap_ratio(toks, content_tokens(candidate_text))
    return ratio >= (0.25 if numerals(span) else 0.45)


def fabricated_numbers(candidate_text: str, original_text: str, record_text: str) -> List[str]:
    allowed = set(numerals(original_text)) | set(numerals(record_text))
    return [n for n in numerals(candidate_text) if n not in allowed]


def verify_revision(
    revised_text: str,
    ledger: List[Dict[str, Any]],
    original_text: str,
    record_text: str,
) -> List[str]:
    issues: List[str] = []
    for entry in protected_spans(ledger):
        if not span_survives(entry["span"], revised_text):
            issues.append(
                "protected span missing (sentence %s, %s)"
                % (entry["row"].get("index"), entry["row"].get("disposition"))
            )
    for num in fabricated_numbers(revised_text, original_text, record_text):
        issues.append("numeric token not present in source materials: %s" % num)
    return issues


# ---------------------------------------------------------------------------
# Evidence and change records
# ---------------------------------------------------------------------------

def material_lines(text: str) -> List[str]:
    lines: List[str] = []
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        line = re.sub(r"^[-*+]\s+", "", line)
        if line.startswith("|") and set(line) <= set("|-: "):
            continue
        lines.append(line)
    return lines


def build_evidence(
    revised_text: str,
    record_text: str,
    record_id: str,
    original_text: str,
    original_id: str,
) -> List[Dict[str, str]]:
    evidence: List[Dict[str, str]] = []
    seen: Set[str] = set()
    record_lines = material_lines(record_text)
    original_lines = material_lines(original_text)
    for block in parse_blocks(revised_text):
        if block["type"] != "paragraph":
            continue
        for sent in split_sentences(block["text"]):
            claim = sent.strip()
            if not claim or claim in seen:
                continue
            toks = content_tokens(claim)
            nums = numerals(claim)
            if not toks and not nums:
                continue
            material_id = ""
            best_record = 0.0
            for line in record_lines:
                line_tokens = content_tokens(line)
                if nums and not all(("#" + n) in line_tokens for n in nums):
                    continue
                r = overlap_ratio(toks, line_tokens)
                if r > best_record:
                    best_record = r
            if record_lines and (best_record >= 0.4 or (nums and best_record >= 0.25)):
                material_id = record_id
            else:
                best_orig = 0.0
                for line in original_lines:
                    r = overlap_ratio(toks, content_tokens(line))
                    if r > best_orig:
                        best_orig = r
                if original_lines and best_orig >= 0.55:
                    material_id = original_id
            if not material_id:
                continue
            seen.add(claim)
            evidence.append({"material_id": material_id, "supports": claim})
    return evidence


def build_changes(
    ledger: List[Dict[str, Any]],
    final_text: str,
    original_id: str,
    record_id: str,
) -> List[Dict[str, Any]]:
    changes: List[Dict[str, Any]] = []
    compact_final = re.sub(r"\s+", " ", final_text)
    for row in ledger:
        if row.get("action") == "keep" and row.get("transition_healed"):
            changes.append({
                "action": "edit_transition",
                "material_id": record_id or original_id,
                "before": row["sentence"],
                "after": row.get("edited_sentence", ""),
                "reason": "removed sentence-initial connective left dangling by the preceding deletion",
            })
            continue
        if row.get("action") not in ("remove", "remove_clause"):
            continue
        if row["action"] == "remove":
            before = row["sentence"]
            after = ""
            action = "remove_sentence"
        else:
            # A clause edit is shown as the exact sentence before -> after, so
            # connectors and punctuation of the removed clause stay verbatim.
            before = row["sentence"]
            after = row.get("edited_sentence", "")
            action = "remove_clause"
        if before and re.sub(r"\s+", " ", before) in compact_final:
            continue
        changes.append({
            "action": action,
            "material_id": record_id or original_id,
            "before": before,
            "after": after,
            "reason": "%s: %s" % (row.get("disposition"), row.get("basis", "")),
        })
    return changes


def normalize_output(text: str) -> str:
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r" {2,}", " ", text)
    return text.strip() + ("\n" if text.strip() else "")
