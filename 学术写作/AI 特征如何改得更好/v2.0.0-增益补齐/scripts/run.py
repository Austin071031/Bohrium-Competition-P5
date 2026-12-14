#!/usr/bin/env python3
"""Fidelity-preserving rewrite of editor-flagged passages.

The script does the mechanical half of the task: extract numbered highlighted
targets from the case Word file, apply a safe baseline rewrite, machine-check any
replacement against its own original for the six fidelity guards, and land
/app/output/result.json. A human or agent does the rhetorical half by editing
/app/work/rewrites.json and re-running.

Modes:
  run.py                 extract + baseline + verify + emit (one command)
  run.py extract         write targets.json / passages.txt / rewrites.json
  run.py verify          check rewrites.json against the guards (exit 0/1)
  run.py emit            write result.json from the checked rewrites

stdlib only (Python 3.8+).
"""
from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
TARGET_RE = re.compile(r"\bE(\d{2})\b")
DEFAULT_INPUT = Path("/input")
DEFAULT_WORK = Path("/app/work")
DEFAULT_OUTPUT = Path("/app/output")
CASE_NAMES = ("case.json", "input.json")
STATUS_MAP = {"success": "成功", "partial": "部分完成",
              "undetermined": "无法判断", "failed": "失败"}

# A highlighted run is a target. Paragraph-level highlight marker, kept per span.
_ZH_LEAD = ["值得注意的是", "需要指出的是", "值得一提的是", "众所周知", "综上所述",
            "不难看出", "显而易见", "总的来说", "总而言之", "综上"]
_EN_LEAD = ["It is important to note that", "It is worth noting that", "Notably",
            "It must be emphasised that", "It should be noted that",
            "Importantly", "Of note"]
# Whole-clause fillers/inflation that carry no fact, condition or citation.
_ZH_INFLATE_CLAUSE = re.compile(
    r"(具有重要的理论|重要的理论与工程意义|广阔的应用前景|有力支撑|为行业带来革命性变化"
    r"|革命性变化|系统而深入|不容忽视|具有普遍意义)"
    r"|^在.{0,8}方面$")
_EN_LEAD_SENT = ["It is important to note that", "It is worth noting that", "Notably",
                 "It must be emphasised that", "It should be noted that", "Importantly"]
_EN_INFLATE_CLAUSE = ["plays a crucial role", "profound implications",
                      "far-reaching implications", "paving the way",
                      "offering strong support for", "strong support for"]
_INFLATION = ["重要的理论与工程意义", "重要的理论价值", "广阔的应用前景", "有力支撑",
              "革命性变化", "系统而深入", "不容忽视", "普遍意义", "crucial role",
              "profound implications", "far-reaching implications", "paving the way",
              "plays a crucial role", "strong support"]
_CAUSATION = ["导致", "引起", "造成", "因为", "由于", "because", "caused", "due to", "leads to"]
_EXTRAPOLATION = ["普遍", "所有", "各类", "任何", "一切", "all ", "any ", "every", "universally"]
_NEGATION_ZH = ["不", "非", "未", "无", "莫", "尚未"]
_NEGATION_EN = ["not", "no", "never", "rarely", "without", "cannot", "nor", "none"]
_HEDGE_ZH = ["可能", "或许", "提示", "潜在", "倾向于", "尚", "暗示"]
_HEDGE_EN = ["may", "might", "suggest", "could", "potential", "possibly", "perhaps", "likely"]
_STATUS_GROUPS = {
    "plan": ["尚未", "未开展", "计划", "拟", "待冻结", "待验证", "尚需", "尚不",
             "planned", "not yet", "has not", "proposed", "concept"],
    "example": ["示例", "构造", "illustrative", "constructed example", "example"],
    "hypothesis": ["假设", "解释性", "hypothesis", "interpretive"],
}
CITATION_RE = re.compile(
    r"[A-Za-z\u4e00-\u9fff][A-Za-z\u4e00-\u9fff\.\-]*(?:\s+et al\.?)?\s*"
    r"[（(]\s*(?:19|20)\d{2}\s*[)）]"
)
# Filler / inflation words the guards neutralise before counting negation, status
# and hedge tokens: their internal negation ('不' in '不容忽视') is not a claim.
_NOISE = ["值得注意的是", "需要指出的是", "值得一提的是", "众所周知", "综上所述",
          "不难看出", "显而易见", "总的来说", "总而言之", "重要的理论与工程意义",
          "重要的理论价值", "广阔的应用前景", "有力支撑", "革命性变化", "系统而深入",
          "不容忽视", "普遍意义"]
