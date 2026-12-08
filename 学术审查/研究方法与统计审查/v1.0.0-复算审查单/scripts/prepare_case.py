#!/usr/bin/env python3
"""Mechanical case preparation for the methods-and-statistics audit skill.
Reads /input, writes text/line maps, sections, numeric candidates, requirements,
a three-tier review queue and a fact skeleton under --work. It never writes a
finding or a verdict. Every degradation is recorded instead of raised.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
TEXT_EXT = {".md", ".txt", ".text"}
PDF_EXT = {".pdf"}
BIN_EXT = {".docx", ".doc", ".pptx", ".xlsx"}
SECTIONS = [
  ("abstract", r"^(?:#+\s*)?(?:abstract|summary|摘要)$"),
  ("methods", r"^(?:#+\s*)?(?:\d+[.)]\s*)?(?:methods?|materials and methods|methodology|patients and methods|对象与方法|材料与方法|方法)$"),
  ("results", r"^(?:#+\s*)?(?:\d+[.)]\s*)?(?:results?|findings|结果)$"),
  ("discussion", r"^(?:#+\s*)?(?:\d+[.)]\s*)?(?:discussion|conclusions?|讨论|结论)$"),
  ("references", r"^(?:#+\s*)?(?:\d+[.)]\s*)?(?:references|bibliography|参考文献)$"),
]
FACETS = [
  ("design", "method", "DSG-01", "Design type, control/grouping, temporality and main endpoint"),
  ("variables", "method", "VAR-03", "Exposure/outcome definitions, cut-points, units and coding"),
  ("statistics", "statistics", "STA-01", "Test vs data structure, independence, multiplicity and model"),
  ("sample_size", "statistics", "PWR-01", "Sample-size justification, effect source, alpha/power and attrition"),
  ("reporting", "fact", "REP-01", "Effect size/CI, exact p, statistic/df and table-text agreement"),
]
NORMS = [
  ("sample_size_justification", "PWR-01", "Sample-size justification"),
  ("primary_endpoint", "DSG-04", "Primary endpoint and hypothesis"),
  ("multiplicity", "STA-05", "Multiplicity correction"),
  ("missing_data", "STA-09", "Missing-data handling"),
  ("randomization", "DSG-03", "Randomization method"),
]
def norm(s):
  s = unicodedata.normalize("NFKC", s or "")
  s = s.replace("\u00ad", "").replace("\u2010", "-").replace("\u2011", "-")
  s = re.sub(r"-\s*\n\s*", "", s)
  s = re.sub(r"\s+", " ", s)
  return s.strip().lower()
def read_json(path, default=None):
  try:
    return json.loads(Path(path).read_text(encoding="utf-8"))
  except Exception:
    return default
def clean_work(work):
  work.mkdir(parents=True, exist_ok=True)
  for sub in ("text", "findings"):
    p = work / sub
    if p.exists():
      shutil.rmtree(p, ignore_errors=True)
  for name in ("stat_facts.json", "recompute.json", "absence.json",
                 "absence_claims.json", "coverage.json", "coverage_notes.json",
                 "requirement_decisions.json", "result.json", "audit_report.md"):
    p = work / name
    if p.is_file():
      p.unlink()
def pdf_pages(path):
  notes = []
  if shutil.which("pdftotext"):
    try:
      r = subprocess.run(["pdftotext", "-layout", str(path), "-"],
                               capture_output=True, timeout=60)
      if r.returncode == 0 and r.stdout.strip():
        return r.stdout.decode("utf-8", "replace").split("\f"), notes
      notes.append("pdftotext_empty")
    except Exception:
      notes.append("pdftotext_failed")
  else:
    notes.append("pdftotext_missing")
  try:
    import pypdf
    reader = pypdf.PdfReader(str(path))
    pages = [(pg.extract_text() or "") for pg in reader.pages]
    if any(p.strip() for p in pages):
      return pages, notes + ["pypdf_used"]
    notes.append("pypdf_empty")
  except Exception:
    notes.append("pypdf_failed")
  try:
    raw = path.read_bytes().decode("latin-1", "replace")
    chunks = re.findall(r"\(([^()]{4,})\)", raw)
    text = " ".join(chunks)
    text = text.replace("\\(", "(").replace("\\)", ")")
    if len(text.strip()) >= 80:
      return text.split("\f"), notes + ["byte_level_used"]
  except Exception:
    notes.append("byte_level_failed")
  return [""], notes + ["no_text_layer"]
def reflow_two_columns(pages):
  """Reorder side-by-side columns page by page when a stable gutter exists."""
  out, changed = [], False
  for ptxt in pages:
    lines = (ptxt or "").splitlines()
    cands = []
    for ln in lines:
      for m in re.finditer(r" {3,}", ln):
        left, right = ln[:m.start()].strip(), ln[m.end():].strip()
        if left and right:
          cands.append((m.start(), left, right))
          break
    if len(cands) < 3:
      out.append(ptxt)
      continue
    positions = sorted(c[0] for c in cands)
    boundary = positions[len(positions) // 2]
    lefts, rights, full = [], [], []
    for ln in lines:
      hit = None
      for m in re.finditer(r" {3,}", ln):
        if abs(m.start() - boundary) <= 8:
          hit = m
          break
      if hit and ln[:hit.start()].strip() and ln[hit.end():].strip():
        lefts.append(ln[:hit.start()].strip())
        rights.append(ln[hit.end():].strip())
      elif ln.strip():
        full.append(ln.strip())
    if len(lefts) >= 3 and len(rights) >= 3:
      out.append("\n".join(lefts + rights + full))
      changed = True
    else:
      out.append(ptxt)
  return out, changed
def build_lines(pages):
  lines = []
  n = 0
  for pi, ptxt in enumerate(pages or [""], 1):
    for raw in (ptxt or "").splitlines():
      n += 1
      lines.append({"line": n, "page": pi, "text": raw.rstrip()})
  if not lines:
    lines = [{"line": 1, "page": 1, "text": ""}]
  return lines
def extract_doc(path):
  ext = path.suffix.lower()
  if ext in TEXT_EXT:
    text = path.read_text(encoding="utf-8", errors="replace")
    if "\f" in text:
      pages = text.split("\f")
    elif re.search(r"<!--\s*page\s*\d*\s*-->", text):
      pages = re.split(r"<!--\s*page\s*\d*\s*-->", text)
    else:
      pages = [text]
    return pages, []
  if ext in PDF_EXT:
    pages, notes = pdf_pages(path)
    pages, reflowed = reflow_two_columns(pages)
    if reflowed:
      notes = list(notes) + ["two_column_reflow"]
    return pages, notes
  if ext in BIN_EXT:
    return [""], ["binary_document_unsupported:" + ext]
  return [""], ["unsupported_extension:" + ext]
def heading_name(line):
  s = line.strip()
  s = re.sub(r"^#+\s*", "", s)
  s = re.sub(r"^\d+[.)]\s*", "", s)
  s = s.strip().rstrip(":：").strip()
  key = norm(s)
  for name, pat in SECTIONS:
    if re.match(pat, key):
      return name
  return None
def find_sections(lines):
  heads = []
  for i, row in enumerate(lines):
    name = heading_name(row["text"])
    if name:
      heads.append((i, name))
  ranges = {}
  for j, (idx, name) in enumerate(heads):
    end = heads[j + 1][0] if j + 1 < len(heads) else len(lines) - 1
    if name not in ranges:
      ranges[name] = {"start_line": idx + 1, "end_line": end + 1,
              "heading": lines[idx]["text"].strip(),
              "confidence": "high"}
  confidence = "high"
  if len(ranges) < 3:
    confidence = "low"
    for name, pat in SECTIONS:
      if name in ranges:
        continue
      for i, row in enumerate(lines):
        if re.search(pat, norm(row["text"])):
          ranges[name] = {"start_line": i + 1, "end_line": i + 1,
                  "heading": row["text"].strip(),
                  "confidence": "low"}
          break
  if "abstract" not in ranges:
    ranges["abstract"] = {"start_line": 1, "end_line": 1,
                              "heading": "", "confidence": "low"}
  return ranges, confidence
def find_tables(lines):
  tables = []
  i = 0
  while i < len(lines):
    m = re.match(r"^\s*(Table|表)\s*(\d+)\s*[.:：]?\s*(.*)$", lines[i]["text"])
    if not m:
      i += 1
      continue
    tid = "Table " + m.group(2)
    start = i + 1
    rows = []
    j = i
    blanks = 0
    while j < len(lines) and j < i + 80:
      txt = lines[j]["text"].strip()
      if j > i:
        nxt = re.match(r"^\s*(Table|表)\s*(\d+)\s*[（(]?\s*(continued|cont\.?|续)\s*[)）]?", txt, re.I)
        if nxt and ("Table " + nxt.group(2)) == tid:
          j += 1
          continue
        if re.match(r"^\s*(Table|表)\s*\d+", txt):
          break
      if heading_name(txt) in ("results", "discussion", "references"):
        break
      if not txt:
        blanks += 1
        if blanks >= 2 and rows:
          break
      else:
        blanks = 0
        cells = [c.strip() for c in re.split(r"\t|\s{2,}|\|", txt)]
        cells = [c for c in cells if c]
        if len(cells) >= 2:
          rows.append({"line": j + 1, "cells": cells})
      j += 1
    if rows:
      width = max(len(r["cells"]) for r in rows)
      tables.append({"table_id": tid, "locator": lines[i]["text"].strip(),
                           "start_line": start, "end_line": j + 1,
                           "columns": width,
                           "rows": [{"row": k + 1, "cells": r["cells"],
                                     "line": r["line"]} for k, r in enumerate(rows)]})
    i = max(j, i + 1)
  return tables
NUM_PATTERNS = [
  ("p_value", re.compile(r"\b[pP]\s*[=<>]\s*(0?\.\d+|\d*\.?\d+(?:[eE][-+]?\d+)?)")),
  ("ci", re.compile(r"(?:95\s*%\s*)?CI[:\s]*([-−]?\d*\.?\d+)\s*(?:to|–|-|,)\s*([-−]?\d*\.?\d+)", re.I)),
  ("mean_sd", re.compile(r"([-−]?\d*\.?\d+)\s*(?:±|\+/-)\s*([-−]?\d*\.?\d+)")),
  ("n", re.compile(r"\bn\s*=\s*(\d+)", re.I)),
  ("percent", re.compile(r"(\d*\.?\d+)\s*%")),
  ("test_stat", re.compile(r"\b([tFz])\s*[=:]\s*([-−]?\d*\.?\d+)")),
  ("chi2", re.compile(r"(?:χ2|χ²|chi-square|卡方)\s*[=:]\s*([-−]?\d*\.?\d+)", re.I)),
  ("df", re.compile(r"\bdf\s*[=:]\s*(\d+)", re.I)),
  ("df", re.compile(r"\b[tFzχ]\s*\(\s*(\d+)\s*\)", re.I)),
  ("effect", re.compile(r"\b(OR|RR|HR)\s*[=:]\s*([-−]?\d*\.?\d+)", re.I)),
  ("correlation", re.compile(r"\br\s*[=:]\s*([-−]?\d*\.?\d+)", re.I)),
  ("sample_size", re.compile(r"(\d+)\s*(?:participants|patients|subjects|mice|rats|例|名)", re.I)),
]
def parse_num(s):
  try:
    return float(s.replace("−", "-").replace("−", "-"))
  except Exception:
    return None
def numbers_from(lines, tables):
  out = []
  seen = set()
  for row in lines:
    txt = row["text"]
    for kind, pat in NUM_PATTERNS:
      for m in pat.finditer(txt):
        raw = m.group(0)
        span = (row["line"], m.start(), m.end())
        if span in seen:
          continue
        seen.add(span)
        vals = {}
        if kind == "p_value":
          vals["p"] = parse_num(m.group(1))
        elif kind == "ci":
          vals["ci_low"] = parse_num(m.group(1))
          vals["ci_high"] = parse_num(m.group(2))
        elif kind == "mean_sd":
          vals["mean"] = parse_num(m.group(1))
          vals["sd"] = parse_num(m.group(2))
        elif kind == "n":
          vals["n"] = int(m.group(1))
        elif kind == "percent":
          vals["percent"] = parse_num(m.group(1))
        elif kind == "test_stat":
          vals["test"] = m.group(1).upper()
          vals["stat"] = parse_num(m.group(2))
        elif kind == "chi2":
          vals["test"] = "CHI2"
          vals["stat"] = parse_num(m.group(1))
        elif kind == "df":
          vals["df"] = int(m.group(1))
        elif kind == "effect":
          vals["effect"] = m.group(1).upper()
          vals["estimate"] = parse_num(m.group(2))
        elif kind == "correlation":
          vals["estimate"] = parse_num(m.group(1))
        elif kind == "sample_size":
          vals["n"] = int(m.group(1))
        out.append({"num_id": "N-%03d" % (len(out) + 1), "kind": kind,
              "values": vals, "raw": raw.strip(),
              "locator": None, "line": row["line"],
              "page": row["page"], "table": None,
              "sentence": sentence_at(txt, m.start())})
  for t in tables:
    for r in t["rows"]:
      for ci, cell in enumerate(r["cells"]):
        if not re.fullmatch(r"[-−]?\d+(?:\.\d+)?", cell):
          continue
        out.append({"num_id": "N-%03d" % (len(out) + 1),
              "kind": "table_cell", "values": {"value": parse_num(cell)},
              "raw": cell, "locator": None, "line": r["line"],
              "page": None,
              "table": "%s:r%d:c%d" % (t["table_id"], r["row"], ci + 1),
              "sentence": " | ".join(r["cells"])})
  return out
def sentence_at(txt, pos):
  left = max(txt.rfind(".", 0, pos), txt.rfind("。", 0, pos),
               txt.rfind("!", 0, pos), txt.rfind("？", 0, pos))
  right = len(txt)
  for ch in (". ", "。", "! ", "？"):
    k = txt.find(ch, pos)
    if k != -1:
      right = min(right, k + len(ch))
  return txt[left + 1:right].strip()
def compare_groups(nums):
  buckets = {}
  for n in nums:
    v = n["values"].get("estimate")
    if v is None:
      v = n["values"].get("percent")
    if v is None:
      continue
    if v == 0:
      continue
    mag = 0
    x = abs(v)
    while x >= 10:
      x /= 10.0
      mag += 1
    while x < 1:
      x *= 10.0
      mag -= 1
    key = "%s:%d" % (n["kind"], mag)
    buckets.setdefault(key, []).append(n)
  groups = []
  for key, items in buckets.items():
    vals = {i["raw"] for i in items}
    if len(vals) >= 2 and len(items) >= 2:
      groups.append({"signature": key, "num_ids": [i["num_id"] for i in items],
                           "values": sorted(vals)})
  return groups
def infer_facet(text):
  t = norm(text)
  table = [
    ("design", ["设计", "对照", "随机", "盲法", "design", "control", "random", "endpoint", "假设"]),
    ("variables", ["变量", "定义", "切点", "编码", "variable", "coding", "exposure", "cut-point"]),
    ("statistics", ["统计", "检验", "多重", "模型", "p值", "置信", "statistic", "model", "test"]),
    ("sample_size", ["样本", "效能", "把握度", "失访", "sample", "power", "attrition"]),
    ("reporting", ["报告", "表", "图", "结果", "report", "table", "figure", "result"]),
  ]
  for facet, words in table:
    if any(w in t for w in words):
      return facet
  return "reporting"
def load_requirements(case, task_text):
  reqs = []
  for line in (task_text or "").splitlines():
    s = line.strip()
    if not s:
      continue
    m = re.match(r"^(?:[-*+]|\d+[.)]|\[\s*[xX ]?\s*\])\s*(.+)$", s)
    if m:
      txt = m.group(1).strip()
    elif re.search(r"审查|检查|核对|review|check|verify|评估", s, re.I):
      txt = s
    else:
      continue
    if len(txt) < 4:
      continue
    reqs.append(txt[:300])
  if not reqs and isinstance(case, dict):
    for key in ("review_facets", "checks", "requirements", "focus", "must_check"):
      val = case.get(key)
      if isinstance(val, list):
        for item in val:
          if isinstance(item, str):
            reqs.append(item[:300])
          elif isinstance(item, dict):
            reqs.append(str(item.get("text") or item.get("name") or item)[:300])
  if not reqs:
    reqs = ["Review study design and control/grouping",
        "Review variable definitions, cut-points and coding",
        "Review statistical methods and multiplicity",
        "Review sample-size justification and power",
        "Review result reporting, effect sizes and confidence intervals"]
  out = []
  for i, txt in enumerate(reqs[:20], 1):
    out.append({"id": "REQ-%02d" % i, "text": txt,
          "facet": infer_facet(txt)})
  return out
def pick_manuscript(input_dir, case):
  files = [p for p in input_dir.rglob("*") if p.is_file()]
  skip = {"case.json", "task.md"}
  cands = [p for p in files if p.name not in skip and p.suffix.lower() not in {".json", ".yaml", ".yml"}]
  named = [p for p in cands if re.search(r"paper|manuscript|article|论文|稿件|正文", p.name, re.I)]
  pool = named or cands
  if not pool:
    return None
  return sorted(pool, key=lambda p: (-p.stat().st_size, str(p)))[0]
def detect_design(text):
  t = norm(text)
  rules = [
    ("rct", ["randomized controlled", "randomised controlled", "randomly assigned", "随机对照", "随机分组"]),
    ("cohort", ["cohort", "prospective follow-up", "retrospective cohort", "队列", "随访研究"]),
    ("case_control", ["case-control", "case control", "病例对照"]),
    ("cross_sectional", ["cross-sectional", "cross sectional", "survey", "横断面", "现况调查"]),
    ("diagnostic", ["sensitivity and specificity", "diagnostic accuracy", "roc curve", "诊断准确性", "灵敏度"]),
    ("animal", ["mice", "rats", "mouse", "rat model", "大鼠", "小鼠", "动物实验"]),
    ("cell", ["cell line", "in vitro", "细胞系", "体外实验"]),
    ("secondary", ["secondary analysis", "post hoc analysis of", "二次分析"]),
  ]
  for name, words in rules:
    for w in words:
      if w in t:
        return name, w
  return "observational", "no explicit design keyword"
def build_queue(lines, nums, reqs, sections, tables):
  items = []
  used_lines = set()
  def add(tier, facet, category, rule_id, item, line=None, source="", qtype=""):
    if len(items) >= 40 and tier == 1:
      return
    idx = len(items)
    loc = ""
    end = line
    if line:
      loc = "L%d" % line
      if qtype != "section":
        end = line
    items.append({"queue_id": "Q-%03d" % (idx + 1), "tier": tier,
                      "facet": facet, "category": category, "rule_id": rule_id,
                      "item": item, "line": line, "line_end": end,
                      "locator_hint": loc, "source": source, "qtype": qtype})
  for r in reqs:
    line = None
    for row in lines:
      if norm(r["text"])[:30] and norm(r["text"])[:30] in norm(row["text"]):
        line = row["line"]
        break
    add(1, r["facet"], "method" if r["facet"] in ("design", "variables") else "statistics",
      "REQ", r["text"], line, r["id"], "requirement")
    if len(items) >= 40:
      break
  for facet, cat, rule, item in FACETS:
    sec = {"design": "methods", "variables": "methods", "statistics": "methods",
               "sample_size": "methods", "reporting": "results"}[facet]
    rng = sections.get(sec) or sections.get("abstract")
    line = rng["start_line"] if rng else 1
    add(1, facet, cat, rule, item, line, "facet_anchor", "facet")
  for sec in ("abstract", "methods", "results", "discussion"):
    rng = sections.get(sec)
    if rng:
      add(1, "reporting" if sec in ("abstract", "results") else "design",
        "fact" if sec == "results" else "method",
        "REP-01" if sec in ("abstract", "results") else "DSG-01",
        "Walk the %s section for auditable claims" % sec,
        rng["start_line"], sec, "section")
  stat_kinds = {"p_value", "ci", "test_stat", "chi2", "df", "effect", "correlation", "mean_sd"}
  for n in nums:
    if n["kind"] in stat_kinds:
      add(1, "statistics", "statistics", "STA-01",
        "Check reported statistic: " + n["raw"], n["line"], n["num_id"], "stat")
      if len(items) >= 40:
        break
  for name, rule, label in NORMS:
    target = sections.get("methods") or sections.get("abstract")
    add(1, "sample_size" if name == "sample_size_justification" else "reporting",
      "norms", rule, label, target["start_line"] if target else None, name, "norms")
    if len(items) >= 40:
      break
  for n in nums:
    if len(items) >= 40:
      break
    if n["kind"] in ("percent", "n", "sample_size", "table_cell"):
      add(1, "reporting", "fact", "REP-02", "Check count/percentage: " + n["raw"],
        n["line"], n["num_id"], "count")
  for n in nums:
    if len(items) >= 40:
      break
    add(2, "variables", "method", "VAR-01", "Check variable definition near: " + n["raw"],
      n["line"], n["num_id"], "variable")
  for row in lines:
    if len(items) >= 120:
      break
    if len(row["text"].strip()) < 20:
      continue
    add(3, "reporting", "fact", "REP-01", "Read sentence", row["line"], "", "sentence")
  return items
def main():
  ap = argparse.ArgumentParser()
  ap.add_argument("--input", default="/input")
  ap.add_argument("--work", default="/app/work")
  args = ap.parse_args()
  start = time.time()
  input_dir = Path(args.input)
  work = Path(args.work)
  clean_work(work)
  (work / "text").mkdir(parents=True, exist_ok=True)
  (work / "findings").mkdir(parents=True, exist_ok=True)
  case = read_json(input_dir / "case.json", {}) or {}
  task_path = input_dir / "task.md"
  task_text = task_path.read_text(encoding="utf-8", errors="replace") if task_path.exists() else ""
  case_id = str(case.get("case_id") or case.get("caseId") or case.get("id") or "UNKNOWN")
  contract = case.get("output_contract") or case.get("outputContract") or {}
  primary = pick_manuscript(input_dir, case)
  docs = []
  degraded = []
  all_text = []
  if primary:
    pages, notes = extract_doc(primary)
    lines = build_lines(pages)
    text = "\n".join(r["text"] for r in lines)
    pages_n = max(1, len(pages))
    ratio = len(text.strip()) / float(pages_n)
    scanned = primary.suffix.lower() in PDF_EXT and ratio < 200
    if scanned:
      degraded.append("scanned_no_text_layer:" + primary.name)
    degraded.extend(notes)
    stem = primary.name.replace(".", "_")
    txt_name = stem + ".txt"
    lines_name = stem + ".lines.json"
    (work / "text" / txt_name).write_text(text, encoding="utf-8")
    (work / "text" / lines_name).write_text(
      json.dumps({"doc": primary.name, "line_count": len(lines),
            "page_count": pages_n, "line_map": not scanned,
            "lines": lines}, ensure_ascii=False, indent=1),
      encoding="utf-8")
    docs.append({"name": primary.name, "path": str(primary),
                     "text_path": "text/" + txt_name, "lines_path": "text/" + lines_name,
                     "chars": len(text), "pages": pages_n,
                     "chars_per_page": round(ratio, 1), "scanned": scanned,
                     "line_map": not scanned, "notes": notes})
    all_text.append(text)
  else:
    degraded.append("no_manuscript_found")
    lines = [{"line": 1, "page": 1, "text": ""}]
  full = "\n".join(all_text)
  sections, sec_conf = find_sections(lines)
  tables = find_tables(lines)
  nums = numbers_from(lines, tables)
  groups = compare_groups(nums)
  for n in nums:
    if n["line"]:
      n["locator"] = "%s:p%d:L%d" % (primary.name, n["page"] or 1, n["line"])
    elif n["table"]:
      n["locator"] = "%s:%s" % (primary.name if primary else "manuscript", n["table"])
  design, evidence = detect_design(full)
  reqs = load_requirements(case, task_text)
  queue = build_queue(lines, nums, reqs, sections, tables)
  skeleton = []
  for n in nums[:80]:
    vals = dict(n["values"])
    kind = n["kind"]
    if kind == "p_value":
      kind = "p_value"
    elif kind == "test_stat":
      kind = "test_stat"
    elif kind == "chi2":
      kind = "test_stat"
      vals["test"] = "CHI2"
    skeleton.append({"fact_id": "D-%03d" % (len(skeleton) + 1),
                         "kind": kind, "values": vals,
                         "reported_as": n["raw"], "role": "secondary",
                         "locator": n["locator"], "quote": n["sentence"] or n["raw"],
                         "table": n["table"], "duplicate_of": None, "note": ""})
  inventory = {"case_id": case_id, "input_dir": str(input_dir),
                 "task_present": task_path.exists(), "docs": docs or (
                     [{"name": "none", "path": "", "text_path": "text/none.txt",
                       "lines_path": "text/none.lines.json", "chars": 0,
                       "pages": 0, "chars_per_page": 0, "scanned": False,
                       "line_map": True, "notes": []}]),
                 "tools": {"pdftotext": bool(shutil.which("pdftotext")),
                           "pypdf": _has_pypdf()},
                 "design_type": design, "design_evidence": evidence,
                 "degraded": degraded, "output_contract": contract,
                 "requirements_count": len(reqs), "queue_count": len(queue),
                 "generated_at": "not_recorded"}
  _dump(work / "input_inventory.json", inventory)
  _dump(work / "sections.json", {"sections": sections, "tables": tables,
                                   "section_confidence": sec_conf})
  _dump(work / "numbers.json", {"candidates": nums, "comparison_groups": groups})
  _dump(work / "requirements.json", {"requirements": reqs})
  _dump(work / "queue.json", {"queue": queue, "batches": max(1, (min(len(queue), 40) + 7) // 8),
                "tier1": sum(1 for q in queue if q["tier"] == 1),
                "tier2": sum(1 for q in queue if q["tier"] == 2),
                "tier3": sum(1 for q in queue if q["tier"] == 3)})
  _dump(work / "stat_facts.skeleton.json",
          {"case_id": case_id, "facts": skeleton})
  if time.time() - start > 90:
    inventory["degraded"] = degraded + ["prepare_timeout"]
    _dump(work / "input_inventory.json", inventory)
  tier1 = sum(1 for q in queue if q["tier"] == 1)
  batches = max(1, (tier1 + 7) // 8)
  print("prepare: case_id=%s docs=%d chars=%d design=%s sections=%s confidence=%s"
          % (case_id, len(docs), len(full), design, len(sections), sec_conf))
  if degraded:
    print("degraded: " + ", ".join(degraded))
  print("queue: total=%d tier1=%d tier2=%d tier3=%d batches=%d"
          % (len(queue), tier1, sum(1 for q in queue if q["tier"] == 2),
             sum(1 for q in queue if q["tier"] == 3), batches))
  print("NEXT ACTION: write %d facts from stat_facts.skeleton.json to %s/stat_facts.json, "
          "then run python3 %s/recompute.py --work %s; queue has %d batches of 8"
          % (min(len(skeleton), 40), work, Path(__file__).resolve().parent, work, batches))
  return 0
def _has_pypdf():
  try:
    import pypdf  # noqa: F401
    return True
  except Exception:
    return False
def _dump(path, obj):
  path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
if __name__ == "__main__":
  sys.exit(main())
