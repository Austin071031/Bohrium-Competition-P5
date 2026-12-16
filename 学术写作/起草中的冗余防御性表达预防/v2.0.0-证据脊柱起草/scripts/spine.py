#!/usr/bin/env python3
"""Evidence spine: turn case materials into typed, anchored discourse units.

The spine is the single source of truth for drafting. Every claim keeps its
source status, a verbatim anchor set (numbers, confidence intervals, p-values),
its modality words, and the rhetorical role it plays in the discussion:

  primary   -- point estimates and comparisons
  stage     -- stage/phase results (multi-stage studies)
  negative  -- negative results (must keep negative polarity)
  mechanism -- hedged mechanistic statements (must keep hedging)
  design    -- randomisation, allocation, blinding, subjects/batches
  method    -- culture, assay, sampling, statistics
  boundary  -- applicability limits / non-random design boundaries
  scale     -- scale-up / replication scope
  power     -- statistical power effect range
  open      -- unverified questions (must stay open questions)
  future    -- next steps / recommendations
  support   -- optional background facts used only to stay in word range
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

FACT = "fact"
BOUNDARY = "boundary"
NEGATIVE = "negative"
UNVERIFIED = "unverified"
FUTURE = "future"

STATUS_MAP = {
    "established": FACT, "fact": FACT, "facts": FACT, "verified": FACT, "recorded": FACT,
    "finding": FACT, "findings": FACT, "reported": FACT, "observation": FACT,
    "observations": FACT, "established_fact": FACT, "confirmed": FACT, "result": FACT,
    "results": FACT, "research_fact": FACT, "研究事实": FACT, "已确认": FACT,
    "已报告": FACT, "观察": FACT, "结果": FACT, "事实": FACT, "阳性结果": FACT,
    "design_boundary": BOUNDARY, "boundary": BOUNDARY, "boundaries": BOUNDARY,
    "limitation": BOUNDARY, "limitations": BOUNDARY, "limit": BOUNDARY, "limits": BOUNDARY,
    "constraint": BOUNDARY, "constraints": BOUNDARY, "recorded_limitation": BOUNDARY,
    "scope": BOUNDARY, "design_limit": BOUNDARY, "study_boundary": BOUNDARY,
    "设计边界": BOUNDARY, "真实限制": BOUNDARY, "限制": BOUNDARY, "局限性": BOUNDARY,
    "适用范围": BOUNDARY, "研究边界": BOUNDARY, "边界": BOUNDARY, "结论范围": BOUNDARY,
    "negative_result": NEGATIVE, "negative": NEGATIVE, "negative_results": NEGATIVE,
    "negatives": NEGATIVE, "null_result": NEGATIVE, "null": NEGATIVE,
    "negative_finding": NEGATIVE, "阴性结果": NEGATIVE, "阴性": NEGATIVE, "零结果": NEGATIVE,
    "unverified": UNVERIFIED, "to_verify": UNVERIFIED, "to-verify": UNVERIFIED,
    "hypothesis": UNVERIFIED, "question": UNVERIFIED, "questions": UNVERIFIED,
    "pending": UNVERIFIED, "open": UNVERIFIED, "open_question": UNVERIFIED,
    "open_questions": UNVERIFIED, "unresolved": UNVERIFIED,
    "待核实": UNVERIFIED, "待核实问题": UNVERIFIED, "待核实项": UNVERIFIED,
    "假设": UNVERIFIED, "存疑": UNVERIFIED, "待确认": UNVERIFIED, "未证实": UNVERIFIED,
    "future": FUTURE, "future_work": FUTURE, "future-work": FUTURE,
    "future_works": FUTURE, "recommendation": FUTURE, "recommendations": FUTURE,
    "future_recommendation": FUTURE, "next_step": FUTURE, "next_steps": FUTURE,
    "follow_up": FUTURE, "next_work": FUTURE, "future_direction": FUTURE,
    "建议": FUTURE, "未来建议": FUTURE, "后续": FUTURE, "后续工作": FUTURE,
    "下一步": FUTURE, "展望": FUTURE, "未来": FUTURE,
}

# Translation of common evidence.json field labels into readable Chinese/English.
FIELD_LABELS_ZH = {
    "design": "研究设计", "type": "分组方式", "sites": "研究中心与批次", "site": "中心与批次",
    "culture": "培养条件", "assay": "检测方法", "sampling": "取样安排",
    "statistics": "统计方法", "note": "分组说明", "setting": "研究场所",
    "population": "研究人群", "sample": "样本", "samples": "样本",
    "sample_size": "样本量", "participants": "受试者", "intervention": "干预措施",
    "control": "对照条件", "outcome": "结局指标", "outcomes": "结局指标",
    "primary_outcome": "主要结局", "secondary_outcome": "次要结局",
    "randomization": "随机化", "allocation": "分配方式", "blinding": "设盲",
    "follow_up": "随访", "duration": "观察时长", "measure": "测量指标",
    "measurement": "测量方法", "qc": "质量控制", "quality_control": "质量控制",
    "scale_up": "放大验证范围", "scale": "放大验证范围", "limitations": "研究限制",
    "limits": "研究限制", "power": "检验效能", "stage": "阶段", "arms": "分组",
    "timepoints": "时间点", "endpoint": "终点", "endpoints": "终点",
}

ROLE_OF_LABEL = {
    "design": "design", "type": "design", "sites": "design", "site": "design",
    "note": "design", "randomization": "design", "allocation": "design",
    "blinding": "design", "sample": "design", "samples": "design",
    "sample_size": "design", "participants": "design", "population": "design",
    "arms": "design", "culture": "method", "assay": "method", "sampling": "method",
    "statistics": "method", "measure": "method", "measurement": "method",
    "qc": "support", "quality_control": "support", "outcome": "support",
    "outcomes": "support", "primary_outcome": "primary", "secondary_outcome": "negative",
    "scale_up": "scale", "scale": "scale", "limitations": "boundary",
    "limits": "boundary", "power": "power", "stage": "stage",
    "independent_validation": "stage", "validation": "stage", "stage_result": "stage",
    "phase_1": "stage", "phase_2": "stage",
    "follow_up": "future", "future": "future", "future_work": "future",
    "open": "open", "open_question": "open", "open_questions": "open",
    "mechanism": "mechanism", "negative": "negative", "negative_result": "negative",
}

SKIP_NAMES = {"case.json", "input.json", "task.md", "config.json",
              "task-instruction.txt", "output-requirements.md"}
TEXT_SUFFIX = {".md", ".txt", ".csv", ".tsv", ".json", ".bib", ".tex"}
MACHINE_KEYS = {"case_id", "question_id", "case_version", "task", "output_mode",
                "network", "source", "material_base", "materials", "metadata",
                "study", "title", "note", "notes", "citation", "license", "disclaimer",
                "comment", "id", "name", "date", "label", "unit", "units"}

# ---------------------------------------------------------------------------
# text utilities
# ---------------------------------------------------------------------------

STOP_CHARS = set("的了是在和与及或等之其中可为以对从由将把被而非但也就都且至关于并同时其该此这那所者已不无有着过吗呢啊吧个一种们")

HEDGE_RE = re.compile(
    r"可能|或许|也许|提示|似|倾向|大致|部分|与.{0,14}有关|有待|尚不|尚不能|may|might|could|"
    r"suggest|appears?|likely|potentially|partly|partially|is associated", re.I)

DEFECT_RE = re.compile(
    r"未被?控制|未控制|未报告|未测量|未记录为|存在缺陷|存在不足|设计缺陷|方法缺陷|"
    r"failed to|did not control|did not report|was not measured|a flaw|a defect|"
    r"未被纳入|未考虑|遗漏", re.I)

NEGATIVE_RE = re.compile(
    r"未达到显著|未达显著|未达到统计|不显著|无显著|未见显著|没有显著|未观察到显著|"
    r"无统计学|并未显著|差异不显著|无差异|did not reach significance|"
    r"not significant|no significant|null result|did not differ significantly", re.I)

NEG_POLARITY = re.compile(
    r"未达到显著|未达显著|未达到统计|不显著|无显著|未见显著|没有显著|未观察到显著|"
    r"无统计学|并未显著|did not reach|not significant|no significant|did not differ", re.I)

SCALE_RE = re.compile(
    r"放大|中试|规模|罐|产业化|量产|pilot|scale[- ]?up|large[- ]?scale|"
    r"尚未在更大|尚未.{0,8}重复|跨厂重复|独立.{0,6}验证|工厂|生产基地", re.I)

POWER_RE = re.compile(
    r"功效|检验效能|统计效能|效应范围|可检出|最小可检测|power\b|effect size|detectable", re.I)

MECHANISM_RE = re.compile(
    r"机制|原因|归因|源于|介导|驱动|解释|可能.{0,24}(?:与|由|来自|取决于)|"
    r"与.{0,16}有关|有关联|相关|提示|mechanism|attribut|may (?:be|reflect|depend|arise)|"
    r"might (?:be|reflect|depend)|due to|could reflect|associated with", re.I)

STAGE_RE = re.compile(r"阶段|第一阶段|第二阶段|第一阶段|phase\s*[12]|stage\s*[12]|step\s*[12]|两步|两阶段", re.I)

DESIGN_RE = re.compile(
    r"随机|设盲|盲法|对照|批次|分组|按顺序|分配|样本|受试者|纳入|中心|设计|"
    r"平行|交叉|前瞻|回顾|队列|随机化|random|blind|batch|participant|"
    r"sample size|allocation|controlled|cohort|cross-over", re.I)

METHOD_RE = re.compile(
    r"测定|检测|取样|时间点|统计|检验|色谱|干重|培养|菌株|条件|°C|℃|pH|"
    r"问卷|量表|采血|测序|随访|assay|measured|sampling|statistic|culture|"
    r"incubat|questionnaire|sequenc", re.I)

NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
UNIT = (r"(?:%|mg/L|g/L|kg|mg|µg|μg|ng|mL|ml|L|h|min|s|°C|℃|天|周|月|年|倍|例|名|人|批|"
        r"个|点|阶段|mM|µM|μM|mmol|μmol|µmol|U/L|IU/L)")
SPAN_RE = re.compile(
    r"\d+(?:\.\d+)?(?:\s*[–—\-~～至到]\s*\d+(?:\.\d+)?)?\s*" + UNIT +
    r"|\d+\.\d+|(?i:\bp\s*[=<>≤≥]\s*0?\.\d+)|(?i:\bn\s*=\s*\d+)")
CI_PAREN_RE = re.compile(r"[（(][^（）()]*?(?:CI|置信区间|confidence interval|±)[^（）()]*?[）)]", re.I)
CI_SPEC_RE = re.compile(
    r"(?:95%\s*CI|95%\s*置信区间|CI|置信区间|confidence interval)\s*[:：]?\s*"
    r"([0-9]+(?:\.[0-9]+)?)\s*(?:[–—\-~～至到,]|to)\s*([0-9]+(?:\.[0-9]+)?)", re.I)

SENT_SPLIT = re.compile(r"(?<=[。！？!?；;])\s*")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def normalize(text: str) -> str:
    text = re.sub(r"\s+", "", text).lower()
    text = re.sub(r"[–—－]", "-", text)
    return text


def clean_text(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^\s*[-*+]\s*", "", text)
    text = re.sub(r"^\s*\d+[.、)]\s*", "", text)
    return text.strip().strip(";； ")


def as_sentence(text: str, lang: str) -> str:
    stripped = text.strip()
    if not stripped:
        return ""
    if lang == "zh":
        return stripped if stripped.endswith(("。", "！", "？", "；", ".", "?", "!")) else stripped + "。"
    stripped = stripped[0].upper() + stripped[1:]
    return stripped if stripped.endswith((".", "?", "!", ";")) else stripped + "."


def sig_tokens(text: str) -> set[str]:
    """Latin words length>=3 (plural stripped) plus CJK bigrams with stop chars filtered."""
    words = {w.lower() for w in re.findall(r"[A-Za-z]{3,}", text)}
    words |= {w[:-1] for w in words if w.endswith("s") and len(w) > 3}
    tokens = set(words)
    chars = re.findall(r"[\u4e00-\u9fff]", text)
    for i in range(len(chars) - 1):
        a, b = chars[i], chars[i + 1]
        if a in STOP_CHARS and b in STOP_CHARS:
            continue
        if a in "的了着过" or b in "的了着过":
            continue
        tokens.add(a + b)
    return tokens


def token_overlap(a: str, b: str) -> float:
    ta, tb = sig_tokens(a), sig_tokens(b)
    if not ta or not tb:
        return 0.0
    inter = len(ta & tb)
    return inter / min(len(ta), len(tb))


def number_values(text: str) -> set[str]:
    vals: set[str] = set()
    for m in NUMBER_RE.finditer(text):
        raw = m.group(0)
        if raw.endswith("."):
            raw = raw[:-1]
        if raw.startswith("0."):
            raw = raw[1:]
        vals.add(raw)
    return vals


def protected_spans(text: str) -> list[str]:
    spans: list[str] = []
    for rx in (CI_PAREN_RE, SPAN_RE):
        for m in rx.finditer(text):
            span = re.sub(r"\s+", " ", m.group(0)).strip()
            if span and span not in spans:
                spans.append(span)
    return spans


def ci_specs(text: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for m in CI_SPEC_RE.finditer(text):
        lo, hi = m.group(1), m.group(2)
        if lo.startswith("0."):
            lo = lo[1:]
        if hi.startswith("0."):
            hi = hi[1:]
        out.append((lo, hi))
    return out


def hedges(text: str) -> list[str]:
    return sorted({m.group(0) for m in HEDGE_RE.finditer(text)})


def is_question(text: str) -> bool:
    return text.rstrip().endswith(("？", "?")) or bool(
        re.search(r"会不会|是否|能否|有没有|why\b|whether\b|how\b|what\b", text, re.I))


# ---------------------------------------------------------------------------
# case and material reading
# ---------------------------------------------------------------------------

def load_case(input_dir: Path) -> tuple[dict[str, Any], Path | None, str | None]:
    for name in ("case.json", "input.json"):
        path = input_dir / name
        if path.is_file():
            try:
                data = json.loads(read_text(path))
            except json.JSONDecodeError as exc:
                return {}, path, f"{name} could not be parsed: {exc}"
            return (data if isinstance(data, dict) else {"_raw": data}), path, None
    return {}, None, "case.json / input.json not found"


def task_text_of(case: dict[str, Any], input_dir: Path) -> str:
    chunks: list[str] = []
    for key in ("task", "instruction", "prompt", "brief", "question"):
        value = case.get(key)
        if isinstance(value, str) and value.strip():
            chunks.append(value.strip())
    for name in ("task.md", "task-instruction.txt", "instruction.md", "output-requirements.md"):
        path = input_dir / name
        if path.is_file():
            chunks.append(read_text(path).strip())
    return "\n".join(chunks)


def case_id_of(case: dict[str, Any]) -> tuple[str, bool]:
    for key in ("case_id", "caseId", "id"):
        value = case.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip(), False
    return "unknown", True


PATH_KEYS = {"materials", "material", "files", "file", "path", "paths", "manuscript",
             "outline_path", "record_path", "research_record", "research_records",
             "records", "attachments", "input_files", "documents", "discussion_outline",
             "outline", "drafts", "sources", "evidence", "evidence_path"}


def looks_like_path(value: str) -> bool:
    if not value or "\n" in value or len(value) > 256:
        return False
    if value.startswith(("materials/", "./", "/input/", "/app/")):
        return True
    return Path(value).suffix.lower() in TEXT_SUFFIX


def walk_paths(value: Any, key: str | None = None) -> list[str]:
    out: list[str] = []
    if isinstance(value, str):
        if key == "parts":
            return out
        if (key in PATH_KEYS or looks_like_path(value)) and Path(value).name not in SKIP_NAMES:
            out.append(value)
    elif isinstance(value, list):
        for item in value:
            out.extend(walk_paths(item, key))
    elif isinstance(value, dict):
        for child_key, item in value.items():
            out.extend(walk_paths(item, str(child_key)))
    return out


def resolve(input_dir: Path, rel: str, case_path: Path | None = None) -> Path | None:
    raw = Path(rel)
    bases = [input_dir]
    if case_path is not None:
        bases.insert(0, case_path.parent)
    candidates: list[Path] = []
    for base in bases:
        candidates.append(base / rel)
        candidates.append(base / "materials" / raw.name)
        candidates.append(base / "materials" / rel)
    candidates.append(raw)
    for path in candidates:
        try:
            if path.is_file():
                return path
        except OSError:
            continue
    if not raw.is_absolute():
        for base in bases:
            if not base.is_dir():
                continue
            for path in base.rglob(raw.name):
                if path.is_file() and "_work" not in path.parts:
                    return path
    return None


def collect_materials(case: dict[str, Any], input_dir: Path,
                      case_path: Path | None = None) -> tuple[list[Path], list[str]]:
    paths: list[Path] = []
    gaps: list[str] = []
    seen: set[Path] = set()

    def add(path: Path | None, label: str) -> None:
        if path is None:
            gaps.append(f"missing file: {label}")
            return
        resolved = path.resolve()
        if resolved in seen:
            return
        seen.add(resolved)
        paths.append(path)

    for rel in walk_paths(case.get("materials")):
        add(resolve(input_dir, rel, case_path), rel)
    for base in (input_dir / "materials", input_dir, input_dir / "resources" / "materials"):
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if (path.is_file() and path.name not in SKIP_NAMES
                    and path.suffix.lower() in TEXT_SUFFIX and "_work" not in path.parts):
                add(path, str(path))
    return paths, gaps


def numbered_lines(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    try:
        text = read_text(path)
    except OSError:
        return rows
    for i, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if stripped:
            rows.append({"path": path, "line": i, "locator": f"{path.name}:{i}", "text": stripped})
    return rows


def norm_status(raw: Any) -> str | None:
    if raw is None:
        return None
    text = str(raw).strip().lower().replace(" ", "_").replace("-", "_")
    if text in STATUS_MAP:
        return STATUS_MAP[text]
    compact = re.sub(r"[^a-z0-9_\u4e00-\u9fff]", "", str(raw).strip().lower())
    return STATUS_MAP.get(compact)


def split_tagged(text: str) -> tuple[str, str | None]:
    match = re.match(r"^\s*[-*+]\s*\[([^\]]+)\]\s*(.*)$", text)
    if match:
        return match.group(2).strip(), norm_status(match.group(1))
    match = re.match(r"^\s*[-*+]\s*([^:：]{1,40})[:：]\s*(.*)$", text)
    if match:
        status = norm_status(match.group(1))
        if status:
            return match.group(2).strip(), status
    match = re.match(r"^\s*([^:：]{1,40})[:：]\s*(.*)$", text)
    if match:
        status = norm_status(match.group(1))
        if status:
            return match.group(2).strip(), status
    return re.sub(r"^\s*[-*+]\s*", "", text).strip(), None


def _scalarise(value: Any) -> str:
    if isinstance(value, (str, int, float)):
        return str(value)
    if isinstance(value, list):
        return "、".join(_scalarise(v) for v in value if isinstance(v, (str, int, float)))
    return ""


def parse_evidence_json(path: Path) -> list[dict[str, Any]]:
    """Flatten structured JSON evidence into per-field, status-tagged items."""
    try:
        data = json.loads(read_text(path))
    except (OSError, json.JSONDecodeError):
        return []
    items: list[dict[str, Any]] = []

    def emit(text: Any, status: str | None, locator: str, label: str | None = None) -> None:
        text = str(text).strip()
        if not text or text.startswith(("#", "|", "{", "[")):
            return
        items.append({"text": text, "declared": status, "label": label, "source": locator,
                      "locator": locator})

    def walk(value: Any, inherited: str | None, locator: str, label: str | None = None) -> None:
        if isinstance(value, str):
            text, tagged = split_tagged(value)
            emit(text, tagged or inherited, locator, label)
        elif isinstance(value, list):
            for i, item in enumerate(value, start=1):
                walk(item, inherited, f"{locator}[{i}]", label)
        elif isinstance(value, dict):
            declared = norm_status(
                value.get("source_status") or value.get("status") or value.get("type")
                or value.get("kind") or value.get("category") or value.get("claim_type"))
            own = declared or inherited
            text = ""
            for key in ("text", "content", "claim", "statement", "description",
                        "finding", "summary", "point", "item", "sentence"):
                if isinstance(value.get(key), str):
                    text = value[key]
                    break
            if text:
                stripped, tagged = split_tagged(text)
                emit(stripped, tagged or own, locator, label)
            else:
                for key, child in value.items():
                    key_status = norm_status(key)
                    if key_status is not None:
                        walk(child, key_status, f"{locator}.{key}", key)
                    elif key in MACHINE_KEYS - {"note", "notes"}:
                        continue
                    elif isinstance(child, dict):
                        walk(child, own, f"{locator}.{key}", key)
                    elif isinstance(child, list):
                        walk(child, own, f"{locator}.{key}", key)
                    elif isinstance(child, (str, int, float)):
                        scalar = _scalarise(child)
                        if scalar:
                            emit(scalar, own, f"{locator}.{key}", key)

    walk(data, None, path.name)
    return items


def split_table_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_markdown_tables(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    block: list[dict[str, Any]] = []

    def flush() -> None:
        nonlocal block
        if len(block) >= 2:
            cells_list = [split_table_row(r["text"]) for r in block]
            header = cells_list[0]
            status_col = next((i for i, c in enumerate(header) if norm_status(c)), None)
            id_col = next((i for i, c in enumerate(header)
                           if re.fullmatch(r"(?:编号|序号|id|#|no\.?)", c.strip(), re.I)), None)
            sep = re.match(r"^\|[\s:|-]+\|$", block[1]["text"].strip())
            data_rows = block[2:] if sep else block[1:]
            for row, cells in zip(data_rows, cells_list[2:] if sep else cells_list[1:]):
                if all(re.match(r"^[\s:|-]+$", c) for c in cells):
                    continue
                status = None
                text_parts: list[str] = []
                for i, cell in enumerate(cells):
                    cell = cell.strip()
                    if not cell or i == id_col:
                        continue
                    mapped = norm_status(cell)
                    if mapped and (status_col == i or status is None):
                        status = mapped
                        continue
                    text_parts.append(cell)
                text = "；".join(text_parts).strip()
                if not text:
                    continue
                cleaned, tagged = split_tagged(text)
                out.append({"text": cleaned, "declared": tagged or status,
                            "source": row["locator"], "locator": row["locator"]})
        block = []

    for row in rows:
        if row["text"].startswith("|") and row["text"].endswith("|"):
            block.append(row)
        else:
            flush()
    flush()
    return out


def outline_bullets(paths: list[Path], records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    wanted = {str(p.resolve()) for p in paths}
    current: str | None = None
    for rec in records:
        if str(rec["path"].resolve()) not in wanted:
            continue
        raw = rec["text"]
        if raw.startswith("#"):
            heading = re.sub(r"^#+\s*", "", raw).strip()
            match = norm_status(heading)
            if match is None:
                for token in re.split(r"[\s/|｜:：\-—()（）]+", heading):
                    match = norm_status(token)
                    if match:
                        break
            current = match
            continue
        if raw.startswith(("|", "```", "{")):
            continue
        text, status = split_tagged(raw)
        if not text or len(text) < 4:
            continue
        out.append({"text": text, "declared": status or current,
                    "source": rec["locator"], "locator": rec["locator"]})
    return out


def outline_items(case: dict[str, Any], records: list[dict[str, Any]],
                  material_paths: list[Path]) -> list[dict[str, Any]]:
    structured = (case.get("outline") or case.get("discussion_outline")
                  or case.get("outline_items") or case.get("claims"))
    items: list[dict[str, Any]] = []
    if isinstance(structured, list):
        for i, raw in enumerate(structured, start=1):
            if isinstance(raw, str):
                text, status = split_tagged(raw)
                if text:
                    items.append({"id": f"O{i:02d}", "text": text, "declared": status,
                                  "source": "case.outline"})
            elif isinstance(raw, dict):
                text = str(raw.get("text") or raw.get("content") or raw.get("item")
                           or raw.get("claim") or raw.get("statement") or "").strip()
                if not text:
                    continue
                status = norm_status(raw.get("source_status") or raw.get("status")
                                     or raw.get("origin") or raw.get("type"))
                if status is None:
                    text, status = split_tagged(text)
                items.append({"id": str(raw.get("id") or f"O{i:02d}"), "text": text,
                              "declared": status, "source": "case.outline"})
    if items:
        for it in items:
            it.setdefault("source_kind", "outline")
        return items

    outline_files = [p for p in material_paths
                     if "outline" in p.name.lower() and p.suffix.lower() in {".md", ".txt"}]
    table_items: list[dict[str, Any]] = []
    for path in outline_files:
        table_items.extend(parse_markdown_tables(numbered_lines(path)))
    if len(table_items) >= 2:
        return table_items
    bullets = outline_bullets(outline_files, records) if outline_files else []
    if len(bullets) >= 2:
        return bullets
    return []


# ---------------------------------------------------------------------------
# role classification and evidence spine
# ---------------------------------------------------------------------------

ROLE_ORDER = ("primary", "stage", "mechanism", "design", "method", "support",
              "negative", "power", "boundary", "scale", "open", "future")

REQUIRED_ROLES = ("primary", "stage", "mechanism", "design", "negative",
                  "power", "boundary", "scale", "open", "future")


def classify(item: dict[str, Any]) -> tuple[str, str]:
    """Return (status, role) for one parsed claim item."""
    text = item.get("text", "")
    declared = item.get("declared")
    label = (item.get("label") or "").strip().lower()
    label_role = ROLE_OF_LABEL.get(label)

    if declared == UNVERIFIED or (declared is None and is_question(text)):
        return UNVERIFIED, "open"
    if declared == FUTURE:
        return FUTURE, "future"
    if declared == NEGATIVE:
        return NEGATIVE, "negative"
    if declared == BOUNDARY:
        if SCALE_RE.search(text):
            return BOUNDARY, "scale"
        if POWER_RE.search(text):
            return BOUNDARY, "power"
        return BOUNDARY, "boundary"

    # Declared fact, or an unlabelled record fragment (structured evidence counts
    # as recorded design/method facts, never as an open question).
    if NEGATIVE_RE.search(text):
        return NEGATIVE, "negative"
    if label_role == "open" or is_question(text):
        return UNVERIFIED, "open"
    if label_role == "future":
        return FUTURE, "future"
    if label_role == "negative":
        return NEGATIVE, "negative"
    if label_role == "boundary":
        return BOUNDARY, "boundary"
    if label_role == "scale":
        return FACT, "scale"
    if label_role == "power":
        return FACT, "power"
    if label in {"note", "notes"} and re.search(r"未|非|不(?:同|是)|没有|without|\bnot\b|\bno\b", text):
        return BOUNDARY, "boundary"
    if label_role == "mechanism" or MECHANISM_RE.search(text):
        return FACT, "mechanism"
    if label_role == "stage" or label in {"stage", "phase"}:
        return FACT, "stage"
    # An independent-validation batch that carries a point estimate / CI is a
    # result (stage), not a scale-up boundary. Only the scope statement is scale.
    if re.search(r"独立.{0,6}验证|验证批次|独立批次|independent validation|validation batch", text, re.I) \
            and (CI_PAREN_RE.search(text) or CI_SPEC_RE.search(text) or "点估计" in text):
        return FACT, "stage"
    if SCALE_RE.search(text):
        return FACT, "scale"
    if POWER_RE.search(text):
        return FACT, "power"
    if label in {"culture", "assay", "sampling", "statistics", "measure", "measurement"}:
        return FACT, "method"
    if label_role in {"design", "method"} or DESIGN_RE.search(text) or METHOD_RE.search(text):
        # A design/method sentence that also carries a point estimate is a result.
        if item.get("label") in {"primary_result", "result", "results"}:
            return FACT, "primary"
        if re.search(r"点估计|较.{0,12}(?:高|低|增加|下降|上升)", text):
            return FACT, "primary"
        return FACT, "method" if (METHOD_RE.search(text) and not DESIGN_RE.search(text)) else "design"
    if label in {"primary_result", "results", "result"}:
        return FACT, "primary"
    if label_role == "primary":
        return FACT, "primary"
    if label_role == "support":
        # "support" is a leftover label for unlabelled evidence fields; classify by content.
        if STAGE_RE.search(text):
            return FACT, "stage"
        if METHOD_RE.search(text) and not DESIGN_RE.search(text):
            return FACT, "method"
        if DESIGN_RE.search(text):
            return FACT, "design"
        return FACT, "primary"
    return FACT, "primary"


ROLE_FAMILY = {
    "primary": "result", "negative": "negative", "mechanism": "mechanism",
    "design": "design", "method": "design", "support": "support",
    "boundary": "boundary", "scale": "scale", "power": "power",
    "stage": "stage", "open": "open", "future": "future",
}


def _classify_raw(item: dict[str, Any]) -> tuple[str, str]:
    probe = {"text": item.get("text", ""), "declared": item.get("declared"),
             "label": item.get("label")}
    return classify(probe)


def _same_claim(a: dict[str, Any], b: dict[str, Any]) -> bool:
    ka, kb = normalize(a["text"]), normalize(b["text"])
    if ka == kb:
        return True
    sa, ra = _classify_raw(a)
    sb, rb = _classify_raw(b)
    fa = ROLE_FAMILY.get(ra, "other")
    fb = ROLE_FAMILY.get(rb, "other")
    if fa != fb:
        return False
    if fa in {"negative", "open"} and sa != sb:
        return False
    na, nb = number_values(a["text"]), number_values(b["text"])
    if min(len(ka), len(kb)) >= 12 and (ka in kb or kb in ka):
        return True
    # Never merge two result claims that report different point estimates.
    if fa == "result" and na and nb:
        shared = na & nb
        if not shared:
            return False
        if not (na <= nb or nb <= na):
            return False
    elif fa == "result" and (na or nb):
        return False
    overlap = token_overlap(a["text"], b["text"])
    return overlap >= 0.55


def _richness(item: dict[str, Any]) -> tuple[int, int]:
    return (len(protected_spans(item["text"])) + 2 * len(item.get("ci_from") or []),
            len(item["text"]))


def _absorb(target: dict[str, Any], item: dict[str, Any]) -> None:
    """Merge one equivalent claim into target, keeping explicit status and richer text."""
    if item.get("from_outline"):
        target["from_outline"] = True
    if not target.get("declared") and item.get("declared"):
        target["declared"] = item["declared"]
    if item.get("declared") in {UNVERIFIED, NEGATIVE, BOUNDARY, FUTURE} and target.get("declared") == FACT:
        target["declared"] = item["declared"]
    if _richness(item) > _richness(target):
        keep_status = target.get("declared")
        keep_label = target.get("label")
        target.update({k: v for k, v in item.items() if k not in {"declared", "label"}})
        target["declared"] = item.get("declared") or keep_status
        target["label"] = item.get("label") or keep_label
    if not target.get("locator") and item.get("locator"):
        target["locator"] = item["locator"]


def _merge_units(raw_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge near-identical claims across outline / evidence.json / records.

    Outlines keep their explicit source status; the richest wording (most
    anchors, then longest) becomes the unit text. All equivalent items are
    absorbed into one unit, so duplicates cannot survive as separate claims.
    """
    kept: list[dict[str, Any]] = []
    for item in raw_items:
        text = clean_text(item["text"]).strip().rstrip("。.;；")
        if not text or text.startswith(("#", "|", "```", "{", "[")):
            continue
        if len(text) < 4:
            continue
        item = dict(item, text=text)
        matches = [existing for existing in kept if _same_claim(existing, item)]
        if not matches:
            kept.append(item)
            continue
        # Choose the richest existing match as the survivor, then absorb all peers.
        target = max(matches, key=lambda e: (_richness(e), token_overlap(e["text"], text)))
        _absorb(target, item)
        for other in matches:
            if other is target:
                continue
            _absorb(target, other)
            kept.remove(other)
    return kept