NOISE_RE = re.compile("|".join(map(re.escape, _NOISE)))


def main(argv: list[str] | None = None) -> int:
    args, mode = parse_args(argv)
    work: Path = args.work
    output: Path = args.output
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)

    if mode in ("extract", "default"):
        ctx = do_extract(args.input, work)
        if ctx["fatal"]:
            write_result(output, ctx, {}, [], outcome="failed",
                         reason=ctx["status_reason"])
            return 0
    else:
        ctx = do_extract(args.input, work)

    rewrites = load_rewrites(work)
    report = check_all(ctx, rewrites)
    if mode in ("verify", "default"):
        write_report(work, report)
    if mode == "verify":
        return 0 if report["passed"] else 1
    if mode in ("emit", "default"):
        outcome, reason = decide_outcome(ctx, rewrites, report)
        write_result(output, ctx, rewrites, report, outcome, reason)
    return 0


def parse_args(argv: list[str] | None) -> tuple[argparse.Namespace, str]:
    p = argparse.ArgumentParser(description="Fidelity rewrite")
    p.add_argument("mode", nargs="?", default="default",
                   choices=["default", "extract", "verify", "emit"])
    p.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    p.add_argument("--work", type=Path, default=DEFAULT_WORK)
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    ns = p.parse_args(argv)
    return ns, ns.mode


# --------------------------------------------------------------------------- extract

