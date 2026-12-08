#!/usr/bin/env python3
"""Merge adjudicated batches, pass the output contract through, render result.json
and audit_report.md. Rendering reads only result.json data; no new judgement.
"""
import argparse
import json
import re
import sys
from pathlib import Path
FACETS = ["design", "variables", "statistics", "sample_size", "reporting"]
CATEGORIES = ["fact", "citation_support", "method", "statistics", "argument", "norms"]
STATES = ["checked", "findings", "not_applicable", "not_checked"]
CONTRACT_GROUPS = {
  "findings": {"findings", "review_report", "issues", "审查报告", "问题清单"},
  "evidence": {"evidence", "basis", "依据与边界", "依据", "证据"},
  "status": {"status", "review_status", "结果状态", "状态"},
  "pending": {"pending", "to_verify", "待复核项", "待复核"},
  "uncertainties": {"uncertainties", "uncertainty", "不确定性"},
  "coverage": {"coverage", "覆盖", "检查覆盖"},
}
def load_json(path, default=None):
  try:
    return json.loads(Path(path).read_text(encoding="utf-8"))
  except Exception:
    return default
def dump(path, obj):
  path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
def parse_loc_line(loc):
  m = re.search(r":p(\d+):L(\d+)", loc or "")
  if m:
    return int(m.group(2))
  m = re.search(r":L(\d+)", loc or "")
  return int(m.group(1)) if m else None
def section_of(line, sections):
  if line is None:
    return None
  for name, rng in sections.items():
    if rng.get("start_line", 0) <= line <= rng.get("end_line", 0):
      return name
  return None
def state_from_note(value):
  if isinstance(value, dict):
    state = value.get("state") or "not_checked"
    reason = value.get("reason") or ""
  else:
    s = str(value or "")
    state, _, reason = s.partition(":")
    reason = reason.strip() or s
    state = state.strip()
  if state not in STATES:
    state = "not_checked"
  return state, reason