def _from_label_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Read lines such as '- Mechanism: ...' or '- 机制：...' from Markdown records."""
    out: list[dict[str, Any]] = []
    label_map = dict(FIELD_LABELS_ZH)
    label_map.update({"design": "design", "culture": "culture", "assay": "assay",
                      "sampling": "sampling", "statistics": "statistics",
                      "primary result": "primary_result", "cell biomass": "support",
                      "mechanism": "mechanism", "yield": "support", "kinetics": "support",
                      "qc": "qc", "scale-up scope": "scale_up", "open question": "open_question",
                      "negative result": "negative_result", "power": "power",
                      "independent validation": "independent_validation",
                      "validation": "validation", "stage": "stage",
                      "limitation": "limitations", "limitations": "limitations",
                      "独立验证": "independent_validation", "第二阶段": "stage",
                      "第一阶段": "stage", "阶段结果": "stage"})
    for rec in records:
        if rec["path"].suffix.lower() not in {".md", ".txt"}:
            continue
        raw = rec["text"]
        if raw.startswith(("#", "|", "```", "{")):
            continue
        text = re.sub(r"^\s*[-*+]\s*", "", raw).strip()
        match = re.match(r"^([A-Za-z][A-Za-z /-]{1,28}|[\u4e00-\u9fff]{1,10})\s*[:：]\s*(.+)$", text)
        if not match:
            continue
        label_raw, value = match.group(1).strip(), match.group(2).strip()
        label = label_map.get(label_raw.lower(), label_raw.lower())
        if not value:
            continue
        status = None
        if label in {"open_question", "open", "unverified"}:
            status = UNVERIFIED
        elif label in {"negative_result", "negative"}:
            status = NEGATIVE
        elif label in {"limitations", "limitation", "boundary", "design_boundary"}:
            status = BOUNDARY
        elif label in {"future", "future_work", "recommendation"}:
            status = FUTURE
        out.append({"text": value, "declared": status, "label": label,
                    "source_kind": "record", "locator": rec["locator"], "source": rec["locator"]})
    return out


def collect_raw_claims(case: dict[str, Any], material_paths: list[Path],
                       records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], str]:
    """Collect claims from the outline, structured evidence and labelled records.

    Priority: outline (source statuses are authoritative) > structured JSON
    evidence > labelled Markdown records. Returns (items, origin).
    """
    outline = outline_items(case, records, material_paths)
    for it in outline:
        it["source_kind"] = "outline"
        it["from_outline"] = True

    structured: list[dict[str, Any]] = []
    for path in material_paths:
        if path.suffix.lower() == ".json" and path.name.lower() not in SKIP_NAMES:
            structured.extend(parse_evidence_json(path))
    for it in structured:
        it["source_kind"] = "evidence.json"

    labelled = _from_label_records(records)

    if outline or structured or labelled:
        combined = _merge_units(outline + structured + labelled)
        origins = []
        if outline:
            origins.append("outline")
        if structured:
            origins.append("evidence.json")
        if labelled:
            origins.append("labelled-records")
        for i, it in enumerate(combined, start=1):
            it.setdefault("id", f"U{i:02d}")
        return combined, "+".join(origins)

    tagged: list[dict[str, Any]] = []
    for rec in records:
        text, status = split_tagged(rec["text"])
        if status is None or not text or text.startswith(("#", "|", "```", "{")):
            continue
        tagged.append({"text": text, "declared": status, "source_kind": "record",
                       "locator": rec["locator"]})
    for i, it in enumerate(tagged, start=1):
        it.setdefault("id", f"T{i:02d}")
    return _merge_units(tagged), "tagged-records"


def _record_candidates(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for rec in records:
        if rec["path"].suffix.lower() not in {".md", ".txt"}:
            continue
        raw = rec["text"]
        if raw.startswith(("#", "|", "```", "{")):
            continue
        text = split_tagged(raw)[0]
        text = clean_text(text)
        if len(text) >= 8:
            out.append({"text": text, "locator": rec["locator"]})
            # A compound record line may contain a result fragment before a negative clause.
            for frag in re.split(r"[；;]", text):
                frag = frag.strip()
                if len(frag) >= 8 and frag != text:
                    out.append({"text": frag, "locator": rec["locator"]})
    return out


def _enrich_primary_ci(units: list[dict[str, Any]]) -> None:
    """Attach confidence intervals from richer compound lines to bare point estimates."""
    for unit in units:
        if unit["role"] not in {"primary", "support"} or unit["ci"] or not unit["numbers"]:
            continue
        nums = set(unit["numbers"])
        for other in units:
            if other is unit or not other["ci"]:
                continue
            if not nums <= set(other["numbers"]):
                continue
            for frag in re.split(r"[；;。]", other["text"]):
                frag = frag.strip()
                if not frag or not other["ci"]:
                    continue
                if not nums <= number_values(frag):
                    continue
                if ci_specs(frag) and not NEGATIVE_RE.search(frag) and len(frag) <= len(unit["text"]) + 60:
                    unit["text"] = frag
                    unit["enriched_from"] = other.get("locator") or other.get("id")
                    return


def _enrich_with_record(unit: dict[str, Any], candidates: list[dict[str, Any]]) -> None:
    """Use the richer record line when it is the same claim with more anchors (e.g. adds a CI)."""
    if unit["status"] not in {FACT, NEGATIVE}:
        return
    unit_nums = set(unit["numbers"])
    if not unit_nums:
        return
    unit_anchors = set(unit["anchors"])
    best: dict[str, Any] | None = None
    best_score = 0.0
    for cand in candidates:
        cand_nums = number_values(cand["text"])
        if not unit_nums <= cand_nums:
            continue
        if not (set(protected_spans(cand["text"])) - unit_anchors):
            continue
        overlap = token_overlap(unit["text"], cand["text"])
        if overlap >= 0.55 and overlap > best_score:
            best, best_score = cand, overlap
    if best is not None:
        unit["text"] = best["text"]
        unit["locator"] = unit["locator"] or best["locator"]
        unit["enriched_from"] = best["locator"]


def build_spine(case: dict[str, Any], material_paths: list[Path],
                records: list[dict[str, Any]]) -> dict[str, Any]:
    raw, origin = collect_raw_claims(case, material_paths, records)
    any_outline = any(it.get("from_outline") for it in raw)
    candidates = _record_candidates(records)
    units: list[dict[str, Any]] = []
    for i, item in enumerate(raw, start=1):
        text = clean_text(item["text"])
        if not text:
            continue
        status, role = classify(item)
        unit = {
            "id": item.get("id") or f"U{i:02d}",
            "text": text,
            "status": status,
            "role": role,
            "declared": item.get("declared") or status,
            "label": item.get("label"),
            "source_kind": item.get("source_kind"),
            "locator": item.get("locator") or item.get("source"),
            "anchors": protected_spans(text),
            "ci": ci_specs(text),
            "numbers": sorted(number_values(text)),
            "hedges": hedges(text),
            "question": is_question(text),
            "from_outline": bool(item.get("from_outline")),
            # Outline items are authoritative; every typed non-support claim
            # (results, negative, mechanism, design, boundary, scale, open,
            # future) is part of the discussion's evidence spine. "support"
            # (QC, secondary line items) is only used to meet a minimum.
            "mandatory": bool(item.get("from_outline")) or role != "support",
        }
        _enrich_with_record(unit, candidates)
        unit["anchors"] = protected_spans(unit["text"])
        unit["ci"] = ci_specs(unit["text"])
        unit["numbers"] = sorted(number_values(unit["text"]))
        unit["hedges"] = hedges(unit["text"])
        units.append(unit)
    for unit in units:
        unit["text"] = unit["text"].strip().rstrip("。.;；")
        unit["anchors"] = protected_spans(unit["text"])
        unit["ci"] = ci_specs(unit["text"])
        unit["numbers"] = sorted(number_values(unit["text"]))
        unit["hedges"] = hedges(unit["text"])
    units = coalesce_results(units)
    return {"origin": origin, "units": units}


def _neg_clause(text: str) -> str:
    """Return the negative-polarity clause of a compound result line."""
    if not NEG_POLARITY.search(text):
        return ""
    parts = [p.strip() for p in re.split(r"[；;]", text) if p.strip()]
    neg_parts = [p for p in parts if NEG_POLARITY.search(p)]
    if neg_parts:
        clause = "；".join(neg_parts)
        # Drop a leading numeric comparison that the primary sentence already states.
        clause = re.sub(r"^[^，,；;]{0,24}\d[^，,；;]*[，,]\s*(?=.*?(?:未达到显著|未达显著|不显著|not significant|did not reach))", "", clause)
        return clause.strip("；; ")
    return text


def _join_negative(primary_text: str, neg_clause: str) -> str:
    """Join a primary estimate sentence with its negative-result clause."""
    prim = primary_text.rstrip("。.;； ")
    clause = neg_clause.strip().rstrip("。.;； ")
    if not clause:
        return prim
    # "差异未达到显著…" follows a comma; a standalone subject clause takes a semicolon.
    if re.match(r"^(差异|两组|两厂|组间|二者|两者|结果|各|not |the difference|differences?)\b", clause)             or re.match(r"^(差异|两组|两厂|组间|二者|两者|结果|各)", clause):
        return f"{prim}，{clause}"
    return f"{prim}；{clause}"


def coalesce_results(units: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Fold a negative result into the point-estimate unit that reports the same numbers.

    The surviving unit keeps the primary subject and confidence intervals and
    carries the negative polarity verbatim, so the discussion states both once,
    side by side, with no repetition and no reversal.
    """
    drop: set[int] = set()
    for i, neg in enumerate(units):
        if neg["role"] != "negative" or not neg["numbers"]:
            continue
        neg_nums = set(neg["numbers"])
        for j, prim in enumerate(units):
            if i == j or j in drop or i in drop:
                continue
            if prim["role"] != "primary" or not prim["numbers"]:
                continue
            prim_nums = set(prim["numbers"])
            shared = prim_nums & neg_nums
            if not shared:
                continue
            union = prim_nums | neg_nums
            if len(shared) / len(union) < 0.4:
                continue
            neg_clause = _neg_clause(neg["text"])
            if not neg_clause:
                continue
            clause_nums = number_values(neg_clause)
            leftover = neg_nums - prim_nums - clause_nums
            primary_has_ci = bool(prim["ci"])
            neg_has_ci = bool(neg["ci"])
            if leftover or (neg_has_ci and not primary_has_ci):
                # The negative line carries numbers or intervals the primary lacks.
                if neg_nums <= (prim_nums | clause_nums) and primary_has_ci:
                    base = dict(prim)
                    base["text"] = _join_negative(prim["text"], neg_clause)
                    other = neg
                else:
                    base = dict(neg)
                    other = prim
            else:
                base = dict(prim)
                base["text"] = _join_negative(prim["text"], neg_clause)
                other = neg
            base["role"] = "negative"
            base["status"] = NEGATIVE
            base["declared"] = NEGATIVE
            base["from_outline"] = bool(prim.get("from_outline") or neg.get("from_outline"))
            base["mandatory"] = bool(prim.get("mandatory") or neg.get("mandatory"))
            base["all_ci"] = sorted(set(prim["ci"] + neg["ci"]))
            base["source_kind"] = base.get("source_kind") or other.get("source_kind")
            base["locator"] = base.get("locator") or other.get("locator")
            units[j] = base
            drop.add(i)
            break
    kept = [u for k, u in enumerate(units) if k not in drop]
    for u in kept:
        u["anchors"] = protected_spans(u["text"])
        u["ci"] = ci_specs(u["text"])
        u["numbers"] = sorted(number_values(u["text"]))
        u["hedges"] = hedges(u["text"])
        u["question"] = is_question(u["text"])
    return kept


