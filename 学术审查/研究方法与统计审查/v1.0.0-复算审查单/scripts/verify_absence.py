#!/usr/bin/env python3
"""Falsifiable absence proof (A-table).
A "not reported" claim is accepted only when every term licensed for that
element returns zero hits in the declared scope. Terms are taken from a fixed
element table, never invented by the caller.
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
ELEMENTS = {
  "sample_size_justification": {
    "terms": ["sample size", "sample-size", "power calculation", "power analysis",
                  "statistical power", "样本量", "样本含量", "检验效能", "把握度", "功效"],
    "applies_to": ["all"], "default_severity": "major",
    "guideline": "STROBE 10 / CONSORT 7a"},
  "randomization": {
    "terms": ["randomization", "randomisation", "randomly assigned", "random sequence",
                  "随机化", "随机分组", "随机分配", "随机序列"],
    "applies_to": ["rct"], "default_severity": "major",
    "guideline": "CONSORT 8a"},
  "allocation_concealment": {
    "terms": ["allocation concealment", "sealed envelope", "central allocation",
                  "分配隐藏", "分配 concealment", "密封信封"],
    "applies_to": ["rct"], "default_severity": "major",
    "guideline": "CONSORT 9"},
  "blinding": {
    "terms": ["blinding", "blinded", "masking", "double-blind", "single-blind",
                  "盲法", "双盲", "单盲", "设盲"],
    "applies_to": ["rct"], "default_severity": "major",
    "guideline": "CONSORT 11a"},
  "primary_endpoint": {
    "terms": ["primary endpoint", "primary outcome", "primary end point",
                  "main outcome", "主要终点", "主要结局", "主要指标"],
    "applies_to": ["all"], "default_severity": "major",
    "guideline": "CONSORT 6a / STROBE 5"},
  "missing_data": {
    "terms": ["missing data", "missing value", "missing values", "missingness",
                  "complete case", "multiple imputation", "imputation",
                  "缺失值", "缺失数据", "缺失情况", "完整病例", "多重插补", "填补"],
    "applies_to": ["all"], "default_severity": "major",
    "guideline": "STROBE 12c / CONSORT 16"},
  "multiplicity": {
    "terms": ["multiple comparison", "multiple comparisons", "multiplicity",
                  "bonferroni", "holm", "false discovery", "family-wise",
                  "多重比较", "多重检验", "多重校正", "校正"],
    "applies_to": ["all"], "default_severity": "major",
    "guideline": "STROBE 12b / CONSORT 18"},
  "effect_ci": {
    "terms": ["confidence interval", "95% ci", "effect size", "confidence intervals",
                  "置信区间", "效应量", "可信区间"],
    "applies_to": ["all"], "default_severity": "major",
    "guideline": "STROBE 16a / CONSORT 17a"},
  "exact_p": {
    "terms": ["exact p", "p value", "p-value", "p =", "p<", "p <",
                  "精确 p", "p值", "p 值"],
    "applies_to": ["all"], "default_severity": "minor",
    "guideline": "STROBE 16b"},
  "model_covariates": {
    "terms": ["covariate", "covariates", "adjusted for", "confounder",
                  "regression model", "协变量", "校正因素", "混杂因素", "回归模型"],
    "applies_to": ["all"], "default_severity": "major",
    "guideline": "STROBE 16a"},
  "ethics": {
    "terms": ["ethics committee", "ethical approval", "institutional review board",
                  "informed consent", "伦理委员会", "伦理审批", "知情同意"],
    "applies_to": ["all"], "default_severity": "minor",
    "guideline": "STROBE 22 / CONSORT 25"},
  "data_availability": {
    "terms": ["data availability", "data are available", "data available",
                  "upon reasonable request", "数据可用性", "数据可获取", "数据共享"],
    "applies_to": ["all"], "default_severity": "minor",
    "guideline": "journal policy"},
  "conflicts_funding": {
    "terms": ["conflict of interest", "conflicts of interest", "competing interests",
                  "funding", "grant", "利益冲突", "资助", "基金"],
    "applies_to": ["all"], "default_severity": "minor",
    "guideline": "ICMJE"},
  "trial_registration": {
    "terms": ["trial registration", "registered at", "clinicaltrials.gov",
                  "chictr", "isrctn", "试验注册", "注册号"],
    "applies_to": ["rct"], "default_severity": "minor",
    "guideline": "CONSORT 23"},
  "animal_ethics": {
    "terms": ["animal ethics", "institutional animal care", "iacuc",
                  "animal welfare", "动物伦理", "实验动物"],
    "applies_to": ["animal"], "default_severity": "minor",
    "guideline": "ARRIVE 10"},
}
SECTION_ALIASES = {
  "abstract": ["abstract", "摘要"],
  "methods": ["methods", "method", "materials and methods", "方法", "材料与方法"],
  "statistical_analysis": ["statistical analysis", "statistics", "统计学处理", "统计分析"],
  "results": ["results", "结果"],
  "discussion": ["discussion", "讨论"],
  "references": ["references", "参考文献"],
}
def norm(s):
  s = unicodedata.normalize("NFKC", s or "")
  s = s.replace("\u00ad", "").replace("\u2010", "-").replace("\u2011", "-")
  s = re.sub(r"-\s*\n\s*", "", s)
  return re.sub(r"\s+", " ", s).strip().lower()
def load_json(path, default=None):
  try:
    return json.loads(Path(path).read_text(encoding="utf-8"))
  except Exception:
    return default
def doc_lines(work, inventory):
  docs = []
  for d in inventory.get("docs", []):
    data = load_json(work / d.get("lines_path", ""), {}) or {}
    lines = data.get("lines") or []
    if lines:
      docs.append({"name": d.get("name"), "lines": lines})
  if not docs:
    for p in sorted((work / "text").glob("*.lines.json")):
      data = load_json(p, {}) or {}
      if data.get("lines"):
        docs.append({"name": data.get("doc"), "lines": data["lines"]})
  return docs
def section_range(sections, span):
  secs = (sections or {}).get("sections", {})
  if span in secs:
    return secs[span]
  aliases = SECTION_ALIASES.get(span, [span])
  for key, rng in secs.items():
    if any(a in key for a in aliases):
      return rng
  for key, rng in secs.items():
    if any(a in norm(rng.get("heading", "")) for a in aliases):
      return rng
  return None
def all_lines(docs):
  out = []
  for d in docs:
    for row in d["lines"]:
      out.append((d["name"], row))
  return out
def search(docs, sections, scope, span):
  rows = all_lines(docs)
  if scope == "section":
    rng = section_range(sections, span)
    if rng:
      rows = [x for x in rows if rng["start_line"] <= x[1]["line"] <= rng["end_line"]]
    else:
      rows = []
  elif scope == "locator":
    m = re.match(r"^(?P<doc>.+?):p(?P<p1>\d+)(?::L(?P<l1>\d+)(?:-L?(?P<l2>\d+))?)?$", span or "")
    if m:
      p1, p2 = int(m.group("p1")), int(m.group("p1"))
      l1 = int(m.group("l1")) if m.group("l1") else None
      l2 = int(m.group("l2") or m.group("l1")) if m.group("l1") else None
      rows = [x for x in rows if x[0] == m.group("doc") and
          (p1 <= x[1].get("page", 1) <= p2) and
          (l1 is None or l1 <= x[1]["line"] <= l2)]
    else:
      rows = []
  return rows
def main():
  ap = argparse.ArgumentParser()
  ap.add_argument("--work", default="/app/work")
  args = ap.parse_args()
  work = Path(args.work)
  inventory = load_json(work / "input_inventory.json", {}) or {}
  sections = load_json(work / "sections.json", {}) or {}
  claims_data = load_json(work / "absence_claims.json", {}) or {}
  docs = doc_lines(work, inventory)
  design = inventory.get("design_type", "observational")
  out = []
  for claim in claims_data.get("claims", []):
    cid = claim.get("claim_id") or "AB-?"
    eid = claim.get("element_id")
    spec = ELEMENTS.get(eid)
    rejected = None
    if not spec:
      rejected = "element_not_in_table"
      spec = {"terms": [], "applies_to": [], "default_severity": "minor"}
    terms = claim.get("terms") or spec["terms"]
    norm_terms = [norm(t) for t in terms]
    licensed = {norm(t) for t in spec["terms"]}
    bad = [t for t in norm_terms if t not in licensed]
    if bad:
      rejected = "term_not_licensed:" + ",".join(bad[:3])
    applicable = "all" in spec["applies_to"] or design in spec["applies_to"]
    rows = search(docs, sections, claim.get("scope", "document"), claim.get("span", "document"))
    hits = []
    for name, row in rows:
      line_norm = norm(row["text"])
      if any(t and t in line_norm for t in norm_terms):
        hits.append("%s:p%s:L%s" % (name, row.get("page", 1), row["line"]))
    whole = norm("\n".join(row["text"] for _, row in rows))
    cross_line = any(t and t in whole for t in norm_terms) and not hits
    if cross_line and rows:
      hits.append("%s:p%s:L%s" % (rows[0][0], rows[0][1].get("page", 1),
                    rows[0][1]["line"]))
    verified = (rejected is None) and applicable and len(hits) == 0
    out.append({"claim_id": cid, "element_id": eid,
          "scope": claim.get("scope", "document"),
          "span": claim.get("span", "document"),
          "terms": terms, "hits": len(hits),
          "hit_locators": hits[:10], "verified": verified,
          "applicable": applicable,
          "reported_where": hits[:5] or None,
          "rejected_reason": rejected,
          "search_scope": claim.get("scope", "document"),
          "claimed_hits": claim.get("claimed_hits")})
  result = {"case_id": inventory.get("case_id"), "design_type": design,
              "claims": out}
  (work / "absence.json").write_text(
    json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
  v = sum(1 for x in out if x["verified"])
  print("absence: claims=%d verified=%d rejected_or_hit=%d design=%s"
          % (len(out), v, len(out) - v, design))
  for x in out:
    if not x["verified"]:
      print("  blocked: %s %s hits=%d reason=%s applicable=%s"
                  % (x["claim_id"], x["element_id"], x["hits"],
                     x["rejected_reason"], x["applicable"]))
  print("NEXT ACTION: keep only verified claims, write findings batches under %s/findings, "
          "then run check_evidence.py --strict" % work)
  return 0
if __name__ == "__main__":
  sys.exit(main())