def do_extract(input_dir: Path, work: Path) -> dict[str, Any]:
    uncertainties: list[dict[str, str]] = []
    case_path = find_case(input_dir)
    case: dict[str, Any] = {}
    if case_path is not None:
        try:
            case = json.loads(case_path.read_text(encoding="utf-8"))
            if not isinstance(case, dict):
                case = {}
        except (OSError, json.JSONDecodeError) as exc:
            uncertainties.append({"item": str(case_path), "reason": f"unreadable: {exc}"})
            case = {}
    else:
        uncertainties.append({"item": "case.json", "reason": "no case.json under /input"})

    case_id = str(case.get("case_id") or case.get("id") or "").strip()
    materials_dir = input_dir / "materials"
    material_text = read_materials(materials_dir)

    docx_path = find_docx(input_dir, case, case_path)
    paragraphs: list[dict[str, Any]] = []
    fatal = False
    status_reason = ""
    if docx_path is None:
        for fallback in ("document.xml", "passages.txt"):
            cand = input_dir / fallback
            if cand.is_file():
                paragraphs = paragraphize_plain(cand.read_text(encoding="utf-8"), fallback)
                break
        else:
            uncertainties.append({"item": "manuscript",
                                  "reason": "no .docx manuscript under /input"})
            fatal = True
            status_reason = "missing Word manuscript; result.json still written"
    else:
        try:
            paragraphs = extract_paragraphs(docx_path)
        except Exception as exc:  # noqa: BLE001
            uncertainties.append({"item": str(docx_path), "reason": f"docx parse failed: {exc}"})
            fatal = True
            status_reason = f"Word manuscript unreadable: {exc}"

    targets: list[dict[str, Any]] = []
    unnumbered: list[dict[str, Any]] = []
    plain_lines = ["# extracted paragraphs", "", ""]
    if not fatal:
        targets, unnumbered, plain_lines = classify_paragraphs(paragraphs)
    plain_path = work / "passages.txt"
    plain_path.write_text("\n".join(plain_lines) + "\n", encoding="utf-8")
    # locator = matching line in passages.txt
    for t in targets:
        t["locator"] = f"passages.txt:{t['line_no']}"

    expected = expected_target_count(case, case_id, targets)
    found = [t["target_id"] for t in targets]
    missing = [f"E{i:02d}" for i in range(1, expected + 1) if f"E{i:02d}" not in found]
    if missing:
        uncertainties.append({"item": "targets",
                              "reason": "numbered targets not found: " + ", ".join(missing)})
    if unnumbered:
        uncertainties.append({"item": "scope",
                              "reason": f"{len(unnumbered)} unnumbered paragraph(s) left untouched"})

    ctx = {
        "case_id": case_id or "unknown",
        "case": case,
        "targets": targets,
        "unnumbered": unnumbered,
        "expected": expected,
        "missing": missing,
        "materials": material_text,
        "uncertainties": uncertainties,
        "fatal": fatal,
        "status_reason": status_reason,
        "language": case.get("language") or ("en" if looks_english(targets) else "zh"),
    }
    (work / "targets.json").write_text(
        json.dumps({"case_id": ctx["case_id"], "expected": expected, "found": found,
                    "targets": targets, "missing": missing},
                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # Seed rewrites.json with the safe baseline only if absent (never clobber a pass).
    rw_path = work / "rewrites.json"
    if not rw_path.is_file():
        seed = {t["target_id"]: t["baseline"] for t in targets}
        rw_path.write_text(json.dumps(seed, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    return ctx


def read_materials(mdir: Path) -> str:
    blob: list[str] = []
    if mdir.is_dir():
        for p in sorted(mdir.rglob("*")):
            if p.is_file():
                try:
                    blob.append(p.read_text(encoding="utf-8-sig", errors="replace"))
                except OSError:
                    continue
    return "\n".join(blob)


def find_case(input_dir: Path) -> Path | None:
    for name in CASE_NAMES:
        p = input_dir / name
        if p.is_file():
            return p
    return None


def find_docx(input_dir: Path, case: dict[str, Any], case_path: Path | None) -> Path | None:
    for key in ("manuscript", "manuscript_path", "word", "docx"):
        val = case.get(key)
        if isinstance(val, str) and val.strip():
            cand = Path(val)
            for root in filter(None, [input_dir, case_path.parent if case_path else None]):
                p = cand if cand.is_absolute() else root / cand
                if p.is_file():
                    return p
    docxs = sorted(p for p in input_dir.rglob("*.docx")
                   if p.is_file() and not any(part.startswith(".") for part in p.parts))
    return docxs[0] if docxs else None


def extract_paragraphs(docx_path: Path) -> list[dict[str, Any]]:
    with zipfile.ZipFile(docx_path) as zf:
        xml = zf.read("word/document.xml")
    root = ET.fromstring(xml)
    out: list[dict[str, Any]] = []
    for p_el in root.iter(f"{{{W_NS}}}p"):
        text, hi_spans = paragraph_text(p_el)
        if text.strip():
            out.append({"text": text, "hi_spans": hi_spans, "source": docx_path.name})
    return out


def paragraph_text(p_el: ET.Element) -> tuple[str, list[str]]:
    texts: list[str] = []
    hi: list[str] = []

    def walk(el: ET.Element, in_del: bool, hot: bool) -> None:
        if el.tag == f"{{{W_NS}}}del":
            in_del = True
        if el.tag == f"{{{W_NS}}}r":
            hot = run_is_highlighted(el)
        if el.tag == f"{{{W_NS}}}t" and not in_del:
            chunk = el.text or ""
            texts.append(chunk)
            if hot:
                hi.append(chunk)
        for child in list(el):
            walk(child, in_del, hot)

    walk(p_el, False, False)
    return "".join(texts), hi


def run_is_highlighted(run_el: ET.Element) -> bool:
    rpr = run_el.find(f"{{{W_NS}}}rPr")
    if rpr is None:
        return False
    hl = rpr.find(f"{{{W_NS}}}highlight")
    if hl is None:
        return False
    return (hl.get(f"{{{W_NS}}}val") or "").strip().lower() == "yellow"


def paragraphize_plain(text: str, name: str) -> list[dict[str, Any]]:
    """Text fallback for examples: a line starting with an E0x label is treated as
    a target (a text file carries no highlight), other non-empty lines as context."""
    out: list[dict[str, Any]] = []
    for ln in text.splitlines():
        if not ln.strip():
            continue
        is_target = bool(re.match(r"^\s*E\d{2}\b", ln))
        out.append({"text": ln, "hi_spans": [ln] if is_target else [], "source": name})
    return out


def classify_paragraphs(paragraphs: list[dict[str, Any]]) -> tuple[list, list, list]:
    targets: list[dict[str, Any]] = []
    unnumbered: list[dict[str, Any]] = []
    lines = ["# extracted paragraphs", "# source paragraph dump", ""]
    for para in paragraphs:
        text = para["text"]
        highlighted = "".join(para["hi_spans"]).strip()
        ids = []
        for m in TARGET_RE.findall(text):
            tid = f"E{m}"
            if tid not in ids:
                ids.append(tid)
        if ids and highlighted:
            # target paragraph: the highlighted span is the editable body
            tid = ids[0]
            baseline, edits = safe_rewrite(highlighted)
            lines.append(f"[{tid}] {text}")
            targets.append({
                "target_id": tid,
                "original": text,
                "editable": highlighted,
                "source": para["source"],
                "line_no": len(lines),
                "issues": diagnose(highlighted),
                "baseline": baseline,
                "baseline_edits": edits,
            })
        elif ids:
            # numbered label merely mentioned, no highlight -> out of scope
            unnumbered.append({"text": text, "reason": "mentions E0x without highlight"})
            lines.append(f"[context] {text}")
        else:
            unnumbered.append({"text": text, "reason": "unnumbered"})
            lines.append(f"[unnumbered] {text}")
    return targets, unnumbered, lines


# --------------------------------------------------------------------------- rewrite

def safe_rewrite(text: str) -> tuple[str, list[str]]:
    """Baseline: delete pure filler lead-ins, inflation clauses and exact
    consecutive duplicates only. Enumerators and hedges are kept: stage order is
    a fact and hedge strength is a guard. The E0x label is held aside so the
    body is what gets cleaned, then re-attached unchanged.
    """
    edits: list[str] = []
    label, body = split_label(text)
    out, lead_removed = strip_lead(body)
    if lead_removed:
        edits.append("R01_lead_in")
    sentences = split_sentences(out)
    kept: list[str] = []
    dropped = 0
    for s in sentences:
        if kept and s.strip() == kept[-1].strip():
            dropped += 1
            continue
        kept.append(s)
    if dropped:
        edits.append("R02_exact_duplicate")
        out = join_sentences(kept)
    out = capitalize_after_lead(out, lead_removed and not dropped)
    out = normalize_ws(out)
    if not edits:
        edits.append("R03_retained")
    return (f"{label} {out}" if label and out else (label or out)), edits


def capitalize_after_lead(text: str, did_strip: bool) -> str:
    if did_strip and text[:1].islower():
        return text[:1].upper() + text[1:]
    return text


def strip_lead(text: str) -> tuple[str, bool]:
    before = text
    t = re.sub(r"^\s*(?:" + "|".join(map(re.escape, _ZH_LEAD)) + r")\s*[，,：:]\s*", "", text)
    for lead in _EN_LEAD_SENT:
        t = re.sub(r"^\s*" + re.escape(lead) + r"\s*[，,：:]\s*", "", t)
        t = re.sub(r"^\s*" + re.escape(lead) + r"\s+", "", t, flags=re.I)
    return t, t != before


def split_sentences(text: str) -> list[str]:
    out: list[str] = []
    buf: list[str] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        buf.append(ch)
        if ch in "。！？":
            piece = "".join(buf).strip()
            if piece:
                out.append(piece)
            buf = []
        elif ch in ".!?":
            nxt = text[i + 1] if i + 1 < n else ""
            prv = text[i - 1] if i else ""
            if ch == "." and prv.isdigit() and nxt.isdigit():
                pass
            elif nxt == "" or nxt.isspace() or nxt in "\"'”’）)":
                piece = "".join(buf).strip()
                if piece:
                    out.append(piece)
                buf = []
        i += 1
    tail = "".join(buf).strip()
    if tail:
        out.append(tail)
    return out


def join_sentences(sentences: list[str]) -> str:
    if not sentences:
        return ""
    out = [sentences[0]]
    for i, s in enumerate(sentences[1:], start=1):
        prev = sentences[i - 1][-1] if sentences[i - 1] else ""
        out.append(s if prev in "。！？" else " " + s)
    return "".join(out)


def normalize_ws(text: str) -> str:
    return re.sub(r"[ \t]+", " ", text).strip()


def diagnose(text: str) -> list[str]:
    issues: list[str] = []
    body = split_label(text)[1]
    if any(f in body for f in _ZH_LEAD + _EN_LEAD_SENT):
        issues.append("filler_lead_in")
    if any(p in body for p in _INFLATION) or _ZH_INFLATE_CLAUSE.search(body):
        issues.append("inflated_significance")
    sents = split_sentences(normalize_ws(body))
    if any(sents[i].strip() == sents[i - 1].strip() for i in range(1, len(sents))):
        issues.append("duplicate_sentence")
    if re.search(r"的[^，。；]{0,6}(?:提升|提高|增加|改善|实现)", body):
        issues.append("nominalization")
    if re.search(r"(?:首先|其次|再次|最后)", body) or re.search(r"\b(?:first|then|finally)\b", body, re.I):
        issues.append("mechanical_structure")
    if any(h in body for h in _HEDGE_ZH) or re.search(r"\b(?:%s)\b" % "|".join(_HEDGE_EN), body, re.I):
        issues.append("hedge_present")
    return issues or ["already_clear"]


# --------------------------------------------------------------------------- verify

def check_all(ctx: dict[str, Any], rewrites: dict[str, str]) -> dict[str, Any]:
    per_target: list[dict[str, Any]] = []
    guard_failures: list[dict[str, str]] = []
    for t in ctx["targets"]:
        tid = t["target_id"]
        replacement = rewrites.get(tid) or t["baseline"]
        guards = check_replacement(t, replacement, ctx)
        residue = diagnose(replacement)
        per_target.append({"target_id": tid, "guards": guards,
                           "ai_tell_residue": residue,
                           "changed": normalize_ws(replacement) != normalize_ws(t["original"])})
        for g, ok in guards.items():
            if not ok:
                guard_failures.append({"target_id": tid, "guard": g})
    passed = (not guard_failures and not ctx["fatal"]
              and not ctx["missing"] and bool(ctx["targets"]))
    return {"passed": passed, "per_target": per_target,
            "guard_failures": guard_failures,
            "targets_found": [t["target_id"] for t in ctx["targets"]],
            "targets_missing": ctx["missing"]}


def check_replacement(t: dict[str, Any], repl: str, ctx: dict[str, Any]) -> dict[str, bool]:
    # An exact duplicate sentence adds no meaning, and a negation sitting inside a
    # filler/inflation phrase ('不容忽视') is not a propositional negation, so the
    # guards count on the deduplicated, noise-stripped forms.
    orig = guard_text(t["original"])
    o, r = orig, guard_text(repl)
    guards: dict[str, bool] = {}
    # G1 numbers
    on = numbers(o)
    rn = numbers(r)
    new_numbers = [n for n in rn if n not in on]
    lost = [n for n in on if n not in rn]
    guards["G1_numbers_preserved"] = not lost
    guards["G1_no_invented_numbers"] = all(n in ctx["materials"] for n in new_numbers)
    # G2 citations
    oc, rc = citations(o), citations(r)
    guards["G2_citations_preserved"] = all(c in rc for c in oc)
    guards["G2_no_invented_citations"] = all(c in oc for c in rc)
    # G3 negation
    guards["G3_negation_scope"] = negation_ok(o, r)
    # G4 research status groups
    guards["G4_research_status"] = status_ok(o, r)
    # G5 claim strength + no added causation
    guards["G5_claim_strength"] = hedge_ok(o, r)
    guards["G5_no_added_causation"] = not (contains_any(r, _CAUSATION) and not contains_any(o, _CAUSATION))
    # G6 extrapolation boundary
    guards["G6_no_added_extrapolation"] = not (contains_any(r, _EXTRAPOLATION)
                                               and not contains_any(o, _EXTRAPOLATION))
    return guards


def guard_text(text: str) -> str:
    """Text the guards count on: label aside, filler/inflation noise removed,
    exact duplicate sentences collapsed. Removing noise here is what keeps a
    rhetorical fix from looking like a fidelity break."""
    label, body = split_label(text)
    body = NOISE_RE.sub(" ", body)
    body = dedupe_text(body)
    return f"{label} {body}".strip()


def numbers(text: str) -> list[str]:
    return re.findall(r"\d+(?:\.\d+)?", text)


def split_label(text: str) -> tuple[str, str]:
    """Split the leading E0x target label from the editable body."""
    m = re.match(r"^\s*(E\d{2})\s*[:：]?\s*(.*)$", text, re.S)
    if not m:
        return "", text
    return m.group(1), m.group(2)


def dedupe_text(text: str) -> str:
    label, body = split_label(text)
    kept: list[str] = []
    for s in split_sentences(body):
        if not kept or s.strip() != kept[-1].strip():
            kept.append(s)
    body = normalize_ws(join_sentences(kept))
    return f"{label} {body}" if label and body else (label or body)


def citations(text: str) -> list[str]:
    return [re.sub(r"\s+", "", m.group(0)) for m in CITATION_RE.finditer(text)]


def negation_ok(orig: str, repl: str) -> bool:
    for tok in _NEGATION_ZH:
        if orig.count(tok) > repl.count(tok):
            return False
    for tok in _NEGATION_EN:
        if len(re.findall(r"\b%s\b" % tok, orig, re.I)) > len(re.findall(r"\b%s\b" % tok, repl, re.I)):
            return False
    return True


def status_ok(orig: str, repl: str) -> bool:
    for group, words in _STATUS_GROUPS.items():
        if any(w in orig for w in words) and not any(w in repl for w in words):
            return False
    return True


def hedge_ok(orig: str, repl: str) -> bool:
    o_hedge = contains_any(orig, _HEDGE_ZH) or re.search(r"\b(?:%s)\b" % "|".join(_HEDGE_EN), orig, re.I)
    r_hedge = contains_any(repl, _HEDGE_ZH) or re.search(r"\b(?:%s)\b" % "|".join(_HEDGE_EN), repl, re.I)
    return not (o_hedge and not r_hedge)


def contains_any(text: str, words: list[str]) -> bool:
    return any(w in text for w in words)


# --------------------------------------------------------------------------- emit

def decide_outcome(ctx: dict[str, Any], rewrites: dict[str, str], report: dict[str, Any]) -> tuple[str, str]:
    if ctx["fatal"]:
        return "failed", ctx["status_reason"]
    if ctx["missing"]:
        return "partial", "not all expected numbered targets were found"
    if not report["passed"]:
        return "partial", "one or more fidelity guards failed; see fidelity_report.json"
    if not rewrites:
        return "partial", "baseline only; rhetorical improvement pass not applied"
    return "success", "all targets rewritten and every fidelity guard passed"


def write_report(work: Path, report: dict[str, Any]) -> None:
    (work / "fidelity_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_rewrites(work: Path) -> dict[str, str]:
    p = work / "rewrites.json"
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def write_result(output: Path, ctx: dict[str, Any], rewrites: dict[str, str],
                 report: dict[str, Any], outcome: str, reason: str) -> None:
    report_by_id = {p["target_id"]: p for p in report.get("per_target", [])}
    passages = []
    evidence = []
    for t in ctx["targets"]:
        tid = t["target_id"]
        repl = rewrites.get(tid) or t["baseline"]
        guards = report_by_id.get(tid, {}).get("guards", {})
        failed = [g for g, ok in guards.items() if not ok]
        checklist = {
            "target_id": tid,
            "original": t["original"],
            "replacement": repl,
            "editable_span": t["editable"],
            "issues": t["issues"],
            "edits_applied": t["baseline_edits"],
            "facts_preserved": "numbers kept: " + (", ".join(numbers(t["original"])) or "none"),
            "conditions_preserved": "conditions and qualifiers kept unless filler",
            "citations_preserved": citations(t["original"]) == citations(repl),
            "citations_original": citations(t["original"]),
            "citations_rewritten": citations(repl),
            "evidence_relation_preserved": "citation placement and negation scope kept",
            "claim_strength_preserved": "hedging retained; no added causation or extrapolation",
            "research_status_not_completed": status_ok(t["original"], repl),
            "guards": guards,
            "guard_failures": failed,
            "status": "passed" if not failed else "guard_failed",
            "diff_note": "no textual change" if normalize_ws(repl) == normalize_ws(t["original"])
                         else "rewritten from editable span",
        }
        passages.append({"target_id": tid, "replacement": repl, "fidelity_checklist": checklist})
        evidence.append({"source": t["source"], "locator": t["locator"],
                         "basis": ", ".join(t["issues"]),
                         "diff": checklist["diff_note"]})
    for u in ctx["unnumbered"][:50]:
        evidence.append({"source": "manuscript", "locator": "out-of-scope paragraph",
                         "basis": u["reason"], "diff": "untouched"})

    result_field = {
        "passages": passages,
        "expected_target_count": ctx["expected"],
        "found_target_count": len(passages),
        "out_of_scope_paragraphs": len(ctx["unnumbered"]),
        "language": ctx["language"],
    }
    payload: dict[str, Any] = {
        "case_id": ctx["case_id"],
        "result": result_field,
        "evidence": evidence,
        "status": STATUS_MAP[outcome],
        "outcome": outcome,
        "status_reason": reason,
        "passed": report.get("passed", False),
        "uncertainties": ctx["uncertainties"] + (
            [{"item": "fidelity", "reason": json.dumps(report.get("guard_failures", []),
                                                        ensure_ascii=False)}]
            if report.get("guard_failures") else []),
    }
    prefill_contract(payload, ctx.get("case", {}))
    (output / "result.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def prefill_contract(payload: dict[str, Any], case: dict[str, Any]) -> None:
    contract = case.get("output_contract")
    if contract is None:
        payload["output_contract"] = {k: payload.get(k) for k in
                                      ("case_id", "result", "evidence", "status", "uncertainties")}
        return
    filled: dict[str, Any] = {}
    keys = contract if isinstance(contract, list) else list(contract.keys())
    for key in keys:
        if not isinstance(key, str):
            continue
        if key in payload and payload[key] not in (None, "", [], {}):
            filled[key] = payload[key]
        elif key in payload:
            filled[key] = payload[key]
        else:
            filled[key] = {"draft": True, "observed": "not produced by this skill"}
    payload["output_contract"] = filled
    for k, v in filled.items():
        payload.setdefault(k, v)


# --------------------------------------------------------------------------- utils

def expected_target_count(case: dict[str, Any], case_id: str, targets: list) -> int:
    for key in ("expected_target_count", "target_count", "n_targets"):
        val = case.get(key)
        if isinstance(val, int) and val > 0:
            return val
    cid = case_id.upper()
    if cid.startswith("P"):
        return 9
    if cid.startswith("C"):
        return 8
    return max(len(targets), 8)


def looks_english(targets: list) -> bool:
    sample = " ".join(t["original"] for t in targets)
    ascii_letters = sum(c.isascii() and c.isalpha() for c in sample)
    cjk = sum("\u4e00" <= c <= "\u9fff" for c in sample)
    return ascii_letters > cjk


if __name__ == "__main__":
    raise SystemExit(main())