def count_words(text: str, lang: str) -> int:
    """Chinese: CJK characters + alphanumeric tokens; English: word tokens."""
    if lang == "zh":
        return len(re.findall(r"[\u4e00-\u9fff]", text)) + len(re.findall(r"[A-Za-z0-9]+", text))
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-]*", text))


def detect_language(case: dict[str, Any], task_text: str, records: list[dict[str, Any]]) -> str:
    style = case.get("style") if isinstance(case.get("style"), dict) else {}
    declared = str(style.get("language") or case.get("language") or "").lower()
    if declared.startswith(("zh", "cn", "chi")):
        return "zh"
    if declared.startswith("en"):
        return "en"
    blob = task_text + json.dumps(case, ensure_ascii=False) + "".join(r["text"] for r in records[:30])
    cjk = len(re.findall(r"[\u4e00-\u9fff]", blob))
    latin = len(re.findall(r"[A-Za-z]{2,}", blob))
    return "zh" if cjk > latin else "en"


def as_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def detect_range(case: dict[str, Any], task_text: str) -> tuple[int | None, int | None]:
    style = case.get("style") if isinstance(case.get("style"), dict) else {}
    raw = (style.get("word_range") or case.get("word_range") or case.get("word_count"))
    if isinstance(raw, dict):
        return as_int(raw.get("min") or raw.get("minimum")), as_int(raw.get("max") or raw.get("maximum"))
    if isinstance(raw, (list, tuple)) and len(raw) == 2:
        return as_int(raw[0]), as_int(raw[1])
    if isinstance(raw, int):
        return raw, raw
    match = re.search(r"(\d{2,4})\s*[–—\-~～至到]\s*(\d{2,4})", task_text)
    if match and re.search(r"(?:字|words?|词|字左右|字以内)", task_text):
        return int(match.group(1)), int(match.group(2))
    match = re.search(r"(\d{2,4})\s+to\s+(\d{2,4})\s*words?", task_text, re.I)
    if match:
        return int(match.group(1)), int(match.group(2))
    match = re.search(r"between\s+(\d{2,4})\s+and\s+(\d{2,4})\s*words?", task_text, re.I)
    if match:
        return int(match.group(1)), int(match.group(2))
    match = re.search(r"(?:不超过|至多|within|at most)\s*(\d{2,4})\s*(?:字|words?)", task_text)
    if match:
        return None, int(match.group(1))
    match = re.search(r"(?:至少|不少于|at least)\s*(\d{2,4})\s*(?:字|words?)", task_text)
    if match:
        return int(match.group(1)), None
    return None, None


def spine_counts(spine: dict[str, Any]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for u in spine.get("units", []):
        counts[u["role"]] = counts.get(u["role"], 0) + 1
    return counts


def required_units(spine: dict[str, Any]) -> list[dict[str, Any]]:
    return [u for u in spine.get("units", []) if u["role"] != "support"]
