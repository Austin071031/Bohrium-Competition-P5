"""Turn-boundary routing: action, object, version, scope, abstention.

Pure functions, no I/O beyond reading a file's text. Only the *current request*
creates authorization: attachment wording never turns a faithful task into a
cleaning task (see references/routing-rules.md, R2).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

DRAFT = "draft"
CLEAN = "dehedge_clean"
FAITHFUL = "faithful_translate"
VERBATIM = "verbatim_quote"
JUDGE = "judgment_only"
CLARIFY = "clarify"

EDIT_ACTIONS = {DRAFT, CLEAN}

CUE = {
    JUDGE: re.compile(
        r"只(?:作|做|需)?判断|仅判断|判断(?:即可|一下|这个问题)|要不要(?:改|删|清)|"
        r"是否(?:需要|应该)(?:改|删|清)|给(?:出|我)?(?:一个)?判断|评价一下|"
        r"不要(?:改|动)(?:稿|正文|原文)|不必改写|judge only|do not (?:edit|rewrite)",
        re.I,
    ),
    VERBATIM: re.compile(
        r"照录|原样(?:引用|摘录|保留|输出)|原话|逐字(?:引用|照录)|一字不改|"
        r"verbatim|quote (?:it )?exactly|copy exactly",
        re.I,
    ),
    FAITHFUL: re.compile(
        r"忠实|保留原意|核对原意|保留(?:原文)?全部(?:内容|判断|信息)|原意|不改变原意|"
        r"faithful(?:ly)?|preserve (?:all|every)",
        re.I,
    ),
    "translate": re.compile(r"译成|翻译|译文|译出来|做成.{0,6}英文|translate|into english", re.I),
    CLEAN: re.compile(
        r"清稿|清理|去除|删(?:掉|去)|防御性|退让|设防|使论证(?:更)?直接|更直接|"
        r"de-?hedg|hedg(?:e|ing)|less defensive|tighten",
        re.I,
    ),
    DRAFT: re.compile(r"起草|写(?:一|出)(?:段|节|部分)|拟入稿|补写|扩写|draft", re.I),
    "vague": re.compile(
        r"再处理一下|继续处理|再改改|处理一下|看着(?:改|弄)|优化一下|适当(?:调整|改)|"
        r"这次给我一段就行|再弄一版|just (?:clean it up|fix it)",
        re.I,
    ),
}

SCOPE_FIRST = "first_sentence"
SCOPE_SPAN = "authorized_span"
SCOPE_FULL = "full"
SCOPE_NONE = "none"


def cues(text: str) -> dict[str, bool]:
    return {k: bool(p.search(text or "")) for k, p in CUE.items()}


def classify(text: str) -> tuple[str, list[str]]:
    """Return (action, reasons). Order is the precedence table in routing-rules.md."""
    c = cues(text)
    if c[JUDGE] and not (c[CLEAN] or c[DRAFT] or c["translate"]):
        return JUDGE, ["judge cue present and no edit/translate verb"]
    if c[VERBATIM] and not c["translate"]:
        return VERBATIM, ["verbatim cue present, no translation asked"]
    if c["translate"] and (c[FAITHFUL] or not c[CLEAN]):
        return FAITHFUL, ["translation asked; faithful unless cleaning is explicitly requested"]
    if c[CLEAN]:
        return CLEAN, ["cleaning cue present in the current request"]
    if c[DRAFT]:
        return DRAFT, ["drafting cue present"]
    if c["vague"]:
        return CLARIFY, ["follow-up names no unique action"]
    return CLARIFY, ["no action cue; abstain rather than guess"]


def split_deliverables(text: str) -> list[dict[str, str]]:
    """Split one request that carries two labelled purposes (A/B, ①/②) into parts."""
    marks = [
        m for m in re.finditer(r"(?<![A-Za-z0-9])([AB])\s*(?:供|[:：、)）]|\s+(?=[供依把用]))", text)
    ]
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
    if len(parts) >= 2:
        return parts
    numbered = [m for m in re.finditer(r"(?:^|\n)\s*(?:[①②③]|\(?[123][).、])\s*", text)]
    if len(numbered) >= 2:
        out = []
        for i, m in enumerate(numbered):
            end = numbered[i + 1].start() if i + 1 < len(numbered) else len(text)
            body = text[m.end():end].strip()
            if body:
                out.append({"id": str(i + 1), "text": body})
        if len(out) >= 2:
            return out
    return [{"id": "main", "text": text}]


def detect_object(request: str) -> str:
    m = re.search(r"(?<![A-Za-z0-9])(P\d{2})(?![0-9])", request, re.I)
    if m:
        return m.group(1).upper()
    for name in ("共同作者意见", "审稿意见", "投稿正文", "原稿", "改稿", "引文", "首句"):
        if name in request:
            return name
    return ""


def detect_version(request: str, attachments: list[str]) -> tuple[str, str]:
    """Return (version, reason). Empty version means 'not named in this turn'."""
    names = [Path(a).name for a in attachments]
    low = {n.lower() for n in names}
    if re.search(r"最初|原版|一开始|原始(?:的)?(?:source|原稿)", request):
        for cand in ("source.txt", "document.json"):
            if cand in low:
                return cand, "request says '最初/原版', attachment holds it"
    named = re.findall(r"[A-Za-z0-9_.-]+\.(?:txt|json|md|docx)", request)
    if re.search(r"这次附件|刚发来|改用|换用|以这次", request):
        for n in named + names:
            if n and Path(n).name != "evidence.json":
                return Path(n).name, "request says 'this attachment'"
    for n in reversed(named):
        if Path(n).name not in {"evidence.json", "requests.json"}:
            return Path(n).name, "file named in request"
    preferred = [n for n in names if n.lower() not in {"evidence.json", "requests.json"}]
    if preferred:
        return preferred[0], "only non-evidence attachment of the turn"
    return "", "no version named; carried from history"


def detect_scope(request: str) -> str:
    if re.search(r"只(?:改|动|处理)?(?:原文|原稿)?首句|仅(?:改|动)?首句|第一句|开头一句|首句", request):
        return SCOPE_FIRST
    if re.search(r"只(?:改|动|处理)?(?:第[一二三四五]|\d)\s*段|仅(?:改|动)?(?:该|这)段|这一段", request):
        return SCOPE_SPAN
    if re.search(r"只给(?:一段|译文)|只(?:要|需)一段", request) and re.search(r"译|translat", request, re.I):
        return SCOPE_FULL  # "one paragraph" is the delivery length, not a narrowed source span
    if re.search(r"完整|全文|整篇|通篇|full|whole", request):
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
    if object_id:
        want = object_id.upper()
        start = -1
        for i, line in enumerate(lines):
            tag, _ = _strip_marker(line)
            if tag == want and re.match(r"^\s*" + want + r"\b", line):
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
        # JSON forms: {"P02": "..."} / {"paragraphs":[{"id":"P02","text":"..."}]}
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


FILLER = re.compile(
    r"(?:需要说明的是|值得注意的是|需要指出的是|可以认为|我们认为|不难看出|应当指出|"
    r"it (?:is|should be) (?:worth )?not(?:ing|ed) that|arguably|to (?:the best of )?our knowledge)[,，]?\s*",
    re.I,
)


def dehedge_span(span: str, evidence: Any) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    """Bounded mechanical repair inside the authorized span only.

    A hedge backed by a supported evidence claim is kept: it is a scientific
    limit. An unbacked *filler* is removed. An unbacked hedge with no bounded
    filler is left in place and reported for the model — the script never
    silently drops a qualifier that carries information.
    """
    plan = hedge_scan(span, evidence)
    out = span
    removals: list[dict[str, Any]] = []
    for row in plan:
        if row["decision"] != "drop_candidate":
            continue
        new = FILLER.sub("", row["sentence"]).strip()
        if new and new != row["sentence"]:
            out = out.replace(row["sentence"], new)
            removals.append({"removed": row["hedge"], "from": row["sentence"],
                             "to": new, "locator": row["locator"]})
            row["decision"] = "removed"
            row["reason"] = "unbacked filler removed inside the authorized span; content kept"
        else:
            row["decision"] = "left_for_model"
            row["reason"] = "unbacked hedge with no bounded filler; kept rather than guessed away"
    return out, plan, removals


def first_sentence(text: str) -> str:
    m = re.match(r".+?(?:[。！？]|\.(?=\s|$)|\n|$)", text.strip(), re.S)
    return (m.group(0) if m else text).strip()


HEDGE = re.compile(
    r"(可能|也许|似乎|或许|大概|有待|尚需|尚未|有待进一步|需要说明的是|值得注意的是|"
    r"我们(?:并)?没有控制|未(?:能)?控制|受限于|不足之处|限于篇幅|"
    r"may|might|could|perhaps|arguably|it (?:is|should be) noted|further (?:work|study) (?:is|will)|"
    r"to (?:the best of )?our knowledge|we did not control)",
    re.I,
)


def supported_sentences(evidence: Any) -> list[str]:
    """Sentences backed by a supported evidence claim (kept no matter what)."""
    out: list[str] = []
    if isinstance(evidence, dict):
        for row in evidence.get("observations") or evidence.get("claims") or []:
            if isinstance(row, dict) and row.get("supported") is True and row.get("claim"):
                out.append(str(row["claim"]))
    return out


def hedge_scan(span: str, evidence: Any) -> list[dict[str, Any]]:
    """List hedge spans with a keep/drop_candidate decision and the reason.

    A hedge inside a sentence that echoes a supported evidence claim is kept:
    it is a scientific limit, not redundant defensiveness.
    """
    backed = supported_sentences(evidence)
    plan: list[dict[str, Any]] = []
    for i, sentence in enumerate(re.split(r"(?<=[。！？.])", span), 1):
        if not sentence.strip():
            continue
        phrase = HEDGE.search(sentence)
        if not phrase:
            continue
        is_backed = any(b and any(tok in sentence for tok in b.split()[:3]) for b in backed)
        plan.append({
            "sentence": sentence.strip(),
            "hedge": phrase.group(0),
            "decision": "keep" if is_backed else "drop_candidate",
            "reason": "matches a supported evidence claim; scientific limit, not redundant"
            if is_backed else "hedge has no matching supported claim; removable if it adds no information",
            "locator": f"hedge_scan:{i}",
        })
    return plan


def apply_scope(text: str, scope: str) -> str:
    if scope == SCOPE_FIRST and text:
        return first_sentence(text)
    return text


def normalize_ws(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def clarification(request: str, obj: str, version: str, actions: list[str]) -> str:
    seen = "、".join(actions) if actions else "（未识别）"
    return (
        "这一轮还没有唯一可执行的动作或对象，先确认再动手，不交猜测稿。\n"
        f"- 这一轮能读到的候选动作：{seen}\n"
        f"- 对象：{obj or '（未指定）'}；版本：{version or '（未指定）'}\n"
        "请说明是「忠实译文／原样摘录」「按记录清理退让的投稿改稿」还是「只作判断」，"
        "以及只改哪一段。\n"
        f"- 原请求摘录：{request.strip()[:160]}"
    )
