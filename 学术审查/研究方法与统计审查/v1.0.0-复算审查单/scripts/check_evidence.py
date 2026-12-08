#!/usr/bin/env python3
"""Fail-closed evidence gate. Reads only; exits 1 on any hard failure.
Gate order follows references/output-schema.md: required fields, verbatim quote,
locator bounds, reported-value lookup, numeric/absence consistency, enums and
severity combinations, rule registry, case identity and uniqueness, requirement
and coverage accounting, identifier provenance.
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
try:
  from verify_absence import ELEMENTS
except Exception:
  ELEMENTS = {}
FACETS = {"design", "variables", "statistics", "sample_size", "reporting"}
CATEGORIES = {"fact", "citation_support", "method", "statistics", "argument", "norms"}
DEFECTS = {"error", "insufficient", "norms", "suggestion"}
STATES = {"issue", "needs_review"}
SEVERITIES = {"critical", "major", "minor", "suggestion"}
CONFIDENCE = {"high", "medium", "low"}
SEV_RANK = {"suggestion": 0, "minor": 1, "major": 2, "critical": 3}
REQUIRED = ["finding_id", "queue_item", "facet", "category", "rule_id",
      "defect_class", "state", "severity", "locator", "quote",
      "impact", "basis", "revision", "recheck"]
def norm(s):
  s = unicodedata.normalize("NFKC", s or "")
  s = s.replace("\u00ad", "").replace("\u2010", "-").replace("\u2011", "-")
  return re.sub(r"\s+", " ", s).strip().lower()
def load_json(path, default=None):
  try:
    return json.loads(Path(path).read_text(encoding="utf-8"))
  except Exception:
    return default
def load_docs(work, inventory):
  docs = {}
  for d in inventory.get("docs", []):
    name = d.get("name")
    data = load_json(work / d.get("lines_path", ""), {}) or {}
    if name and data.get("lines"):
      docs[name] = data
  if not docs:
    for p in sorted((work / "text").glob("*.lines.json")):
      data = load_json(p, {}) or {}
      if data.get("doc"):
        docs[data["doc"]] = data
  return docs
def parse_locator(loc):
  loc = (loc or "").strip()
  m = re.match(r"^(?P<doc>.+?):p(?P<p1>\d+)(?::L(?P<l1>\d+)(?:-L?(?P<l2>\d+))?)?$", loc)
  if m:
    return {"doc": m.group("doc"), "p1": int(m.group("p1")),
        "p2": int(m.group("p1")),
        "l1": int(m.group("l1")) if m.group("l1") else None,
        "l2": int(m.group("l2") or m.group("l1")) if m.group("l1") else None,
        "table": None}
  m = re.match(r"^(?P<doc>.+?):L(?P<l1>\d+)(?:-L?(?P<l2>\d+))?$", loc)
  if m:
    return {"doc": m.group("doc"), "p1": 1, "p2": 10 ** 9,
        "l1": int(m.group("l1")), "l2": int(m.group("l2") or m.group("l1")),
        "table": None}
  m = re.match(r"^(?P<doc>.+?):(?P<table>Table\s*\d+(?::r\d+:c\d+)?)$", loc, re.I)
  if m:
    return {"doc": m.group("doc"), "p1": 1, "p2": 10 ** 9,
        "l1": None, "l2": None, "table": m.group("table")}
  return None
def locator_text(loc, docs, sections):
  p = parse_locator(loc)
  if not p:
    return None, "locator_unparsable"
  data = docs.get(p["doc"])
  if not data:
    return None, "doc_not_found"
  lines = data.get("lines") or []
  if p["table"]:
    tables = (sections or {}).get("tables", [])
    tid = re.match(r"(Table\s*\d+)", p["table"], re.I)
    tname = tid.group(1).lower() if tid else ""
    table = next((t for t in tables if t.get("table_id", "").lower() == tname), None)
    if not table:
      return None, "table_not_found"
    m = re.search(r":r(\d+):c(\d+)", p["table"])
    rows = table.get("rows", [])
    if m:
      r, c = int(m.group(1)), int(m.group(2))
      if r < 1 or r > len(rows):
        return None, "table_row_out_of_range"
      if c < 1 or c > len(rows[r - 1].get("cells", [])):
        return None, "table_col_out_of_range"
      return rows[r - 1]["cells"][c - 1], "ok"
    return "\n".join(" | ".join(x.get("cells", [])) for x in rows), "ok"
  if p["l1"] is not None:
    if p["l2"] > len(lines):
      return None, "line_out_of_range"
    picked = [r for r in lines if p["l1"] <= r["line"] <= p["l2"]]
  else:
    if p["p1"] > (data.get("page_count") or 1):
      return None, "page_out_of_range"
    picked = [r for r in lines if p["p1"] <= r.get("page", 1) <= p["p2"]]
  if not picked:
    return None, "locator_empty"
  return "\n".join(r["text"] for r in picked), "ok"
def value_in_text(value, text):
  if value is None:
    return False
  v = norm(str(value))
  t = norm(text)
  cands = {v}
  if v.startswith("p="):
    cands.add(v[2:])
  if v.startswith("p"):
    cands.add(v.lstrip("p").lstrip("= "))
  cands.add(v.replace("p=", "").replace(" ", ""))
  if v.startswith("0."):
    cands.add(v[1:])
  return any(c and (c in t or c.replace(" ", "") in t.replace(" ", "")) for c in cands)
def parse_registry(path):
  out = {}
  if not path.exists():
    return out
  for line in path.read_text(encoding="utf-8").splitlines():
    if not line.strip().startswith("|"):
      continue
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    if len(cells) < 4 or not re.match(r"^[A-Z]{2,4}-\d{2}$", cells[0]):
      continue
    cap = cells[3].lower()
    caps = re.findall(r"suggestion|minor|major|critical", cap)
    out[cells[0]] = max((SEV_RANK[c] for c in caps), default=2)
  return out
def strings(obj):
  if isinstance(obj, str):
    yield obj
  elif isinstance(obj, dict):
    for v in obj.values():
      for x in strings(v):
        yield x
  elif isinstance(obj, list):
    for v in obj:
      for x in strings(v):
        yield x
def check_fabrication(finding, corpus):
  bad = []
  patterns = [r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+",
        r"https?://[^\s)\]\"']+",
        r"(?:version|v)\s*\d+(?:\.\d+)+",
        r"(?:grant|fund|基金)\s*(?:no\.?|number)?\s*[A-Z]{1,5}\d{4,}"]
  for s in strings(finding):
    for pat in patterns:
      for m in re.findall(pat, s, re.I):
        if norm(m) not in corpus:
          bad.append(m)
  return sorted(set(bad))
def validate_finding(f, docs, sections, registry, recompute, design, corpus,
                     finding_ids, loc_rule, errors, absmap=None):
  fid = f.get("finding_id") or "?"
  for key in REQUIRED:
    if f.get(key) in (None, "", [], {}):
      errors.append(("missing_field", "%s missing %s" % (fid, key)))
  if f.get("facet") not in FACETS:
    errors.append(("enum", "%s bad facet" % fid))
  if f.get("category") not in CATEGORIES:
    errors.append(("enum", "%s bad category" % fid))
  if f.get("defect_class") not in DEFECTS:
    errors.append(("enum", "%s bad defect_class" % fid))
  if f.get("state") not in STATES:
    errors.append(("enum", "%s bad state" % fid))
  if f.get("severity") not in SEVERITIES:
    errors.append(("enum", "%s bad severity" % fid))
  if f.get("confidence") not in CONFIDENCE:
    errors.append(("enum", "%s bad confidence" % fid))
  if fid in finding_ids:
    errors.append(("duplicate_finding_id", fid))
  finding_ids.add(fid)
  loc = f.get("locator")
  text, why = locator_text(loc, docs, sections)
  if text is None:
    errors.append(("locator_invalid", "%s %s %s" % (fid, loc, why)))
  else:
    if norm(f.get("quote")) not in norm(text):
      errors.append(("quote_unverified", "%s quote not in %s" % (fid, loc)))
    for alt in f.get("also_at") or []:
      atext, awhy = locator_text(alt.get("locator"), docs, sections)
      if atext is None:
        errors.append(("locator_invalid", "%s also_at %s" % (fid, awhy)))
      elif norm(alt.get("quote")) not in norm(atext):
        errors.append(("quote_unverified", "%s also_at quote" % fid))
    for rv in f.get("reported_values") or []:
      if not value_in_text(rv.get("value"), text):
        errors.append(("reported_value_unverified",
                               "%s %s=%s" % (fid, rv.get("name"), rv.get("value"))))
  key = (loc, f.get("rule_id"))
  if key in loc_rule:
    errors.append(("duplicate_locator_rule", "%s %s %s" % (fid, loc, f.get("rule_id"))))
  loc_rule.add(key)
  dc, sev, state = f.get("defect_class"), f.get("severity"), f.get("state")
  if dc == "suggestion" and sev != "suggestion":
    errors.append(("severity_combo", "%s suggestion class needs suggestion severity" % fid))
  if sev == "suggestion" and dc != "suggestion":
    errors.append(("severity_combo", "%s suggestion severity needs suggestion class" % fid))
  if dc == "norms" and sev not in ("minor", "major"):
    errors.append(("severity_combo", "%s norms severity" % fid))
  if dc == "insufficient" and sev not in ("minor", "major"):
    errors.append(("severity_combo", "%s insufficient severity" % fid))
  if state == "needs_review" and SEV_RANK.get(sev, 0) > SEV_RANK["major"]:
    errors.append(("severity_combo", "%s needs_review above major" % fid))
  if sev == "critical":
    if dc != "error" or not f.get("impact"):
      errors.append(("critical_gate", "%s critical requires error + impact" % fid))
    rc = f.get("recompute") or {}
    ok = (rc.get("status") == "inconsistent") or (
      f.get("design_fatal") is True and f.get("why_main_claim_fails"))
    if not ok:
      errors.append(("critical_gate", "%s critical without R-conflict/design_fatal" % fid))
  rid = f.get("rule_id")
  if rid not in registry:
    errors.append(("rule_unknown", "%s rule %s" % (fid, rid)))
  elif registry[rid] < SEV_RANK.get(sev, 0):
    errors.append(("rule_severity_cap", "%s %s exceeds %s" % (fid, sev, rid)))
  numeric = bool(f.get("reported_values"))
  rc = f.get("recompute")
  if numeric:
    if not rc and "not_recomputable" not in norm(f.get("basis")):
      errors.append(("numeric_without_recompute", fid))
    if rc:
      if rc.get("check") not in {"R%d" % i for i in range(1, 15)}:
        errors.append(("recompute_unknown", "%s %s" % (fid, rc.get("check"))))
      matches = [c for c in recompute.get("checks", [])
                       if c.get("check") == rc.get("check")
                       and c.get("status") == rc.get("status")
                       and (not rc.get("fact_id") or c.get("fact_id") == rc.get("fact_id"))]
      if not matches:
        errors.append(("recompute_not_recorded", "%s %s/%s" % (fid, rc.get("check"), rc.get("status"))))
      if rc.get("status") == "inconsistent" and dc != "error":
        errors.append(("recompute_class", "%s inconsistent needs error" % fid))
      if rc.get("status") == "indeterminate" and not (dc == "insufficient" and state == "needs_review"):
        errors.append(("recompute_class", "%s indeterminate needs insufficient+needs_review" % fid))
      if rc.get("status") == "unspecified" and dc not in ("insufficient", "suggestion"):
        errors.append(("recompute_class", "%s unspecified class" % fid))
  ab = f.get("absence")
  if ab:
    eid = ab.get("element_id")
    spec = ELEMENTS.get(eid)
    if not spec:
      errors.append(("absence_unproven", "%s element not in table" % fid))
    else:
      key = (ab.get("claim_id"), eid, ab.get("scope"))
      proven = None
      if absmap:
        proven = absmap.get(key) or absmap.get((None, eid, ab.get("scope")))
      if proven is None:
        errors.append(("absence_unproven", "%s no verified absence claim" % fid))
      elif proven.get("verified") is not True or int(proven.get("hits", -1)) != 0:
        errors.append(("absence_unproven", "%s claim not verified (hits=%s)"
                               % (fid, proven.get("hits"))))
      elif not proven.get("applicable", True):
        errors.append(("element_not_applicable", "%s %s vs %s" % (fid, eid, design)))
      if ab.get("verified") is not True or int(ab.get("hits", -1)) != 0:
        errors.append(("absence_unproven", "%s verified/hits" % fid))
      licensed = {norm(t) for t in spec["terms"]}
      if any(norm(t) not in licensed for t in ab.get("terms", [])):
        errors.append(("absence_unproven", "%s unlicensed term" % fid))
      if ab.get("scope") not in ("document", "section", "locator"):
        errors.append(("absence_unproven", "%s scope" % fid))
      if "all" not in spec["applies_to"] and design not in spec["applies_to"]:
        errors.append(("element_not_applicable", "%s %s vs %s" % (fid, eid, design)))
  elif dc == "norms":
    errors.append(("absence_unproven", "%s norms without absence block" % fid))
  bad = check_fabrication(f, corpus)
  if bad:
    errors.append(("fabricated_identifier", "%s %s" % (fid, ", ".join(bad[:3]))))
def main():
  ap = argparse.ArgumentParser()
  ap.add_argument("--work", default="/app/work")
  ap.add_argument("--strict", action="store_true")
  ap.add_argument("--result", default=None)
  ap.add_argument("--final", action="store_true")
  args = ap.parse_args()
  work = Path(args.work)
  errors = []
  inventory = load_json(work / "input_inventory.json", {}) or {}
  sections = load_json(work / "sections.json", {}) or {}
  queue = load_json(work / "queue.json", {}) or {}
  recompute = load_json(work / "recompute.json", {}) or {}
  docs = load_docs(work, inventory)
  registry = parse_registry(Path(__file__).resolve().parent.parent / "references" / "rule-registry.md")
  corpus = norm("\n".join("\n".join(r["text"] for r in data.get("lines", []))
              for data in docs.values()))
  design = inventory.get("design_type", "observational")
  case_id = inventory.get("case_id")
  batches = sorted((work / "findings").glob("batch_*.json")) if (work / "findings").exists() else []
  findings, clean = [], []
  for path in batches:
    data = load_json(path, {}) or {}
    bid = data.get("batch_id", path.stem)
    if str(data.get("case_id")) != str(case_id):
      errors.append(("case_mismatch", "%s %s != %s" % (bid, data.get("case_id"), case_id)))
    findings.extend(data.get("findings", []))
    clean.extend(data.get("checked_clean", []))
  result = None
  if args.result:
    result = load_json(args.result, {}) or {}
    findings = result.get("findings", [])
    clean = (result.get("evidence") or {}).get("checked_clean", [])
    case_id = result.get("case_id") or case_id
  absmap = {}
  for c in (load_json(work / "absence.json", {}) or {}).get("claims", []):
    absmap[(c.get("claim_id"), c.get("element_id"), c.get("scope"))] = c
    absmap.setdefault((None, c.get("element_id"), c.get("scope")), c)
  finding_ids, loc_rule = set(), set()
  for f in findings:
    if not f.get("queue_item"):
      errors.append(("queue_item_missing", "%s has no queue_item" % f.get("finding_id")))
  for f in findings:
    if str(f.get("case_id") or case_id) != str(case_id):
      errors.append(("case_mismatch", "%s finding case_id" % f.get("finding_id")))
    validate_finding(f, docs, sections, registry, recompute, design, corpus,
                         finding_ids, loc_rule, errors, absmap)
  for c in clean:
    if not c.get("ad_hoc") and not c.get("queue_item"):
      errors.append(("queue_item_missing", "checked_clean without queue_item"))
    if c.get("facet") not in FACETS:
      errors.append(("enum", "checked_clean bad facet"))
    ltext, why = locator_text(c.get("locator"), docs, sections)
    if ltext is None:
      errors.append(("locator_invalid", "checked_clean %s" % why))
    if not c.get("basis"):
      errors.append(("missing_field", "checked_clean missing basis"))
  if args.final or args.result:
    reqs = load_json(work / "requirements.json", {}).get("requirements", [])
    addressed = set()
    for f in findings:
      if f.get("requirement_id"):
        addressed.add(f["requirement_id"])
      if f.get("queue_item"):
        addressed.add(f["queue_item"])
    for c in clean:
      if c.get("queue_item"):
        addressed.add(c["queue_item"])
    # result mode checks its own requirements array
    if result is not None:
      for r in result.get("requirements", []):
        if not (r.get("addressed_by") or r.get("state") == "not_applicable"):
          errors.append(("requirement_uncovered", str(r.get("id"))))
        if r.get("state") == "not_applicable" and not r.get("reason"):
          errors.append(("requirement_uncovered", str(r.get("id")) + " no reason"))
  if result is not None:
    cov = result.get("coverage") or {}
    states = cov.get("item_states") or {}
    total = cov.get("queue_total")
    if not isinstance(total, int):
      errors.append(("accounting", "queue_total missing"))
    else:
      if sum(states.get(k, 0) for k in ("pass", "issue", "needs_review", "not_checked")) != total:
        errors.append(("accounting", "item_states sum != queue_total"))
      if states.get("issue", 0) + states.get("needs_review", 0) + states.get("pass", 0) != cov.get("adjudicated"):
        errors.append(("accounting", "item_states != adjudicated"))
      if states.get("not_checked", 0) != len(cov.get("not_checked") or []):
        errors.append(("accounting", "not_checked count mismatch"))
    ch = result.get("changes") or []
    if sum(int(c.get("adjudicated", 0)) for c in ch) != cov.get("adjudicated"):
      errors.append(("accounting", "changes adjudicated != coverage.adjudicated"))
    if sum(int(c.get("findings", 0)) for c in ch) != len(result.get("findings", [])):
      errors.append(("accounting", "changes findings != findings count"))
  seen = set()
  for code, msg in errors:
    if (code, msg) in seen:
      continue
    seen.add((code, msg))
    print("ERROR %s: %s" % (code, msg))
  if errors:
    print("check: FAIL errors=%d findings=%d clean=%d" % (len(seen), len(findings), len(clean)))
    return 1
  print("check: PASS findings=%d clean=%d rules=%d design=%s case_id=%s"
          % (len(findings), len(clean), len(registry), design, case_id))
  return 0
if __name__ == "__main__":
  sys.exit(main())
