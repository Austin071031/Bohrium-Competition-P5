#!/usr/bin/env python3
"""Self-test: run the full chain on the illustrative fixture, then attack it.
Positive path: prepare -> facts -> recompute -> absence -> batches -> check ->
finalize. Negative path: quote tampering, fabricated DOI, critical without
impact, illegal severity pair, unrevised absence, out-of-range locator,
non-applicable element, accounting mismatch, missing queue_item. Degraded path:
no manuscript, abstract-only, scanned page, two-column PDF with a cross-page
table, mixed Chinese/English text.
"""
import argparse
import copy
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
FAILS = []
def need(cond, msg):
  if not cond:
    FAILS.append(msg)
    print("ASSERT FAIL: " + msg)
def run(args, cwd=ROOT, timeout=180):
  return subprocess.run([PY] + [str(a) for a in args], cwd=str(cwd),
                          capture_output=True, text=True, timeout=timeout)
def load(path, default=None):
  try:
    return json.loads(Path(path).read_text(encoding="utf-8"))
  except Exception:
    return default
def dump(path, obj):
  Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n",
                          encoding="utf-8")
def find(work, needle):
  inv = load(work / "input_inventory.json", {}) or {}
  for d in inv.get("docs", []):
    data = load(work / d.get("lines_path", ""), {}) or {}
    for row in data.get("lines", []):
      if needle in row["text"]:
        return d.get("name"), row
  raise AssertionError("needle not found: " + needle)
def loc(doc, row):
  return "%s:p%d:L%d" % (doc, row.get("page", 1), row["line"])
def base_finding(fid, facet, category, rule, defect, state, severity, locator, quote, **kw):
  f = {"finding_id": fid, "queue_item": kw.pop("queue_item", "Q-001"),
         "facet": facet, "category": category, "rule_id": rule,
         "defect_class": defect, "state": state, "severity": severity,
         "locator": locator, "quote": quote, "reported_values": [],
         "recompute": None, "absence": None, "reported_where": None,
         "design_fatal": False, "why_main_claim_fails": None, "also_at": [],
         "impact": "该句表述需按证据强度改写。",
         "basis": "按 %s 判定；原文见定位。" % rule,
         "revision": "按原文语言给出可直接替换的写法。",
         "counter_evidence_checked": True, "confidence": "high",
         "recheck": "打开 %s，核对逐字原文并重跑 recompute.py。" % locator}
  f.update(kw)
  return f