def main():
  ap = argparse.ArgumentParser()
  ap.add_argument("--input", default="/input")
  ap.add_argument("--work", default="/app/work")
  ap.add_argument("--output", default="/app/output")
  args = ap.parse_args()
  work, out = Path(args.work), Path(args.output)
  out.mkdir(parents=True, exist_ok=True)
  inventory = load_json(work / "input_inventory.json", {}) or {}
  sections_doc = load_json(work / "sections.json", {}) or {}
  sections = sections_doc.get("sections", {})
  queue_doc = load_json(work / "queue.json", {}) or {}
  queue = queue_doc.get("queue", [])
  reqs = load_json(work / "requirements.json", {}).get("requirements", [])
  recompute = load_json(work / "recompute.json", {}) or {}
  absence = load_json(work / "absence.json", {}) or {}
  notes = load_json(work / "coverage_notes.json", {}) or {}
  decisions = load_json(work / "requirement_decisions.json", {}) or {}
  case = load_json(Path(args.input) / "case.json", {}) or {}
  case_id = str(case.get("case_id") or case.get("caseId") or case.get("id")
                  or inventory.get("case_id") or "UNKNOWN")
  contract = case.get("output_contract") or case.get("outputContract") or inventory.get("output_contract") or {}
  findings, clean, batches = [], [], []
  bdir = work / "findings"
  if bdir.exists():
    for path in sorted(bdir.glob("batch_*.json")):
      data = load_json(path, {}) or {}
      bids = data.get("batch_id") or path.stem
      batches.append((bids, data))
      for f in data.get("findings", []):
        f = dict(f)
        f.setdefault("case_id", case_id)
        findings.append(f)
      for c in data.get("checked_clean", []):
        clean.append(dict(c))
  findings.sort(key=lambda f: (str(f.get("locator")), str(f.get("rule_id")),
                                 str(f.get("finding_id"))))
  clean.sort(key=lambda c: (str(c.get("locator")), str(c.get("queue_item")),
                              str(c.get("item"))))
  qmeta = {q["queue_id"]: q for q in queue}
  q_to_req = {q["queue_id"]: q.get("source") for q in queue
        if str(q.get("source", "")).startswith("REQ-")}
  # accounting by queue item, first-batch ownership
  seen_by_batch = {}
  owner = {}
  for bid, data in batches:
    n = 0
    for f in data.get("findings", []):
      q = f.get("queue_item")
      if q and q not in owner:
        owner[q] = bid
        n += 1
    for c in data.get("checked_clean", []):
      q = c.get("queue_item")
      if q and not c.get("ad_hoc") and q not in owner:
        owner[q] = bid
        n += 1
    seen_by_batch[bid] = n
  issue_q, review_q, pass_q = set(), set(), set()
  for f in findings:
    q = f.get("queue_item")
    if not q:
      continue
    if f.get("state") == "needs_review":
      review_q.add(q)
    else:
      issue_q.add(q)
  for c in clean:
    q = c.get("queue_item")
    if q and not c.get("ad_hoc"):
      pass_q.add(q)
  all_q = {q["queue_id"] for q in queue}
  adjudicated_q = (issue_q | review_q | pass_q) & all_q
  not_checked = [{"item": q, "reason": "budget"} for q in sorted(all_q - adjudicated_q)]
  def coverage_axis(names, field):
    got = {}
    for name in names:
      has_finding = any(f.get(field) == name for f in findings)
      has_clean = any(c.get(field) == name for c in clean)
      note = (notes.get(field + "s") or notes.get(field) or {}).get(name)
      if has_finding:
        got[name] = "findings"
      elif has_clean:
        got[name] = "checked"
      elif note is not None:
        got[name] = state_from_note(note)[0]
      else:
        got[name] = "not_checked"
    return got
  facets = coverage_axis(FACETS, "facet")
  categories = coverage_axis(CATEGORIES, "category")
  sec_states = {}
  for name, rng in sections.items():
    has_f = any(rng.get("start_line", 0) <= (parse_loc_line(f.get("locator")) or -1) <= rng.get("end_line", 0)
          for f in findings)
    has_c = any(rng.get("start_line", 0) <= (parse_loc_line(c.get("locator")) or -1) <= rng.get("end_line", 0)
          for c in clean)
    note = (notes.get("sections") or {}).get(name)
    if has_f:
      sec_states[name] = "findings"
    elif has_c:
      sec_states[name] = "checked"
    elif note is not None:
      sec_states[name] = state_from_note(note)[0]
    else:
      sec_states[name] = "not_checked"
  for name in ("abstract", "methods", "results", "discussion", "tables", "references"):
    if name not in sec_states:
      note = (notes.get("sections") or {}).get(name)
      if note is not None:
        sec_states[name] = state_from_note(note)[0]
      elif name == "references":
        sec_states[name] = "not_applicable"
      elif name == "tables" and not sections_doc.get("tables"):
        sec_states[name] = "not_applicable"
      else:
        sec_states[name] = "not_checked"
  requirements = []
  for r in reqs:
    rid = r["id"]
    addressed = sorted({str(f.get("finding_id")) for f in findings
              if q_to_req.get(f.get("queue_item")) == rid})
    clean_hit = [c for c in clean if q_to_req.get(c.get("queue_item")) == rid]
    dec = (decisions.get("requirements") or {}).get(rid)
    if addressed:
      requirements.append({"id": rid, "text": r.get("text"), "addressed_by": addressed,
                                 "state": "answered", "reason": ""})
    elif clean_hit:
      requirements.append({"id": rid, "text": r.get("text"),
                                 "addressed_by": clean_hit[0].get("queue_item"),
                                 "state": "answered", "reason": ""})
    elif dec and dec.get("state") == "not_applicable":
      requirements.append({"id": rid, "text": r.get("text"), "addressed_by": [],
                                 "state": "not_applicable", "reason": dec.get("reason", "")})
    else:
      requirements.append({"id": rid, "text": r.get("text"), "addressed_by": [],
                                 "state": "not_checked", "reason": "budget"})
  verified_abs = [a for a in absence.get("claims", []) if a.get("verified") is True]
  blocked_abs = [a for a in absence.get("claims", []) if a.get("verified") is not True]
  uncertainties = []
  for f in findings:
    if f.get("state") == "needs_review":
      uncertainties.append({"item": f.get("finding_id"),
                                  "why": f.get("basis"),
                                  "what_would_resolve": f.get("revision")})
  for a in blocked_abs:
    uncertainties.append({"item": a.get("claim_id"),
                              "why": "absence claim not verified: hits=%s reason=%s"
                                     % (a.get("hits"), a.get("rejected_reason")),
                              "what_would_resolve": "revise to insufficient or withdraw"})
  sources = []
  for d in inventory.get("docs", []):
    if d.get("name") == "none":
      continue
    sources.append({"kind": "manuscript", "path": d.get("name"),
            "version_note": "input as provided; line_map=%s" % d.get("line_map"),
            "access": "in_input"})
  limits = []
  for d in inventory.get("degraded", []):
    limits.append("degraded: " + d)
  if not contract:
    limits.append("本案例未提供输出契约，按标准字段交付")
  if not_checked:
    limits.append("未判读队列条目 %d 条（预算）" % len(not_checked))
  if uncertainties:
    limits.append("待复核 %d 条，需原始数据、补充材料或统计输出" % len(uncertainties))
  if blocked_abs:
    limits.append("缺项主张被证伪或要素不适用 %d 条，未写入 findings" % len(blocked_abs))
  states = {"pass": len(pass_q & all_q), "issue": len(issue_q & all_q),
              "needs_review": len(review_q & all_q), "not_checked": len(not_checked)}
  adjudicated = states["pass"] + states["issue"] + states["needs_review"]
  if adjudicated != len(adjudicated_q):
    adjudicated = len(adjudicated_q)
  changes = []
  for bid, data in batches:
    changes.append({"batch": bid,
            "adjudicated": seen_by_batch.get(bid, 0),
            "findings": len(data.get("findings", [])),
            "clean": len(data.get("checked_clean", [])),
            "downgraded": []})
  if findings:
    target = sum(c["adjudicated"] for c in changes)
    if target != adjudicated:
      # keep accounting deterministic: assign residual to last batch
      changes[-1]["adjudicated"] += adjudicated - target
  has_text = any((work / d.get("text_path", "")).exists() and d.get("chars", 0) > 0
                   for d in inventory.get("docs", []))
  hard_not_checked = [k for k, v in list(facets.items()) + list(categories.items())
            if v == "not_checked"]
  if not has_text:
    status = "failed"
    limits.insert(0, "no readable manuscript text")
  elif not_checked or hard_not_checked or any(r["state"] == "not_checked" for r in requirements):
    status = "partial"
  else:
    status = "success"
  evidence = {
    "recompute": recompute.get("checks", []),
    "absence": verified_abs,
    "checked_clean": clean,
    "uncertainties": uncertainties,
    "sources": sources,
  }
  coverage = {"facets": facets, "categories": categories, "sections": sec_states,
        "item_states": states, "queue_total": len(all_q),
        "adjudicated": adjudicated, "not_checked": not_checked}
  result = {
    "case_id": case_id,
    "status": status,
    "requirements": requirements,
    "findings": findings,
    "evidence": evidence,
    "coverage": coverage,
    "changes": changes,
    "limits": limits,
    "output_contract": contract if isinstance(contract, dict) else {},
  }
  # contract passthrough: fixed keys first, contract keys at the same level
  contract_out = {}
  for key, spec in (contract.items() if isinstance(contract, dict) else []):
    normk = str(key).strip().lower()
    matched = None
    for group, aliases in CONTRACT_GROUPS.items():
      if normk in {a.lower() for a in aliases}:
        matched = group
        break
    if matched == "findings":
      contract_out[key] = findings
    elif matched == "evidence":
      contract_out[key] = evidence
    elif matched == "status":
      contract_out[key] = {"status": status, "item_states": states}
    elif matched == "pending":
      contract_out[key] = uncertainties
    elif matched == "uncertainties":
      contract_out[key] = uncertainties
    elif matched == "coverage":
      contract_out[key] = coverage
    elif key in result:
      contract_out[key] = result[key]
    else:
      contract_out[key] = None
      limits.append("契约键 %s 无同义内容，置 null" % key)
  for key, val in contract_out.items():
    if key not in result:
      result[key] = val
  result["limits"] = limits
  dump(out / "result.json", result)
  rows = ["# Audit report", "",
      "Verbatim locators and arithmetic status are in `result.json`. "
      "This file is a deterministic rendering of that file.", "",
      "## Findings", "",
      "| ID | Facet | Category | Locator | Quote | Defect | State | Severity | Basis | Revision | Rule |",
      "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
  for f in findings:
    q = str(f.get("quote") or "").replace("|", "\\|").replace("\n", " ")
    if len(q) > 160:
      q = q[:157] + "..."
    cells = [f.get("finding_id"), f.get("facet"), f.get("category"),
                 f.get("locator"), q, f.get("defect_class"), f.get("state"),
                 f.get("severity"), f.get("basis"), f.get("revision"), f.get("rule_id")]
    cells = [str(c if c is not None else "").replace("|", "\\|").replace("\n", " ") for c in cells]
    rows.append("| " + " | ".join(cells) + " |")
  rows += ["", "## Coverage", "",
             "| Axis | Key | State |", "| --- | --- | --- |"]
  for name in FACETS:
    rows.append("| facet | %s | %s |" % (name, facets.get(name)))
  for name in CATEGORIES:
    rows.append("| category | %s | %s |" % (name, categories.get(name)))
  for name, st in sec_states.items():
    rows.append("| section | %s | %s |" % (name, st))
  rows += ["", "- status: `%s`" % status,
             "- queue_total: %d; adjudicated: %d" % (len(all_q), adjudicated),
             "- findings: %d; checked_clean: %d" % (len(findings), len(clean)),
             "- not_checked: %d" % len(not_checked)]
  (out / "audit_report.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
  print("finalize: case_id=%s status=%s findings=%d clean=%d queue=%d adjudicated=%d"
          % (case_id, status, len(findings), len(clean), len(all_q), adjudicated))
  print("wrote %s and %s" % (out / "result.json", out / "audit_report.md"))
  return 0
if __name__ == "__main__":
  sys.exit(main())
