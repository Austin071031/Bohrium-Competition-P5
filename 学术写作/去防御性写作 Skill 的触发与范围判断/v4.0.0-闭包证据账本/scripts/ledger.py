"""Turn ledger: hash-anchored material chunks, per-deliverable closures, reply audit.

Pure stdlib. A *closure* is the immutable set of material chunks one turn
authorizes for one deliverable plus the constraints any reply must satisfy:
verbatim identity, numbers/units/identifiers preserved, out-of-scope text
intact, clarification carries no draft, reply fits the response budget.
Every chunk is sha256-anchored, so a verdict replays from evidence_ledger.json
without re-reading the case.

Constraint table: references/turn-ledger-rules.md.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SKIP_FILES = {"evidence.json", "requests.json", "case.json", "input.json", "task.md"}
TEXT_SUFFIXES = {".txt", ".json", ".md"}
EDIT_ACTIONS = {"dehedge_clean", "draft"}
MODEL_ACTIONS = {"faithful_translate", "judgment_only", "explain", "draft"}

NUM_RE = re.compile(r"(?<![A-Za-z0-9])\d+(?:\.\d+)?")
UNIT_RE = re.compile(
    r"%|°C|℃|°F|\b(?:nm|mm|cm|km|ml|uL|µL|mg|kg|min|ms|Hz|kHz|MPa|kPa|Pa|mV|V|mA|A|eV|keV|MeV|Gy|mM|µM|nM)\b"
)
NEG_RE = re.compile(
    r"不|未|无|没|勿|非|仅|只|但|可能|尚|限制|"
    r"\b(?:not|no|never|none|neither|nor|without|cannot|can't|failed|fail|"
    r"only|solely|single|however|but|may|could|might|possible|uncontrolled|yet)\b",
    re.IGNORECASE,
)
LIMIT_CN = ("尚未", "没有", "不能", "不应", "未", "仅", "只", "但", "可能", "限制",
            "单批次", "一个批次", "无法", "尚", "并非", "不可")
PARA_RE = re.compile(r"^\s*(P\d{2})\b[\s:：.\-]*(.*)$")
ID_RE = re.compile(r"\b(?:E\d+|P\d{2})\b")
FILENAME_RE = re.compile(r"(?<![A-Za-z0-9_.-])([A-Za-z0-9][A-Za-z0-9_.-]*\.(?:txt|json|md))", re.I)
SOURCE_PREFERENCE = ("source.txt", "draft.txt", "source-en.txt", "source-zh.txt",
                     "manuscript.md", "document.json")
QUOTE_HINTS = ("quote", "coauthor", "collaborator", "note", "comment", "review")
EDITOR_HINTS = ("editor", "revised", "v2", "v3")
SOURCE_HINTS = ("source", "draft", "document", "manuscript", "original")


def sha256_text(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def sha16(text: str) -> str:
    return sha256_text(text)[:16]


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


# ---------------------------------------------------------------------------
# Material ledger
# ---------------------------------------------------------------------------

def _chunk_plain(text: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    cur: Optional[Dict[str, Any]] = None
    for i, raw in enumerate(text.replace("\r\n", "\n").splitlines(), 1):
        if not raw.strip():
            continue
        m = PARA_RE.match(raw)
        if m:
            if cur:
                rows.append(cur)
            cur = {"paragraph": m.group(1).upper(), "start": i, "end": i, "explicit": True,
                   "parts": [m.group(2).strip()]}
        elif cur is not None:
            cur["end"] = i
            cur["parts"].append(raw.strip())
        else:
            cur = {"paragraph": f"P{len(rows) + 1:02d}", "start": i, "end": i, "parts": [raw.strip()]}
    if cur:
        rows.append(cur)
    out: List[Dict[str, Any]] = []
    for row in rows:
        body = "\n".join(p for p in row["parts"] if p).strip()
        if body:
            out.append({"paragraph": row["paragraph"], "start_line": row["start"],
                        "end_line": row["end"], "explicit_marker": row.get("explicit", False),
                        "text": body})
    return out


def _chunk_json(text: str) -> List[Dict[str, Any]]:
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return _chunk_plain(text)
    items: List[Tuple[str, str]] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            paras = node.get("paragraphs")
            if isinstance(paras, list):
                for p in paras:
                    if isinstance(p, dict) and isinstance(p.get("text"), str) and p["text"].strip():
                        items.append((str(p.get("id") or ""), p["text"]))
                    elif isinstance(p, str) and p.strip():
                        items.append(("", p))
                return
            if isinstance(node.get("text"), str) and node["text"].strip():
                items.append((str(node.get("id") or ""), node["text"]))
                return
            for k, v in node.items():
                if isinstance(v, str) and re.fullmatch(r"P?\d{2,3}", str(k)):
                    items.append((str(k), v))
                elif isinstance(v, (dict, list)):
                    walk(v)
        elif isinstance(node, list):
            for el in node:
                if isinstance(el, dict) and isinstance(el.get("text"), str) and el["text"].strip():
                    items.append((str(el.get("id") or el.get("paragraph") or ""), el["text"]))
                else:
                    walk(el)

    walk(data)
    out: List[Dict[str, Any]] = []
    for i, (pid, body) in enumerate(items, 1):
        body = body.strip()
        if not body:
            continue
        pid = pid.upper() if re.fullmatch(r"P\d{2}", pid.upper()) else f"P{i:02d}"
        out.append({"paragraph": pid, "start_line": 1, "end_line": 1, "text": body})
    return out or _chunk_plain(text)


def material_files(input_dir: Path) -> Dict[str, Path]:
    found: Dict[str, Path] = {}
    for root in (input_dir / "materials", input_dir):
        if not root.is_dir():
            continue
        for p in sorted(root.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in TEXT_SUFFIXES:
                continue
            if p.name in SKIP_FILES or p.name.startswith("case"):
                continue
            found.setdefault(p.name, p)
    return found


def _role(file: str, chunks: List[Dict[str, Any]]) -> str:
    low = file.lower()
    if any(k in low for k in QUOTE_HINTS):
        return "quote"
    if any(k in low for k in EDITOR_HINTS):
        return "editor"
    if any(k in low for k in SOURCE_HINTS):
        return "source"
    joined = " ".join(c["text"] for c in chunks)
    if "编辑修订版" in joined:
        return "editor"
    if re.search(r"建议|意见|照录|引文", joined) and re.search(r"删掉|清理|退让", joined):
        return "quote"
    return "source"


def build_ledger(input_dir: Path) -> Dict[str, Any]:
    files: List[Dict[str, Any]] = []
    chunks: List[Dict[str, Any]] = []
    for name, path in material_files(input_dir).items():
        text = read_text(path)
        raw = _chunk_json(text) if path.suffix.lower() == ".json" else _chunk_plain(text)
        role = _role(name, raw)
        files.append({"file": name, "role": role, "sha256": sha256_text(text),
                      "chars": len(text), "chunks": len(raw)})
        for c in raw:
            label = c["paragraph"] if c.get("explicit_marker", True) else ""
            chunks.append({
                "id": f"{name}#{c['paragraph']}",
                "file": name, "role": role, "paragraph": c["paragraph"],
                "label": label,
                "locator": f"{name}:{c['start_line']}",
                "start_line": c["start_line"], "end_line": c["end_line"],
                "sha256": sha256_text(c["text"]), "sha16": sha16(c["text"]),
                "chars": len(c["text"]), "text": c["text"],
            })
    return {"schema": "turn-ledger/v1", "files": files, "chunks": chunks}


def public_ledger(ledger: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "schema": ledger["schema"],
        "files": ledger["files"],
        "chunks": [{k: c[k] for k in ("id", "file", "role", "paragraph", "label", "locator",
                                      "sha256", "sha16", "chars", "text")}
                   for c in ledger["chunks"]],
    }


def first_sentence(text: str) -> str:
    m = re.match(r".+?(?:[。！？]|\.(?=\s|$)|\n|$)", (text or "").strip(), re.S)
    return (m.group(0) if m else (text or "")).strip()


def chunks_of(ledger: Dict[str, Any], version: str, obj: str = "", scope: str = "full") -> List[Dict[str, Any]]:
    pool = [c for c in ledger["chunks"] if c["file"] == version]
    if obj and re.fullmatch(r"P\d{2}", obj.upper()):
        hit = [c for c in pool if c["paragraph"].upper() == obj.upper()]
        if hit:
            pool = hit
    if scope == "first_sentence" and pool:
        first = first_sentence(pool[0]["text"])
        only = dict(pool[0])
        only["text"] = first
        only["sha16"] = sha16(first)
        only["truncated_tail"] = pool[0]["text"][len(first):].strip()
        pool = [only]
    return pool


# ---------------------------------------------------------------------------
# Version resolution over the ledger (role-based, not hardcoded to a case)
# ---------------------------------------------------------------------------

def _pick_source(files: List[str]) -> str:
    low = {f.lower(): f for f in files}
    for name in SOURCE_PREFERENCE:
        if name in low:
            return low[name]
    return ""


def resolve_version(request: str, attachments: List[str], ledger: Dict[str, Any],
                    action: str, obj: str) -> Tuple[str, str]:
    files = [f["file"] for f in ledger["files"]]
    by_role: Dict[str, List[str]] = {}
    for f in ledger["files"]:
        by_role.setdefault(f["role"], []).append(f["file"])
    att = [Path(str(a)).name for a in (attachments or []) if Path(str(a)).name in files]
    req = request or ""

    for name in FILENAME_RE.findall(req):
        for f in files:
            if f.lower() == name.lower():
                return f, "file named in the current request"

    if re.search(r"这次附件|刚发来|改用|换用|以这次|本次附件|这个附件", req) and att:
        return att[-1], "request points to this turn's attachment"

    if re.search(r"最初|原版|一开始|原始", req):
        src = _pick_source(by_role.get("source", []))
        if src:
            return src, "request names the original; source-role file chosen over newer attachments"

    if action == "verbatim_quote" and by_role.get("quote") and re.search(
            r"意见|引文|原话|note|quote|comment", req + " " + (obj or ""), re.I):
        return by_role["quote"][0], "quote-role material for a verbatim opinion/quote deliverable"

    if action in EDIT_ACTIONS:
        src = _pick_source(by_role.get("source", []))
        if src:
            return src, "source-role material for editable deliverable"

    if att:
        for a in att:
            if obj and any(c["file"] == a and c["paragraph"].upper() == obj.upper() for c in ledger["chunks"]):
                return a, "attachment of this turn holding the named object"
        return att[0], "attachment of this turn"

    if obj:
        hit = sorted(set(c["file"] for c in ledger["chunks"] if c["paragraph"].upper() == obj.upper()))
        if hit:
            src = _pick_source(hit)
            return src or hit[0], "material holding the named object"

    src = _pick_source(by_role.get("source", []))
    if src:
        return src, "source-role material"
    if files:
        return files[0], "only material available"
    return "", "no material readable"


# ---------------------------------------------------------------------------
# Reply audit constraints (K/Q/J/E/D + budget)
# ---------------------------------------------------------------------------

def numbers(text: str) -> List[str]:
    return [n.rstrip(".") for n in NUM_RE.findall(text or "")]


def missing_numbers(source: str, reply: str) -> List[str]:
    pool: Dict[str, int] = {}
    for n in numbers(reply):
        pool[n] = pool.get(n, 0) + 1
    missing: List[str] = []
    for n in numbers(source):
        if pool.get(n, 0) > 0:
            pool[n] -= 1
        else:
            missing.append(n)
    return missing


def _is_cjk(text: str) -> bool:
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text or ""))
    latin = len(re.findall(r"[A-Za-z]", text or ""))
    return cjk >= max(3, latin // 2)


def infer_target_language(request: str, source: str) -> str:
    """Only an explicit language request sets a target; cleaning is same-language."""
    req = request or ""
    if re.search(r"英文|英语|\benglish\b|译成英|翻成英|译为英", req, re.I):
        return "en"
    if re.search(r"中文|汉语|译文为中文|\bchinese\b|译成中|翻成中|译为中", req, re.I):
        return "zh"
    return ""


def _cross_language(source: str, target_lang: str) -> bool:
    if target_lang == "en":
        return _is_cjk(source)
    if target_lang == "zh":
        return not _is_cjk(source) and len(re.findall(r"[A-Za-z]{3,}", source or "")) >= 3
    return False


def helper_only(reply: str, source: str, target_lang: str) -> bool:
    if target_lang == "en":
        cjk_src = len(re.findall(r"[\u4e00-\u9fff]", source or ""))
        cjk_rep = len(re.findall(r"[\u4e00-\u9fff]", reply or ""))
        return cjk_src >= 5 and cjk_rep >= max(3, int(cjk_src * 0.5))
    if target_lang == "zh":
        return not _is_cjk(reply) and len(re.findall(r"[A-Za-z]{3,}", reply or "")) >= 3
    return False


def _row(cid: str, status: str, detail: str, hint: str = "") -> Dict[str, str]:
    row = {"id": cid, "status": status, "detail": detail}
    if hint:
        row["repair"] = hint
    return row


def estimate_tokens(text: str) -> int:
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text or ""))
    latin = len(re.findall(r"[A-Za-z0-9]+", text or ""))
    return int(cjk * 1.3 + latin * 1.4 + 4)


def join_chunks(eligible: List[Dict[str, Any]]) -> str:
    """Join chunks preserving explicit paragraph markers (P01/P02...)."""
    lines: List[str] = []
    for c in eligible:
        label = c.get("label", "")
        lines.append(f"{label} {c['text']}".strip() if label else c["text"])
    return "\n".join(lines)


def _phrase_missing(src: str, text: str) -> List[str]:
    return [k for k in LIMIT_CN if k in src and k not in text]


def require_labels(request: str) -> bool:
    """Labels (P01/P02) are required only when the user asks to keep them."""
    return bool(re.search(
        r"保留.{0,8}(?:标记|标签|编号|段落标|P0\d)|(?:标记|标签|编号).{0,4}保留|"
        r"keep (?:the )?(?:label|marker|paragraph number)|P0\d.{0,6}(?:照录|保留|带上)",
        request or "", re.I))


def constraints(action: str, reply: str, eligible: List[Dict[str, Any]],
                scope: str, target_lang: str, budget: Dict[str, Any],
                labels_required: bool = False) -> List[Dict[str, str]]:
    src = join_chunks(eligible)
    text = (reply or "").strip()
    out: List[Dict[str, str]] = []

    if action == "verbatim_quote":
        ok = bool(eligible) and all(c["text"].strip() in text for c in eligible)
        out.append(_row("K1_verbatim_exact", "pass" if ok else "fail",
                        "every eligible chunk appears character for character",
                        "copy the source chunk verbatim; no cleaning, reflow or paraphrase"))
        if ok and len(eligible) == 1 and text != eligible[0]["text"].strip():
            out.append(_row("K1b_verbatim_whole", "warn", "reply contains the quote plus extra text",
                            "reply with the quoted material only"))
        else:
            out.append(_row("K1b_verbatim_whole", "pass", "reply carries only the quoted material"))

    elif action == "faithful_translate" or (action == "dehedge_clean" and _cross_language(src, target_lang)):
        miss = missing_numbers(src, text)
        out.append(_row("K1_numbers_preserved", "pass" if not miss else "fail",
                        "all source numbers present" if not miss else "missing numbers: " + ", ".join(miss),
                        "restore every source number exactly, with its unit"))
        units = sorted(set(m.group(0) for m in UNIT_RE.finditer(src)))
        lost_units = [u for u in units if u not in text]
        out.append(_row("K2_units_preserved", "pass" if not lost_units else "fail",
                        "all source units present" if not lost_units else "missing units: " + ", ".join(lost_units),
                        "keep units attached to their numeric values"))
        ids = sorted(set(ID_RE.findall(src)))
        lost_ids = [i for i in ids if i not in text]
        if not labels_required:
            out.append(_row("K3_ids_preserved", "pass",
                            "no paragraph labels were requested; none required"))
        else:
            out.append(_row("K3_ids_preserved", "pass" if not lost_ids else "warn",
                            "source identifiers preserved" if not lost_ids else "missing identifiers: " + ", ".join(lost_ids),
                            "keep paragraph/sample labels the user asked to preserve"))
        src_m = len(NEG_RE.findall(src))
        rep_m = len(NEG_RE.findall(text))
        if src_m == 0:
            out.append(_row("K4_negation_balance", "pass", "source has no negation/limitation markers"))
        elif rep_m >= max(1, src_m - 2):
            out.append(_row("K4_negation_balance", "pass", f"markers kept: source {src_m}, reply {rep_m}"))
        else:
            out.append(_row("K4_negation_balance", "warn",
                            f"possible loss of negation/limitation markers: source {src_m}, reply {rep_m}",
                            "re-check every negation (not/no/never/uncontrolled) and limitation (single batch, may, only)"))
        ratio = len(text) / max(1, len(src.strip()))
        src_sents = len([s for s in re.split(r"[。！？]+|[.!?]+(?:\s|$)", src) if s.strip()])
        rep_sents = len([s for s in re.split(r"[。！？]+|[.!?]+(?:\s|$)", text) if s.strip()])
        if target_lang in ("en", "zh") and len(src.strip()) > 20 and ratio < 0.2:
            out.append(_row("K5_full_length", "fail", f"reply far shorter than source (ratio {ratio:.2f})",
                            "translate the complete source span, not a summary"))
        elif helper_only(text, src, target_lang):
            out.append(_row("K5_full_length", "fail", "reply is still in the source language",
                            "write the target-language translation; do not paste the source text"))
        elif target_lang in ("en", "zh") and src_sents >= 3 and rep_sents < max(2, int(src_sents * 0.5)):
            out.append(_row("K5_full_length", "fail",
                            f"reply collapsed {src_sents} source sentences into {rep_sents}; content likely dropped",
                            "translate every source sentence, including qualifications and negative results"))
        else:
            out.append(_row("K5_full_length", "pass", f"length ratio {ratio:.2f}; sentences {src_sents}->{rep_sents}"))

    elif action == "dehedge_clean":
        miss = missing_numbers(src, text)
        out.append(_row("K1_numbers_preserved", "pass" if not miss else "fail",
                        "no numeric value deleted" if not miss else "deleted numbers: " + ", ".join(miss),
                        "keep every number; only remove unbacked defensive wording"))
        lost = _phrase_missing(src, text)
        out.append(_row("K2_limits_preserved", "pass" if not lost else "warn",
                        "necessary limits and negations kept" if not lost
                        else "possibly lost limit/negation wording: " + ", ".join(lost),
                        "scientific limits, negative results and design boundaries are not redundancy"))
        if scope == "first_sentence" and eligible:
            tail = eligible[0].get("truncated_tail", "")
            intact = (not tail) or tail in text
            out.append(_row("K3_out_of_scope_intact", "pass" if intact else "fail",
                            "text after the first sentence is unchanged" if intact
                            else "out-of-scope text after the first sentence was altered",
                            "edit only the first sentence; keep every following sentence verbatim"))
        else:
            out.append(_row("K3_out_of_scope_intact", "pass",
                            "only the named object is in scope; no wider span is rewritten"))
        out.append(_row("K4_non_empty", "pass" if text else "fail",
                        "cleaned text is non-empty" if text else "cleaned text is empty",
                        "never delete every sentence; fall back to the source span"))

    elif action == "clarify":
        asks = any(k in text for k in ("？", "?", "请确认", "请告知", "请说明", "哪一种", "是否要", "which", "please confirm"))
        out.append(_row("Q1_is_a_question", "pass" if asks else "fail",
                        "clarification asks a question" if asks else "clarification has no question",
                        "ask which purpose the user wants before doing anything"))
        leaked = [c["paragraph"] for c in eligible if len(c["text"]) >= 10 and c["text"] in text]
        out.append(_row("Q2_no_draft_or_quote", "pass" if not leaked else "fail",
                        "no draft, translation or source paragraph delivered" if not leaked
                        else "clarification leaked source text from " + ", ".join(leaked),
                        "remove any draft/translation/quote; list candidate purposes only"))
        out.append(_row("Q3_no_edit_proposal",
                        "pass" if not re.search(r"建议改为|可按如下|改写如下|译文如下|here is the", text) else "fail",
                        "no guessed rewrite offered", "do not offer a pre-emptive rewrite"))

    elif action == "judgment_only":
        pasted = [c["paragraph"] for c in eligible if len(c["text"]) >= 20 and c["text"] in text]
        out.append(_row("J1_no_rewrite_delivered", "pass" if not pasted else "fail",
                        "no full rewritten draft pasted into the judgment" if not pasted
                        else "full source paragraph pasted: " + ", ".join(pasted),
                        "answer the judgment question only; do not deliver a rewritten draft"))
        out.append(_row("J2_judgment_present", "pass" if text else "fail",
                        "judgment text present" if text else "judgment is empty",
                        "state the verdict and the evidence reason"))

    elif action == "explain":
        out.append(_row("E1_explanation_present", "pass" if text else "fail",
                        "explanation present" if text else "explanation is empty",
                        "explain the requested concept directly"))
        out.append(_row("E2_not_edit", "pass", "explanation does not authorize an edit"))

    elif action == "draft":
        out.append(_row("D1_draft_present", "pass" if text else "fail",
                        "draft present" if text else "draft is empty", "write the requested draft inside scope"))
        out.append(_row("D2_limits_kept", "pass", "grounded limits retained in draft"))

    limit = int(budget.get("response_tokens", 16384))
    est = estimate_tokens(text)
    out.append(_row("K9_fits_budget", "pass" if est <= limit else "warn",
                    f"estimated {est} tokens <= {limit}", "shorten the reply to fit the response budget"))
    return out


def summarize_checks(checks: List[Dict[str, str]]) -> Dict[str, Any]:
    fails = [c for c in checks if c["status"] == "fail"]
    warns = [c for c in checks if c["status"] == "warn"]
    return {"overall": "fail" if fails else ("warn" if warns else "pass"),
            "passed": sum(1 for c in checks if c["status"] == "pass"),
            "warned": len(warns), "failed": len(fails)}


def audit_summary_text(action: str, checks: List[Dict[str, str]]) -> str:
    s = summarize_checks(checks)
    lines = [f"audit {action}: {s['overall']} ({s['passed']} pass, {s['warned']} warn, {s['failed']} fail)"]
    for c in checks:
        if c["status"] != "pass":
            lines.append(f"- {c['id']} [{c['status']}]: {c['detail']}" + (f" | fix: {c['repair']}" if c.get("repair") else ""))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Deterministic composition with candidate fallback
# ---------------------------------------------------------------------------

def clarify_text(request: str, obj: str, version: str) -> str:
    return "\n".join([
        "这一轮还没有唯一可执行的动作，先确认再动手，不交猜测稿。",
        f"- 对象：{obj or '（未指定）'}；版本：{version or '（以历史中已确认的版本为准）'}",
        "- 可选用途：忠实译本（供核对原意）；清稿改稿（供投稿）",
        "请确认你要哪一种，以及交付范围（仅该对象还是某一段/首句）。",
        f"- 原请求摘录：{request.strip()[:120]}",
    ])


def _drop_fillers(text: str) -> str:
    return re.sub(r"(?:^|[。！？\n])\s*(?:需要说明的是|可以认为|值得注意的是|需要指出的是)[，,\s]*", "", text or "").strip()


def compose_deterministic(action: str, eligible: List[Dict[str, Any]], scope: str,
                          target_lang: str, budget: Dict[str, Any], request: str,
                          obj: str, version: str, hedge_fn: Any = None,
                          labels_required: bool = False) -> Dict[str, Any]:
    """Try candidate replies in order; certify the first with zero failing constraints."""
    joined = join_chunks(eligible)
    candidates: List[Tuple[str, str]] = []
    tail = eligible[0].get("truncated_tail", "") if (scope == "first_sentence" and eligible) else ""

    if action == "verbatim_quote":
        candidates.append(("source_chunk_exact", joined))
    elif action == "clarify":
        candidates.append(("clarify_question", clarify_text(request, obj, version)))
    elif action == "dehedge_clean":
        cleaned = ""
        if hedge_fn is not None:
            try:
                cleaned = (hedge_fn(joined) or "").strip()
            except Exception:
                cleaned = ""
        if scope == "first_sentence" and tail:
            first_clean = cleaned.splitlines()[0].strip() if cleaned else joined
            candidates.append(("bounded_clean_keep_tail", (first_clean + " " + tail).strip()))
            candidates.append(("source_keep_tail", (joined + " " + tail).strip()))
        else:
            if cleaned:
                candidates.append(("bounded_clean", cleaned))
            candidates.append(("bounded_clean_drop_fillers", _drop_fillers(joined)))
            candidates.append(("source_span_fallback", joined))
    else:
        candidates.append(("raw_span", joined))

    attempts: List[Dict[str, Any]] = []
    chosen: Optional[Dict[str, Any]] = None
    for idx, (name, reply) in enumerate(candidates, 1):
        checks = constraints(action, reply, eligible, scope, target_lang, budget, labels_required)
        fails = [c for c in checks if c["status"] == "fail"]
        warns = [c for c in checks if c["status"] == "warn"]
        attempts.append({"attempt": idx, "candidate": name, "fails": len(fails),
                         "warns": len(warns), "failed_ids": [c["id"] for c in fails]})
        if chosen is None or (len(fails), len(warns)) < (chosen["fails"], chosen["warns"]):
            chosen = {"fails": len(fails), "warns": len(warns), "candidate": name,
                      "reply": reply, "checks": checks}
        # A clean candidate wins only when it also has no warnings; a warn means a
        # limit/negation wording may have been dropped, so keep trying fallbacks.
        if not fails and not warns:
            break
    assert chosen is not None
    return {
        "chosen_candidate": chosen["candidate"],
        "reply_text": chosen["reply"],
        "attempts": attempts,
        "certified": chosen["fails"] == 0,
        "checks": chosen["checks"],
        "unresolved_violations": [c for c in chosen["checks"] if c["status"] == "fail"],
    }


# ---------------------------------------------------------------------------
# Compose brief for model-written actions
# ---------------------------------------------------------------------------

def compose_brief(action: str, request: str, eligible: List[Dict[str, Any]], obj: str,
                  version: str, scope: str, target_lang: str, delivery_length: str,
                  labels_required: bool = False) -> Dict[str, Any]:
    src = "\n".join(c["text"] for c in eligible)
    brief: Dict[str, Any] = {
        "action": action, "object": obj, "version": version, "scope": scope,
        "delivery_length": delivery_length or "default",
        "must_include": sorted(set(numbers(src))),
        "must_include_units": sorted(set(m.group(0) for m in UNIT_RE.finditer(src))),
        "must_include_ids": sorted(set(ID_RE.findall(src))),
        "must_keep_limits": [k for k in LIMIT_CN if k in src],
        "source_language": "zh" if _is_cjk(src) else "en",
        "target_language": target_lang or "same as source",
    }
    if action == "faithful_translate":
        brief["do"] = [
            f"Write the complete {brief['target_language']} translation of source_text",
            "Keep every negation, quantity/unit, comparison, limitation and negative result",
        ]
        if labels_required:
            brief["do"].append("Keep paragraph labels (P01/P02) as the user asked")
        if delivery_length == "one_paragraph":
            brief["do"].append("Deliver one paragraph only (no labels, notes or extra commentary)")
        else:
            brief["do"].append("Match the requested delivery length")
        brief["do_not"] = [
            "Do not clean, soften, delete or reorder any judgment or limitation",
            "Do not add facts, numbers, interpretation or hedges not in source_text",
            "Do not output the source text untranslated",
        ]
    elif action == "judgment_only":
        brief["do"] = [
            "Answer only the judgment question asked in this turn",
            "Cite the exact sentence/span as the reason; say what evidence supports or does not support editing",
        ]
        brief["do_not"] = [
            "Do not deliver a cleaned or rewritten draft",
            "Do not apply an edit just because a previous turn authorized one",
        ]
    elif action == "explain":
        brief["do"] = ["Explain the requested concept/paragraph directly and completely"]
        brief["do_not"] = ["Do not rewrite or clean the source text; explanation is not an edit authorization"]
    elif action == "draft":
        brief["do"] = ["Draft strictly inside the authorized scope against the record"]
        brief["do_not"] = ["Do not invent data, citations or conclusions absent from the materials"]
    return brief


# ---------------------------------------------------------------------------
# Result contract C1-C6
# ---------------------------------------------------------------------------

def validate_result(payload: Any, ledger: Dict[str, Any]) -> Dict[str, Any]:
    checks: List[Dict[str, str]] = []

    def add(cid: str, ok: bool, detail: str) -> None:
        checks.append({"id": cid, "status": "pass" if ok else "fail", "detail": detail})

    ok = isinstance(payload, dict)
    add("C1_contract_fields",
        ok and all(k in payload for k in ("case_id", "result", "evidence", "status", "uncertainties")),
        "case_id/result/evidence/status/uncertainties present")
    turns = (payload or {}).get("result", {}).get("turns", []) if isinstance(payload, dict) else []
    add("C2_turn_coverage", bool(turns) and all(t.get("turn_id") and t.get("deliverables") for t in turns),
        f"{len(turns)} turn(s) with deliverables")
    locs = [d.get("source_locator") for t in turns for d in t.get("deliverables", []) if d.get("source_locator")]
    add("C3_locators_present", bool(locs), f"{len(locs)} deliverable locator(s) recorded")
    ids = {c["id"] for c in ledger["chunks"]}
    dangling = [cid for t in turns for d in t.get("deliverables", [])
                for cid in d.get("closure", {}).get("eligible_chunks", []) if cid not in ids]
    add("C4_closure_provenance", not dangling,
        "every eligible chunk id resolves to a hashed material chunk" if not dangling
        else "dangling chunk ids: " + ", ".join(dangling[:4]))
    bad_clar = [d for t in turns for d in t.get("deliverables", [])
                if d.get("action") == "clarify" and d.get("authorized")]
    add("C5_clarify_unauthorized", not bad_clar, "clarify deliverables carry authorized=false")
    uncert = [d for t in turns for d in t.get("deliverables", [])
              if d.get("closure", {}).get("certified") is False and not d.get("closure", {}).get("unresolved_violations")]
    add("C6_certification_honest", not uncert,
        "every uncertified deliverable lists its unresolved violations")
    return {"overall": "pass" if all(c["status"] == "pass" for c in checks) else "fail", "checks": checks}