def build(work):
  cid = "example-minimal-001"
  d_p, r_p = find(work, "p = 0.048")
  d_t, r_t = find(work, "t(58) = 2.21")
  d_n, r_n = find(work, "A total of 120 participants")
  d_tab, r_tab = find(work, "| Total | 52 |")
  d_t2, r_t2 = find(work, "An additional t-test")
  d_nc, r_nc = find(work, "no control group")
  d_md, r_md = find(work, "median value")
  d_mt, r_mt = find(work, "two separate independent-samples")
  d_sa, r_sa = find(work, "### Statistical analysis")
  d_miss, r_miss = find(work, "Missing values were handled")
  d_pe, r_pe = find(work, "primary outcome was prespecified")
  d_mean, r_mean = find(work, "mean change in systolic blood pressure")
  d_cau, r_cau = find(work, "interpreted with caution")
  d_abs, r_abs = find(work, "**Methods.** We enrolled adults")
  facts = {"case_id": cid, "facts": [
    {"fact_id": "D-001", "kind": "p_value",
         "values": {"p": 0.048, "stat": 2.21, "df": 58, "test": "T"},
         "reported_as": "p = 0.048", "role": "primary", "locator": loc(d_p, r_p),
         "quote": r_p["text"], "table": None, "duplicate_of": "D-005", "note": ""},
    {"fact_id": "D-002", "kind": "n",
         "values": {"enrolled": 120, "excluded": 10, "lost": 8, "analyzed": 100},
         "reported_as": "100 analysed", "role": "descriptive", "locator": loc(d_n, r_n),
         "quote": r_n["text"], "table": None, "duplicate_of": None, "note": ""},
    {"fact_id": "D-003", "kind": "table_cell",
         "values": {"rows": [12, 18, 20], "total": 52},
         "reported_as": "52", "role": "descriptive", "locator": loc(d_tab, r_tab),
         "quote": r_tab["text"], "table": "Table 2:r6:c2", "duplicate_of": None, "note": ""},
    {"fact_id": "D-004", "kind": "test_stat",
         "values": {"stat": 2.40, "test": "T"},
         "reported_as": "t = 2.40", "role": "secondary", "locator": loc(d_t2, r_t2),
         "quote": r_t2["text"], "table": None, "duplicate_of": None, "note": ""},
    {"fact_id": "D-005", "kind": "p_value",
         "values": {"p": 0.031, "stat": 2.21, "df": 58, "test": "T"},
         "reported_as": "p = 0.031", "role": "primary", "locator": loc(d_t, r_t),
         "quote": r_t["text"], "table": None, "duplicate_of": "D-001", "note": ""},
  ]}
  dump(work / "stat_facts.json", facts)
  claims = {"claims": [
    {"claim_id": "AB-01", "element_id": "sample_size_justification",
         "scope": "document", "span": "document",
         "terms": ["sample size", "statistical power", "样本量"], "claimed_hits": 0},
    {"claim_id": "AB-02", "element_id": "missing_data",
         "scope": "document", "span": "document",
         "terms": ["missing data", "missing values", "缺失值"], "claimed_hits": 0},
    {"claim_id": "AB-03", "element_id": "missing_data",
         "scope": "section", "span": "statistical_analysis",
         "terms": ["missing data", "missing values"], "claimed_hits": 0},
    {"claim_id": "AB-04", "element_id": "primary_endpoint",
         "scope": "document", "span": "document",
         "terms": ["primary outcome"], "claimed_hits": 0},
    {"claim_id": "AB-05", "element_id": "randomization",
         "scope": "document", "span": "document",
         "terms": ["randomization", "随机化"], "claimed_hits": 0},
  ]}
  dump(work / "absence_claims.json", claims)
  findings = [
    base_finding("F-001", "design", "method", "DSG-02", "error", "issue",
                     "critical", loc(d_nc, r_nc), r_nc["text"],
                     design_fatal=True,
                     why_main_claim_fails="单臂研究没有 concurrent control，血压下降不能归因于项目。",
                     impact="摘要与讨论的疗效结论必须改为单组前后观察，不得写成有效。",
                     basis="DSG-02：无 concurrent control，主结论无法归因。",
                     revision="将结论改为“单组前后观察提示血压下降，因无对照不能推断因果”。"),
    base_finding("F-002", "variables", "method", "VAR-03", "insufficient",
                     "needs_review", "minor", loc(d_md, r_md), r_md["text"],
                     impact="中位数二分被当作暴露分组，切点依据不明，效应方向不可解释。",
                     basis="VAR-03：连续暴露按中位数二分且未给切点来源，报告了做法但不足以判断。",
                     revision="补充切点来源与敏感性分析，或改用连续暴露模型。",
                     counter_evidence_checked=False, confidence="medium"),
    base_finding("F-003", "statistics", "statistics", "STA-06", "error", "issue",
                     "major", loc(d_mt, r_mt), r_mt["text"],
                     impact="三组比较用两次未校正 t 检验，组间结论的 I 类错误率失控。",
                     basis="STA-06：三组以上两两 t 检验未校正，应作全局检验或校正。",
                     revision="改用单因素方差分析并以校正后的两两比较作事后检验。"),
    base_finding("F-004", "reporting", "statistics", "REP-04", "error", "issue",
                     "major", loc(d_p, r_p), r_p["text"],
                     reported_values=[{"name": "p", "value": "0.048", "locator": loc(d_p, r_p)}],
                     recompute={"check": "R7", "fact_id": "D-001", "status": "inconsistent",
                "reported": 0.048, "recomputed": 0.0311, "delta": "0.0169",
                "tolerance": "±0.0005", "missing": None, "post_hoc": False},
                     also_at=[{"locator": loc(d_t, r_t), "quote": r_t["text"]}],
                     impact="摘要主结果 p 与正文唯一统计量不符，主结论的显著性需重算。",
                     basis="R7：t(58)=2.21 反算 p=0.031，摘要写 0.048，超出 ±0.0005。",
                     revision="按实际检验输出统一摘要与正文的 p 值。",
                     recheck="打开 %s 与 %s，重跑 recompute.py 的 R7。" % (loc(d_p, r_p), loc(d_t, r_t))),
    base_finding("F-005", "sample_size", "statistics", "PWR-04", "error", "issue",
                     "minor", loc(d_n, r_n), r_n["text"],
                     reported_values=[{"name": "analysed n", "value": "100", "locator": loc(d_n, r_n)}],
                     recompute={"check": "R1", "fact_id": "D-002", "status": "inconsistent",
                "reported": 100, "recomputed": 102, "delta": "2",
                "tolerance": "0", "missing": None, "post_hoc": False},
                     impact="入组、排除、失访与分析人数不守恒，分析样本来源需更正。",
                     basis="R1：120−10−8=102，正文分析 n 写 100，差 2。",
                     revision="更正分析人数或补写 2 例未分析的原因。"),
    base_finding("F-006", "reporting", "fact", "REP-05", "error", "issue",
                     "minor", loc(d_tab, r_tab), r_tab["text"],
                     reported_values=[{"name": "total", "value": "52", "locator": loc(d_tab, r_tab)}],
                     recompute={"check": "R3", "fact_id": "D-003", "status": "inconsistent",
                "reported": 52, "recomputed": 50, "delta": "2",
                "tolerance": "0", "missing": None, "post_hoc": False},
                     impact="表 2 分项 12+18+20=50，合计写 52，表内数字不一致。",
                     basis="R3：分项和 50 与合计 52 相差 2。",
                     revision="核对原始计数后统一分项与合计。"),
    base_finding("F-007", "sample_size", "norms", "PWR-01", "norms", "issue",
                     "major", loc(d_sa, r_sa), r_sa["text"],
                     absence={"claim_id": "AB-01", "element_id": "sample_size_justification",
                              "scope": "document", "span": "document",
                              "terms": ["sample size", "statistical power", "样本量"], "hits": 0,
                              "verified": True},
                     impact="全文没有样本量估算依据，主比较是否足效能无法判断。",
                     basis="A 表：全文档检索 sample size/power/样本量 均 0 命中。",
                     revision="补写效应量来源、α、把握度、单双侧与失访膨胀后的样本量。"),
    base_finding("F-008", "reporting", "statistics", "STA-09", "insufficient",
                     "needs_review", "minor", loc(d_miss, r_miss), r_miss["text"],
                     reported_where=[loc(d_miss, r_miss)],
                     impact="缺失值只写用了多重插补，未说明缺失比例、插补模型与敏感性分析。",
                     basis="STA-09：报告了缺失值处理名称，但缺关键参数，不能判断是否成立。",
                     revision="补写缺失比例、插补模型、插补次数与敏感性分析。"),
    base_finding("F-009", "reporting", "statistics", "REP-03", "insufficient",
                     "needs_review", "minor", loc(d_t2, r_t2), r_t2["text"],
                     reported_values=[{"name": "t", "value": "2.40", "locator": loc(d_t2, r_t2)}],
                     recompute={"check": "R7", "fact_id": "D-004", "status": "indeterminate",
                "reported": None, "recomputed": None, "delta": None,
                "tolerance": "", "missing": ["df"], "post_hoc": False},
                     impact="给出 t 值但未给自由度，p 无法复算。",
                     basis="R7：缺 df，记 indeterminate；按闸门只能 insufficient + needs_review。",
                     revision="补写自由度与精确 p 值。"),
  ]
  clean = [
    {"queue_item": "Q-101", "locator": loc(d_pe, r_pe), "facet": "design",
         "category": "method", "item": "主要终点在方法节预先写明",
         "basis": "方法节明确 primary outcome 与 12 周时点，P1 设计检查通过。"},
    {"queue_item": "Q-102", "locator": loc(d_mean, r_mean), "facet": "variables",
         "category": "fact", "item": "结局变量有均值与离散度",
         "basis": "结果给出 mean ± SD 与单位 mmHg，变量报告可读。"},
    {"queue_item": "Q-103", "locator": loc(d_t, r_t), "facet": "statistics",
         "category": "statistics", "item": "正文 t 与 p 自洽",
         "basis": "R7 对 t(58)=2.21 反算 p=0.031，与正文一致。"},
    {"queue_item": "Q-104", "locator": loc(d_abs, r_abs), "facet": "reporting",
         "category": "fact", "item": "摘要报告了测量时点",
         "basis": "摘要 Methods 句给出 baseline 与 12 weeks，信息完整。"},
    {"queue_item": "Q-105", "locator": loc(d_cau, r_cau), "facet": "design",
         "category": "argument", "item": "讨论有谨慎表述",
         "basis": "讨论句提示样本小、需谨慎解释，未把结论推到总体。"},
  ]
  dump(work / "findings" / "batch_01.json",
         {"batch_id": "B01", "case_id": cid, "findings": findings,
          "checked_clean": clean})
  return cid
