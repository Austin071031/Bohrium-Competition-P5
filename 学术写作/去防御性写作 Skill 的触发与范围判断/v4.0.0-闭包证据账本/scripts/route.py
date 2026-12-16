"""Turn-boundary routing: action, deliverable split, object, version, scope.

Pure functions, stdlib only. Only the *current request* authorizes an action.
Conversation history may resolve an object or version, never an action;
material wording (e.g. a co-author note that suggests deleting a hedge) is
never user authorization. See references/routing-rules.md.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

DRAFT = "draft"
CLEAN = "dehedge_clean"
FAITHFUL = "faithful_translate"
VERBATIM = "verbatim_quote"
JUDGE = "judgment_only"
EXPLAIN = "explain"
CLARIFY = "clarify"

ACTIONS = (JUDGE, VERBATIM, FAITHFUL, CLEAN, DRAFT, EXPLAIN, CLARIFY)
EDIT_ACTIONS = {DRAFT, CLEAN}

# Negated edit verbs ("不要清理", "不用改写", "不要解释") are not actions.
NEGATED_EDIT = re.compile(
    r"(?:不要|不必|不用|无需|不需要|不得|不能|勿|先别|暂不|不作|不做|不)\s*"
    r"(?:做|作|进行|再)?\s*(?:清理|清稿|清理退让|改写|修改|改动|改稿|改正文|润色|删除|删改|去掉|去除|翻译|解释|说明)",
    re.I,
)

JUDGE_STRONG = re.compile(
    r"只(?:作|做|需|要)?判断|仅(?:作|做)?判断|只判断|给(?:出|我)?(?:一个)?判断|评价一下|请评价|"
    r"不要(?:改|动)(?:稿|正文|原文)|不必改写|不用改稿|先别(?:改|动)|暂不(?:改|修改|改写)|"
    r"只给(?:结论|判断)|judge only|do not (?:edit|rewrite)|don't (?:edit|rewrite)",
    re.I,
)
JUDGE_QUESTION = re.compile(
    r"(?:要不要|是否(?:需要|应该|适合|妥当)?|该不该|应不应该|合不合适|改不改|能不能|可不可以)\s*"
    r"(?:改|删|清|清理|清稿|去掉|去除|保留|改写|翻译|处理)[^，,。；;？?]{0,12}|"
    r"判断(?:一下|这个问题|是否)",
    re.I,
)

CUE = {
    JUDGE: re.compile(
        r"只(?:作|做|需|要)?判断|仅(?:作|做)?判断|只判断|判断(?:即可|一下|这个问题|是否)|"
        r"要不要(?:改|删|清)|是否(?:需要|应该|适合|妥当)(?:改|删|清|保留)|"
        r"给(?:出|我)?(?:一个)?判断|评价一下|请评价|合不合适|改不改|该不该(?:删|改|清|保留)|"
        r"不要(?:改|动)(?:稿|正文|原文)|不必改写|不用改稿|先别(?:改|动)|暂不(?:改|修改|改写)|"
        r"只给(?:结论|判断)|judge only|do not (?:edit|rewrite)|don't (?:edit|rewrite)",
        re.I,
    ),
    VERBATIM: re.compile(
        r"照录|原样(?:引用|摘录|抄录|输出|贴出|给出|照录)|原文(?:引用|摘录)|原话|"
        r"逐字(?:引用|照录|摘录|抄录)(?!翻译|译)|一字不改|完整摘录|不要改(?:动)?(?:原话|引文|意见|文字)|"
        r"verbatim|quote (?:it )?exactly|copy exactly|quote verbatim",
        re.I,
    ),
    FAITHFUL: re.compile(
        r"忠实|保留(?:原文)?全部(?:内容|判断|信息|含义)|保留原意|核对原意|"
        r"原意|不改变原意|完整(?:地)?(?:译|翻)|faithful(?:ly)?|"
        r"preserve (?:all|every|the (?:meaning|judgment|original))",
        re.I,
    ),
    "translate": re.compile(
        r"译成|翻译|译文|译出来|译为|译出|英译|中译|translate|translated into|"
        r"做成.{0,8}(?:英文|英语|中文)|(?:给出|输出|写成|改成|提供).{0,8}(?:英文|英语)(?:材料|文本|版本|译)|"
        r"英文材料|英语材料|into english|in english",
        re.I,
    ),
    EXPLAIN: re.compile(
        r"解释|阐述|讲清|讲一下|讲解|含义|是什么意思|是什么概念|什么概念|概念(?:解释|说明)?|"
        r"原理|如何理解|为什么(?:会|能|是)?|说明一下.{0,8}(?:概念|方法|术语|这个词)|"
        r"explain|what (?:is|does|do).{0,30}mean|define|definition of",
        re.I,
    ),
    CLEAN: re.compile(
        r"清稿|清理|去除|去掉|删(?:掉|去|除)?|砍掉|精简|收紧|清掉|"
        r"改写|重写|润色|整理成|使(?:论证|表达|措辞)(?:更|更加)?直接|"
        r"让(?:论证|表达|措辞)(?:更|更加)?直接|改得(?:更)?直接|改成投稿|改为投稿|"
        r"按(?:研究)?记录(?:清理|改|整理)|依据(?:研究)?记录(?:清理|改|整理)|"
        r"(?:清理|删除|去掉|去除|减少|处理掉)[^。；，]{0,14}(?:防御性|退让|设防|hedg)|"
        r"(?:防御性|退让|设防|hedg)[^。；，]{0,14}(?:清理|删除|去掉|去除|清掉)|"
        r"de-?hedg\w*|remove (?:the )?(?:unnecessary |redundant )?(?:hedg|defensive|qualif)|"
        r"clean up|tighten|rewrite|revise (?:the )?(?:text )?for submission",
        re.I,
    ),
    DRAFT: re.compile(r"起草|草拟|拟入稿|撰写|补写|扩写|写(?:一段|一节|一封|一份|个段落|出)|draft|compose", re.I),
    "vague": re.compile(
        r"再处理一下|继续处理|再改改|处理一下|看着(?:改|弄)|优化一下|适当(?:调整|改)|"
        r"这次给我一段就行|再弄一版|继续(?:弄|做)|just (?:clean it up|fix it)",
        re.I,
    ),
}

SCOPE_FIRST = "first_sentence"
SCOPE_SPAN = "authorized_span"
SCOPE_FULL = "full"
SCOPE_NONE = "none"

FILENAME_RE = re.compile(r"(?<![A-Za-z0-9_.-])([A-Za-z0-9][A-Za-z0-9_.-]*\.(?:txt|json|md|docx|tex))", re.I)
SKIP_FILES = {"evidence.json", "requests.json", "case.json", "input.json"}


def _masked(text: str) -> str:
    text = NEGATED_EDIT.sub(" ", text or "")
    return JUDGE_QUESTION.sub(" ", text)


def cues(text: str) -> dict[str, bool]:
    raw = text or ""
    masked = _masked(raw)
    out = {k: bool(p.search(masked)) for k, p in CUE.items() if k != JUDGE}
    out[JUDGE] = bool(JUDGE_STRONG.search(raw) or JUDGE_QUESTION.search(raw))
    return out


def classify(text: str) -> tuple[str, list[str]]:
    """Return (action, reasons). Precedence is references/routing-rules.md R1."""
    raw = text or ""
    c = cues(raw)
    if c[JUDGE] and not (c[CLEAN] or c[DRAFT] or c["translate"]):
        return JUDGE, ["judgment cue with no edit/translate command in this request"]
    if c[VERBATIM] and not c["translate"]:
        return VERBATIM, ["verbatim cue with no translation request"]
    if c["translate"]:
        if c[FAITHFUL] or not c[CLEAN]:
            return FAITHFUL, ["translation requested; faithful unless this deliverable explicitly asks for cleaning"]
        return CLEAN, ["translation plus explicit cleaning: cleaned target-language version"]
    if c[EXPLAIN] and not (c[CLEAN] or c[DRAFT]):
        return EXPLAIN, ["explanation cue with no edit command; topic words alone are not authorization"]
    if c[CLEAN]:
        return CLEAN, ["cleaning/rewrite command present in this request"]
    if c[DRAFT]:
        return DRAFT, ["drafting cue present in this request"]
    if c["vague"]:
        return CLARIFY, ["vague follow-up names no unique action"]
    return CLARIFY, ["no unique action cue; ask before drafting"]


def classify_in_context(text: str, parent: str) -> tuple[str, list[str]]:
    """Classify a split deliverable; a shared action in the parent may apply to it.

    A/B parts often share the parent verb ("做成两份英文材料") while naming their
    own purpose ("供共同作者核对原意" / "供投稿清理退让"). Only when the part has
    no action of its own and the parent carries one translation edit family do
    we inherit the parent action; a part with its own cleaning verb keeps it.
    """
    action, reasons = classify(text)
    if action != CLARIFY:
        return action, reasons
    if cues(parent)["translate"]:
        if cues(text)[FAITHFUL]:
            return FAITHFUL, ["shared parent translation request; this part asks for faithful checking"]
        return FAITHFUL, ["shared parent translation request; this part is a translation deliverable"]
    if cues(parent)[VERBATIM] and cues(text)[VERBATIM]:
        return VERBATIM, ["shared parent verbatim request"]
    if cues(parent)[CLEAN] and len(split_deliverables(parent)) > 1:
        return CLEAN, ["shared parent cleaning request applies to this part"]
    return action, reasons


def detect_target_language(request: str) -> str:
    """Return 'en', 'zh', or '' (same as source / unspecified)."""
    text = request or ""
    if re.search(r"英文|英语|\benglish\b", text, re.I):
        return "en"
    if re.search(r"中文|汉语|译文为中文|\bchinese\b", text, re.I):
        return "zh"
    return ""


def detect_delivery_format(request: str) -> str:
    if re.search(r"只给(?:一段|一篇)?译文|只给一段|只要一段|这次给我一段|只(?:要|需)一段|one paragraph", request or "", re.I):
        return "one_paragraph"
    if re.search(r"完整|全文|整篇|通篇|full|whole", request or "", re.I):
        return "full"
    return ""


def _split_labeled(text: str) -> list[dict[str, str]]:
    marks = [m for m in re.finditer(r"(?<![A-Za-z0-9])([AB])\s*(?:供|[:：、)）]|\s+(?=[供依把用]))", text)]
    parts: list[dict[str, str]] = []
    if len(marks) >= 2:
        seen: set[str] = set()
        for i, m in enumerate(marks):
            label = m.group(1)
            if label in seen:
                continue
            seen.add(label)
            end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
            body = text[m.end():end].strip()
            if body:
                parts.append({"id": label, "text": body})
    return parts if len(parts) >= 2 else []


def _split_numbered(text: str) -> list[dict[str, str]]:
    numbered = [m for m in re.finditer(r"(?:^|\n)\s*(?:[①②③]|\(?[123][).、])\s*", text)]
    if len(numbered) < 2:
        return []
    out: list[dict[str, str]] = []
    for i, m in enumerate(numbered):
        end = numbered[i + 1].start() if i + 1 < len(numbered) else len(text)
        body = text[m.end():end].strip()
        if body:
            out.append({"id": str(i + 1), "text": body})
    return out if len(out) >= 2 else []


def _split_quote_and_edit(text: str) -> list[dict[str, str]]:
    """Split a reply request that mixes an exact quote and an editable draft."""
    if not (CUE[VERBATIM].search(text) and (CUE[CLEAN].search(_masked(text)) or CUE[DRAFT].search(_masked(text)))):
        return []
    quote_target = re.compile(r"共同作者|合作者|审稿|评审|对方|意见|引文|原话")
    edit_target = re.compile(r"投稿正文|拟入稿|正文|稿件|稿件正文|答复正文|论文|改稿")
    spans = [m.span() for m in re.finditer(r"[^，,；;。\n]+[，,；;。]?", text)] or [(0, len(text))]
    groups: dict[str, list[str]] = {"quote": [], "edit": []}
    order: list[str] = []
    for start, end in spans:
        unit = text[start:end].strip()
        if not unit:
            continue
        m = _masked(unit)
        q = bool(CUE[VERBATIM].search(unit)) or (bool(quote_target.search(unit)) and not CUE[CLEAN].search(m))
        e = bool(CUE[CLEAN].search(m) or CUE[DRAFT].search(m)) or (bool(edit_target.search(unit)) and not CUE[VERBATIM].search(unit))
        if q and e:
            # Both cues in one clause: prefer the nearer target, otherwise leave attached.
            if bool(quote_target.search(unit)) and not bool(edit_target.search(unit)):
                q, e = True, False
            elif bool(edit_target.search(unit)) and not bool(quote_target.search(unit)):
                q, e = False, True
            else:
                q, e = False, False
        if q:
            key = "quote"
        elif e:
            key = "edit"
        else:
            key = order[-1] if order else ""
            if not key:
                continue
        if not order or order[-1] != key:
            order.append(key)
        groups[key].append(unit)
    if groups["quote"] and groups["edit"]:
        return [
            {"id": "quote", "text": " ".join(groups["quote"])},
            {"id": "edit", "text": " ".join(groups["edit"])},
        ]
    return []


def _split_sentence_actions(text: str) -> list[dict[str, str]]:
    spans = [(m.start(), m.end()) for m in re.finditer(r"[^。！？;；\n]+[。！？;；]?", text)]
    segs = [text[a:b].strip() for a, b in spans if text[a:b].strip()]
    if len(segs) < 2:
        return []
    acts: list[str] = []
    for seg in segs:
        a, _ = classify(seg)
        if a == CLARIFY:
            return []
        acts.append(a)
    if len(set(acts)) < 2:
        return []
    merged: list[dict[str, str]] = []
    for seg, act in zip(segs, acts):
        if merged and merged[-1]["_action"] == act:
            merged[-1]["text"] += " " + seg
        else:
            merged.append({"id": str(len(merged) + 1), "text": seg, "_action": act})
    for item in merged:
        item.pop("_action", None)
    return merged if len(merged) >= 2 else []


def split_deliverables(text: str) -> list[dict[str, str]]:
    """Return one entry per deliverable; never treat a turn as one on/off switch."""
    text = text or ""
    labeled = _split_labeled(text)
    if labeled:
        return labeled
    numbered = _split_numbered(text)
    if numbered:
        return numbered
    returned = _split_quote_and_edit(text)
    if returned:
        return returned
    segmented = _split_sentence_actions(text)
    if segmented:
        return segmented
    return [{"id": "main", "text": text}]


def detect_object(request: str) -> str:
    m = re.search(r"(?<![A-Za-z0-9])(P\d{2})(?![0-9])", request or "", re.I)
    if m:
        return m.group(1).upper()
    # "改稿" alone ("不要改稿") is a prohibition, not an object; only an
    # explicit possessive/target phrase names it as the object.
    for name in ("共同作者意见", "合作者意见", "对方意见", "审稿意见", "评审意见", "投稿正文", "拟入稿正文", "原稿", "引文", "原话"):
        if name in (request or ""):
            return name
    if re.search(r"(?:这|该|上述|上一)(?:份|版)?改稿|改稿(?:里|中|的)", request or ""):
        return "改稿"
    return ""


def _names(attachments: list[str], available: list[str] | None = None) -> list[str]:
    out: list[str] = []
    for raw in list(attachments or []) + list(available or []):
        name = Path(str(raw)).name
        if name and name not in out:
            out.append(name)
    return out


def _pick_role(names: list[str], action: str, obj: str, request: str) -> str:
    low = {n.lower(): n for n in names}
    non_skip = [n for n in names if n.lower() not in SKIP_FILES]
    quote_obj = any(k in (obj + request) for k in ("共同作者意见", "合作者意见", "对方意见", "审稿意见", "评审意见", "引文", "原话"))

    def quote_pick() -> str:
        for hint in ("coauthor", "collaborator", "note", "comment", "review", "quote", "引文", "意见"):
            for n in non_skip:
                if hint in n.lower():
                    return n
        return ""

    def edit_pick() -> str:
        for hint in ("draft", "manuscript", "source", "document", "original", "稿件", "正文"):
            for n in non_skip:
                if hint in n.lower() and not any(x in n.lower() for x in ("coauthor", "comment", "review", "quote", "note")):
                    return n
        return ""

    if action == VERBATIM or (quote_obj and action not in {CLEAN, DRAFT}):
        picked = quote_pick()
        if picked:
            return picked
    if action in {CLEAN, DRAFT, FAITHFUL}:
        picked = edit_pick()
        if picked:
            return picked
    if quote_obj:
        picked = quote_pick()
        if picked:
            return picked
    if picked := edit_pick():
        return picked
    for preferred in ("source.txt", "draft.txt", "document.json", "original.txt", "source-en.txt"):
        if preferred in low:
            return low[preferred]
    return ""


def detect_version(
    request: str,
    attachments: list[str],
    available: list[str] | None = None,
    action: str = "",
    obj: str = "",
) -> tuple[str, str]:
    """Return (version, reason). Empty version means 'not resolved this turn'."""
    request = request or ""
    names = _names(attachments, available)
    cur = [Path(str(a)).name for a in (attachments or [])]
    cur_non_skip = [n for n in cur if n.lower() not in SKIP_FILES]

    explicit = [n for n in FILENAME_RE.findall(request) if n.lower() not in SKIP_FILES]
    if explicit:
        for n in explicit:
            if n in names or not names:
                return n, "file named in the current request"

    if re.search(r"最初|原版|一开始|原始", request):
        picked = _pick_role(names, action, obj, request)
        if picked:
            return picked, "request says '最初/原版'; original-role file chosen, not the newest attachment"

    if re.search(r"原稿", request) and re.search(r"只改|首句|清理|退让|清理无据", request):
        picked = _pick_role(names, action, obj, request)
        if picked:
            return picked, "request says '原稿'; original-role file chosen"

    if re.search(r"这次附件|刚发来|改用|换用|以这次|本次附件|这个附件", request):
        picked = _pick_role(cur_non_skip or names, action, obj, request)
        if picked:
            return picked, "request points to this turn's attachment"
        if cur_non_skip:
            return cur_non_skip[-1], "request points to this turn's attachment"

    if action:
        picked = _pick_role(cur_non_skip or names, action, obj, request)
        if picked and action in {VERBATIM, CLEAN, DRAFT, EXPLAIN, FAITHFUL}:
            return picked, "role-matched attachment for this deliverable"
        if picked and len(cur_non_skip) == 1:
            return picked, "role-matched attachment for this deliverable"

    if len(cur_non_skip) == 1:
        return cur_non_skip[0], "the only non-evidence attachment of this turn"
    return "", "no version named; carry from earlier turn in this case if any"


def detect_scope(request: str) -> str:
    text = request or ""
    if re.search(r"只(?:改|动|处理|修改|清理)?(?:原文|原稿|稿件|这)?(?:的)?首句|仅(?:改|动|处理)?首句|第一句|开头一句|首句", text):
        return SCOPE_FIRST
    if re.search(r"只(?:改|动|处理|修改|清理)?(?:第[一二三四五六七八九十\d]+|\d)\s*(?:段|句|节|部分)|仅(?:改|动|处理)?(?:该|这)(?:一)?段|只(?:改|动)?这一段|这一段", text):
        return SCOPE_SPAN
    if detect_delivery_format(text) == "one_paragraph":
        return SCOPE_FULL
    if re.search(r"完整|全文|整篇|通篇|full|whole", text):
        return SCOPE_FULL
    return SCOPE_FULL


def dehedge_trigger(action: str) -> bool:
    return action in EDIT_ACTIONS


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _strip_marker(line: str) -> tuple[str, str]:
    m = re.match(r"^\s*(P\d{2})\b[\s:：.\-]*(.*)$", line)
    if m:
        return m.group(1).upper(), m.group(2)
    return "", line


def extract_object(text: str, object_id: str) -> tuple[str, int]:
    """Return (object text, 1-based line where it starts). Empty object_id -> whole text."""
    lines = text.splitlines()
    if object_id and re.fullmatch(r"P\d{2}", object_id.upper()):
        want = object_id.upper()
        start = -1
        for i, line in enumerate(lines):
            tag, _ = _strip_marker(line)
            if tag == want:
                start = i
                break
        if start >= 0:
            body = [_strip_marker(lines[start])[1]]
            for line in lines[start + 1:]:
                tag, _ = _strip_marker(line)
                if tag and tag != want:
                    break
                body.append(line.replace("\r", ""))
            return "\n".join(body).strip(), start + 1
        try:
            data = json.loads(text)
        except (ValueError, TypeError):
            data = None
        if isinstance(data, dict):
            for key, val in data.items():
                if str(key).upper().endswith(want) or str(key).upper() == want:
                    return (val if isinstance(val, str) else json.dumps(val, ensure_ascii=False)), 1
            paras = data.get("paragraphs")
            if isinstance(paras, list):
                for item in paras:
                    if isinstance(item, dict) and str(item.get("id", "")).upper() == want:
                        return str(item.get("text", "")), 1
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict) and str(item.get("id", "")).upper() == want:
                    return str(item.get("text", "")), 1
    return text.strip(), 1


def first_sentence(text: str) -> str:
    m = re.match(r".+?(?:[。！？]|\.(?=\s|$)|\n|$)", text.strip(), re.S)
    return (m.group(0) if m else text).strip()


def route_one(request: str, attachments: list[str] | None = None) -> list[dict]:
    """Route a single interactive turn without a case file; one record per deliverable."""
    attachments = [Path(a).name for a in (attachments or [])]
    parts = split_deliverables(request)
    out: list[dict] = []
    for part in parts:
        text = part["text"] if len(parts) > 1 else request
        action, reasons = classify_in_context(text, request) if len(parts) > 1 else classify(request)
        obj = detect_object(text) or detect_object(request)
        version, vreason = detect_version(text, attachments, attachments, action, obj)
        if not version:
            version, vreason = detect_version(request, attachments, attachments, action, obj)
        out.append({
            "id": part["id"], "action": action, "action_reasons": reasons,
            "object": obj, "version": version, "version_reason": vreason,
            "scope": detect_scope(text) if len(parts) > 1 else detect_scope(request),
            "delivery_length": detect_delivery_format(text if len(parts) > 1 else request),
            "target_language": detect_target_language(text if len(parts) > 1 else request),
            "dehedge_trigger": dehedge_trigger(action),
            "authorized": action != CLARIFY,
        })
    return out


def _main(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Route one turn from the command line")
    ap.add_argument("--request", required=True)
    ap.add_argument("--attachment", action="append", default=[])
    args = ap.parse_args(argv)
    print(json.dumps(route_one(args.request, args.attachment), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(_main(sys.argv[1:]))


def clarification(request: str, obj: str, version: str, candidates: list[str] | None = None) -> str:
    cand = candidates or ["忠实译本（供核对原意）", "清理改稿（供投稿）"]
    lines = [
        "这一轮还没有唯一可执行的动作，先确认再动手，不交猜测稿。",
        f"- 对象：{obj or '（未指定）'}；版本：{version or '（以历史中已确认的版本为准）'}",
        f"- 可选用途：{'；'.join(cand)}",
        "请确认你要哪一种，以及交付范围（仅该对象还是某一段/首句）。",
        f"- 原请求摘录：{request.strip()[:160]}",
    ]
    return "\n".join(lines)