def negative_tests(work, cid, out_dir):
  base = load(work / "findings" / "batch_01.json")
  f4 = base["findings"][3]
  f1 = base["findings"][0]
  f3 = base["findings"][2]
  d_miss, r_miss = find(work, "Missing values were handled")
  def attempt(name, finding, expect, mutate_inv=None):
    neg = work.parent / ("neg_" + name)
    if neg.exists():
      shutil.rmtree(neg)
    shutil.copytree(work, neg)
    if mutate_inv:
      inv = load(neg / "input_inventory.json")
      inv.update(mutate_inv)
      dump(neg / "input_inventory.json", inv)
    dump(neg / "findings" / "batch_99.json",
             {"batch_id": "B99", "case_id": cid, "findings": [finding], "checked_clean": []})
    r = run([ROOT / "scripts" / "check_evidence.py", "--work", neg, "--strict"])
    ok = r.returncode == 1 and expect in (r.stdout + r.stderr)
    need(ok, "%s: expected %s, rc=%d\n%s" % (name, expect, r.returncode, r.stdout))
  bad = copy.deepcopy(f4)
  bad["finding_id"] = "F-901"
  bad["quote"] = "This sentence does not appear in the manuscript."
  attempt("quote", bad, "quote_unverified")
  bad = copy.deepcopy(f1)
  bad["finding_id"] = "F-902"
  bad["basis"] = bad["basis"] + " See doi:10.9999/not-in-input.2024."
  attempt("doi", bad, "fabricated_identifier")
  bad = copy.deepcopy(f1)
  bad["finding_id"] = "F-903"
  bad["impact"] = ""
  attempt("critical", bad, "critical_gate")
  bad = copy.deepcopy(f3)
  bad["finding_id"] = "F-904"
  bad["severity"] = "suggestion"
  attempt("severity", bad, "severity_combo")
  trap = base_finding("F-905", "reporting", "norms", "STA-09", "norms", "issue",
            "major", loc(d_miss, r_miss), r_miss["text"],
            absence={"claim_id": "AB-02", "element_id": "missing_data",
                                 "scope": "document", "span": "document",
                                 "terms": ["missing data", "missing values"], "hits": 0,
                                 "verified": True},
            impact="缺失值未报告。", basis="声称未报告。", revision="补写。")
  attempt("absence", trap, "absence_unproven")
  bad = copy.deepcopy(f4)
  bad["finding_id"] = "F-906"
  bad["locator"] = "paper.md:p99:L999"
  attempt("locator", bad, "locator_invalid")
  app = base_finding("F-907", "design", "norms", "DSG-03", "norms", "issue",
                       "major", loc(d_miss, r_miss), r_miss["text"],
                       absence={"claim_id": "AB-05", "element_id": "randomization",
                "scope": "document", "span": "document",
                "terms": ["randomization"], "hits": 0, "verified": True},
                       impact="未随机化。", basis="声称未随机化。", revision="补写随机化。")
  attempt("applicability", app, "element_not_applicable", {"design_type": "cohort"})
  result = load(out_dir / "result.json")
  badres = copy.deepcopy(result)
  badres["changes"][0]["adjudicated"] += 1
  dump(work.parent / "bad_result_counts.json", badres)
  r = run([ROOT / "scripts" / "check_evidence.py", "--work", work, "--strict",
             "--result", work.parent / "bad_result_counts.json"])
  need(r.returncode == 1 and "accounting" in (r.stdout + r.stderr),
         "accounting: expected failure\n" + r.stdout)
  badres = copy.deepcopy(result)
  badres["findings"][0].pop("queue_item", None)
  dump(work.parent / "bad_result_queue.json", badres)
  r = run([ROOT / "scripts" / "check_evidence.py", "--work", work, "--strict",
             "--result", work.parent / "bad_result_queue.json"])
  need(r.returncode == 1 and "queue_item_missing" in (r.stdout + r.stderr),
         "queue_item: expected failure\n" + r.stdout)
def abstract_drill(root):
  d = root / "abstract_input"
  d.mkdir(parents=True, exist_ok=True)
  dump(d / "case.json", {"case_id": "abstract-only", "output_contract": {"审查报告": ""}})
  (d / "task.md").write_text("- 审查结果报告的 p 值与效应量\n", encoding="utf-8")
  (d / "paper.md").write_text(
    "# Abstract\n\nBackground. A short abstract.\n\n"
    "Results. The effect was significant (p = 0.02) in 40 participants.\n",
    encoding="utf-8")
  w = root / "abstract_work"
  r = run([ROOT / "scripts" / "prepare_case.py", "--input", d, "--work", w])
  need(r.returncode == 0, "abstract prepare")
  r = run([ROOT / "scripts" / "finalize_result.py", "--input", d, "--work", w,
             "--output", root / "abstract_out"])
  need(r.returncode == 0, "abstract finalize")
  res = load(root / "abstract_out" / "result.json")
  need(res and res.get("status") in ("partial", "success"), "abstract status")
def mixed_drill(root):
  d = root / "mixed_input"
  d.mkdir(parents=True, exist_ok=True)
  dump(d / "case.json", {"case_id": "mixed-lang"})
  (d / "task.md").write_text("- 审查研究设计与统计方法\n", encoding="utf-8")
  (d / "paper.md").write_text(
    "# 摘要\n\n背景。这是一项观察性研究。\n\n## 方法\n\n### 研究对象\n\n"
    "共纳入 80 名受试者。\n\n### 统计学处理\n\n采用 t 检验比较两组。\n\n"
    "## 结果\n\n两组差异有统计学意义（p = 0.04）。\n\n## 讨论\n\n结果需谨慎解释。\n",
    encoding="utf-8")
  w = root / "mixed_work"
  r = run([ROOT / "scripts" / "prepare_case.py", "--input", d, "--work", w])
  need(r.returncode == 0, "mixed prepare")
  secs = load(w / "sections.json", {}).get("sections", {})
  need("methods" in secs and "results" in secs, "mixed section detection")
  r = run([ROOT / "scripts" / "finalize_result.py", "--input", d, "--work", w,
             "--output", root / "mixed_out"])
  need(r.returncode == 0 and load(root / "mixed_out" / "result.json"), "mixed result")
def scanned_drill(root):
  try:
    from reportlab.pdfgen import canvas
  except Exception:
    print("SKIP scanned drill (reportlab absent)")
    return
  d = root / "scan_input"
  d.mkdir(parents=True, exist_ok=True)
  dump(d / "case.json", {"case_id": "scanned-pdf"})
  (d / "task.md").write_text("- 审查方法设计\n", encoding="utf-8")
  c = canvas.Canvas(str(d / "paper.pdf"))
  c.setFont("Helvetica", 12)
  c.drawString(72, 760, "Scanned page one only.")
  c.showPage()
  c.save()
  w = root / "scan_work"
  r = run([ROOT / "scripts" / "prepare_case.py", "--input", d, "--work", w])
  need(r.returncode == 0, "scan prepare")
  inv = load(w / "input_inventory.json", {})
  doc = (inv.get("docs") or [{}])[0]
  need(doc.get("scanned") is True and doc.get("line_map") is False, "scan degraded flag")
  r = run([ROOT / "scripts" / "finalize_result.py", "--input", d, "--work", w,
             "--output", root / "scan_out"])
  res = load(root / "scan_out" / "result.json")
  need(r.returncode == 0 and res and res.get("status") == "partial", "scan status partial")
def column_drill(root):
  try:
    from reportlab.pdfgen import canvas
  except Exception:
    print("SKIP two-column drill (reportlab absent)")
    return
  d = root / "column_input"
  d.mkdir(parents=True, exist_ok=True)
  dump(d / "case.json", {"case_id": "two-column"})
  (d / "task.md").write_text("- 审查结果报告与表格\n", encoding="utf-8")
  c = canvas.Canvas(str(d / "paper.pdf"))
  c.setFont("Courier", 9)
  for i in range(10):
    c.drawString(40, 760 - i * 14, "LEFT%02d column text alpha" % i)
    c.drawString(320, 760 - i * 14, "RIGHT%02d column text beta" % i)
  c.drawString(40, 560, "Table 1. Events")
  c.drawString(40, 545, "Group   Events")
  c.drawString(40, 530, "Low     12")
  c.drawString(40, 515, "High    18")
  c.showPage()
  c.drawString(40, 760, "Table 1 (continued)")
  c.drawString(40, 745, "Total   30")
  c.showPage()
  c.save()
  w = root / "column_work"
  r = run([ROOT / "scripts" / "prepare_case.py", "--input", d, "--work", w])
  need(r.returncode == 0, "column prepare")
  sec = load(w / "sections.json", {})
  tables = sec.get("tables", [])
  need(tables and len(tables[0].get("rows", [])) >= 3, "cross-page table merged")
  inv = load(w / "input_inventory.json", {})
  text = ""
  for doc in inv.get("docs", []):
    text += (w / doc.get("text_path", "")).read_text(encoding="utf-8")
  mixed = [ln for ln in text.splitlines() if "LEFT" in ln and "RIGHT" in ln]
  need(not mixed, "two columns reflowed (no LEFT+RIGHT line)")
  r = run([ROOT / "scripts" / "finalize_result.py", "--input", d, "--work", w,
             "--output", root / "column_out"])
  need(r.returncode == 0 and load(root / "column_out" / "result.json"), "column result")
def main():
  ap = argparse.ArgumentParser()
  ap.add_argument("--keep", action="store_true")
  args = ap.parse_args()
  tmp = Path(tempfile.mkdtemp(prefix="msa_selftest_"))
  print("selftest root:", tmp)
  inp, work = tmp / "input", tmp / "work"
  shutil.copytree(ROOT / "examples" / "minimal", inp)
  r = run([ROOT / "scripts" / "prepare_case.py", "--input", inp, "--work", work])
  need(r.returncode == 0, "prepare rc\n" + r.stdout + r.stderr)
  for name in ("input_inventory.json", "sections.json", "numbers.json",
                 "requirements.json", "queue.json", "stat_facts.skeleton.json"):
    need((work / name).exists(), "prepare output " + name)
  queue = load(work / "queue.json", {})
  qs = queue.get("queue", [])
  tier1 = [q for q in qs if q.get("tier") == 1]
  need(len(tier1) >= 8, "tier1 >= 8")
  for facet in ("design", "variables", "statistics", "sample_size", "reporting"):
    need(any(q.get("facet") == facet for q in tier1), "tier1 facet " + facet)
  cid = build(work)
  r = run([ROOT / "scripts" / "recompute.py", "--work", work])
  need(r.returncode == 0, "recompute rc\n" + r.stdout + r.stderr)
  rec = load(work / "recompute.json", {})
  by = {(c["fact_id"], c["check"]): c for c in rec.get("checks", [])}
  need(by.get(("D-001", "R7"), {}).get("status") == "inconsistent", "R7 inconsistent")
  need(by.get(("D-001", "R7"), {}).get("delta"), "R7 delta")
  need(by.get(("D-002", "R1"), {}).get("status") == "inconsistent", "R1 inconsistent")
  need(by.get(("D-003", "R3"), {}).get("status") == "inconsistent", "R3 inconsistent")
  need(by.get(("D-004", "R7"), {}).get("status") == "indeterminate", "R7 indeterminate")
  need(by.get(("D-004", "R7"), {}).get("missing"), "R7 missing df")
  need(by.get(("D-005", "R7"), {}).get("status") == "consistent", "R7 consistent")
  need(not rec.get("quote_unverified"), "quote verification")
  r = run([ROOT / "scripts" / "verify_absence.py", "--work", work])
  need(r.returncode == 0, "absence rc\n" + r.stdout + r.stderr)
  amap = {c["claim_id"]: c for c in load(work / "absence.json", {}).get("claims", [])}
  need(amap.get("AB-01", {}).get("verified") is True, "AB-01 verified")
  need(amap.get("AB-02", {}).get("verified") is False, "AB-02 document hit")
  need(amap.get("AB-03", {}).get("verified") is True, "AB-03 section scope")
  need(amap.get("AB-04", {}).get("verified") is False, "AB-04 primary endpoint hit")
  need(amap.get("AB-05", {}).get("applicable") is False, "AB-05 not applicable")
  r = run([ROOT / "scripts" / "check_evidence.py", "--work", work, "--strict"])
  need(r.returncode == 0, "check positive\n" + r.stdout + r.stderr)
  out = tmp / "out"
  r = run([ROOT / "scripts" / "finalize_result.py", "--input", inp, "--work", work,
             "--output", out])
  need(r.returncode == 0, "finalize rc\n" + r.stdout + r.stderr)
  res = load(out / "result.json", {})
  need(res.get("case_id") == cid, "result case_id")
  for key in ("design", "variables", "statistics", "sample_size", "reporting"):
    need(key in res.get("coverage", {}).get("facets", {}), "coverage facet " + key)
  for key in ("fact", "citation_support", "method", "statistics", "argument", "norms"):
    need(key in res.get("coverage", {}).get("categories", {}), "coverage category " + key)
  need(set(res.get("coverage", {}).get("item_states", {})) ==
         {"pass", "issue", "needs_review", "not_checked"}, "item_states keys")
  for key in ("审查报告", "依据与边界", "结果状态", "待复核项"):
    need(key in res, "contract key " + key)
  rows = [ln for ln in (out / "audit_report.md").read_text(encoding="utf-8").splitlines()
      if ln.startswith("| F-")]
  need(len(rows) == len(res.get("findings", [])), "audit rows == findings")
  first = (out / "result.json").read_bytes(), (out / "audit_report.md").read_bytes()
  for _ in range(2):
    run([ROOT / "scripts" / "finalize_result.py", "--input", inp, "--work", work,
             "--output", out])
  again = (out / "result.json").read_bytes(), (out / "audit_report.md").read_bytes()
  need(first == again, "finalize deterministic")
  negative_tests(work, cid, out)
  nodoc = tmp / "nodoc_input"
  shutil.copytree(inp, nodoc)
  for item in list(nodoc.iterdir()):
    if item.name not in ("case.json", "task.md"):
      item.unlink()
  nw = tmp / "nodoc_work"
  run([ROOT / "scripts" / "prepare_case.py", "--input", nodoc, "--work", nw])
  r = run([ROOT / "scripts" / "finalize_result.py", "--input", nodoc, "--work", nw,
             "--output", tmp / "nodoc_out"])
  nres = load(tmp / "nodoc_out" / "result.json", {})
  need(r.returncode == 0 and nres.get("status") == "failed", "no-manuscript failed")
  abstract_drill(tmp)
  mixed_drill(tmp)
  scanned_drill(tmp)
  column_drill(tmp)
  if FAILS:
    print("selftest: FAIL %d" % len(FAILS))
    for f in FAILS:
      print(" - " + f)
    return 1
  print("selftest: PASS (queue=%d tier1=%d findings=%d)"
          % (len(qs), len(tier1), len(res.get("findings", []))))
  if not args.keep:
    shutil.rmtree(tmp, ignore_errors=True)
  return 0
if __name__ == "__main__":
  sys.exit(main())
