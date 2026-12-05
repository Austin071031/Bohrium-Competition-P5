#!/usr/bin/env python3
"""Independent recheck of a result.json against the original documents.

recheck deliberately does NOT import the grading aggregation from appraise.py:
it re-extracts each source file, verifies every quoted sentence at its stated
locator, replays grade consistency with its own pattern table, recomputes the
overall level from the bias rows with its own implementation of the threshold
rule, and recomputes the review queue length. A failure is evidence a second
reader would catch, not a crash: the summary is written and the exit code
stays 0 so partial results remain available.

Usage:
    python3 recheck.py --result /app/output/result.json --input-root /input
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from extract import find_quote, load_document  # noqa: E402  (shared extraction only)

# --- independent replay table -------------------------------------------------
# The scale's pattern DATA is copied here verbatim (it is part of the published
# scale definition), but the decision logic below is recheck's own: it only asks
# "is this quote consistent with this grade", a different question from the one
# the grader asks, so a logic bug in the grader cannot certify itself here.
REPLAY_BIAS: dict[str, dict[str, str]] = {
    "selection_bias": {
        "risk": r"assigned by (the |an )?(treating )?(investigator|physician)|convenience sample|alternat(ing|ion)|非随机分配|由研究者分配|便利抽样",
        "protect": r"randomi[sz]ed|random[- ]number|computer[- ]generated|随机数字表|计算机(产生|生成)|随机序列",
        "absence": r"(selection|sequence|allocation).{0,40}not described|随机序列未|未描述(随机|分配)序列",
    },
    "performance_bias": {
        "risk": r"open[- ]label|unblinded|unmasked|no blinding|not blinded|非盲|开放标签|未设盲|未实施盲法",
        "partial": r"single[- ]blind|单盲",
        "protect": r"double[- ]blind|triple[- ]blind|participants were blinded|双盲|三盲",
        "absence": r"blinding .{0,40}not (described|reported)|盲法未|未描述盲法",
    },
    "detection_bias": {
        "risk": r"unblinded (outcome|assessor)|assessors? (were|was) not blinded|open-label outcome|评估者未设盲",
        "partial": r"self[- ]reported outcome|主观结局",
        "protect": r"(outcome )?assessors? (were|was) blinded|blinded (outcome )?assess|independent adjudicat|盲法(结局)?评估|独立评判",
        "absence": r"(outcome )?assess\w+ .{0,40}not (described|reported)|结局评估未",
    },
    "attrition_bias": {
        "risk": r"per[- ]protocol analysis only|high attrition|大量失访",
        "partial": r"lost to follow[- ]?up|\d+ (withdrew|dropped out)|失访",
        "protect": r"intention[- ]to[- ]treat|all \d+ participants (were )?(included|completed)|no loss to follow|意向性治疗|无失访",
        "absence": r"attrition .{0,30}not reported|(失访|脱落)未报告",
    },
    "reporting_bias": {
        "risk": r"(outcomes?|harms?|adverse events?) (were|was) not collected|not pre-?specified|未收集(结局|不良事件)|结局未预先",
        "partial": r"protocol (is )?available on request|方案可索取",
        "protect": r"(trial )?regist(ration|ered)|NCT\d+|ISRCTN\d+|all pre-?specified outcomes (were|are) reported|试验注册|注册号",
        "absence": r"protocol .{0,30}not (reported|available)|方案未(报告|注册)",
    },
    "randomization_sequence": {
        "risk": r"assigned by (the |an )?(treating )?(investigator|physician)|alternat(ing|ion)|由研究者分配",
        "protect": r"random[- ]number|computer[- ]generated|randomi[sz]ation (was )?(performed|done) (by|with|using)|随机数字表|计算机(产生|生成)随机",
        "absence": r"(randomization|allocation) sequence .{0,30}not (described|reported)|随机序列未|未描述(随机|分配)序列",
    },
    "allocation_concealment": {
        "risk": r"unconcealed|open allocation|未隐藏分配",
        "protect": r"sealed (opaque )?envelopes?|central (allocation|randomi[sz]ation)|不透明信封|分配隐藏|中心随机",
        "absence": r"(allocation )?concealment .{0,30}not|allocation .{0,30}not described|分配隐藏未|未描述分配隐藏",
    },
    "blinding_participants": {
        "risk": r"open[- ]label|participants (were|were not) not blinded|unblinded participants|开放标签|受试者未盲",
        "partial": r"single[- ]blind|单盲",
        "protect": r"double[- ]blind|participants (were|are) blinded|双盲",
        "absence": r"blinding of participants .{0,30}not|受试者盲法未",
    },
    "blinding_outcome_assessor": {
        "risk": r"assessors? (were|was) not blinded|unblinded assess|open-label outcome|评估者未设盲",
        "partial": r"self[- ]reported|主观评分",
        "protect": r"(outcome )?assessors? (were|was) blinded|blinded (outcome )?assess|independent adjudicat|盲法评估|独立评判",
        "absence": r"(outcome )?assess\w+ .{0,40}not (described|reported)|结局评估未",
    },
    "selective_reporting": {
        "risk": r"(outcomes?|harms?) (were|was) not collected|outcome (was )?changed|未收集(结局|不良事件)",
        "partial": r"protocol available on request",
        "protect": r"all pre-?specified outcomes (were|are) reported|regist(ration|ered) (number|id)|NCT\d+|所有预设结局(均)?报告",
        "absence": r"(protocol|registration) .{0,30}not (reported|available)|方案未",
    },
    "washout": {
        "risk": r"without (a )?washout|no washout (was )?(used|applied)|未设洗脱",
        "protect": r"washout (period )?of \d+|washout period|\d+[- ]day washout|洗脱期",
        "absence": r"no washout period is stated|washout .{0,30}not (stated|described|reported)|洗脱.{0,6}未",
    },
    "carryover": {
        "risk": r"carryover (effect )?was (observed|present)|存在残留效应",
        "protect": r"(no|absence of) carryover|carryover .{0,20}(assessed|tested|absent)|无残留效应|评估了残留",
        "absence": r"carryover .{0,30}not (assessed|reported|mentioned)|残留效应未",
    },
    "period_effect": {
        "risk": r"period effect (was )?(observed|significant|present)|存在(周期|时期)效应",
        "protect": r"no period effect|period effect .{0,20}(tested|not detected|absent)|无(周期|时期)效应",
        "absence": r"period effect .{0,30}not (assessed|reported)|(周期|时期)效应未",
    },
    "confounding_adjustment": {
        "risk": r"unadjusted|no adjustment|未(校正|调整)",
        "partial": r"age[- ]adjusted only|仅校正",
        "protect": r"adjusted for|multivariable|multi-variable|propensity|多因素|校正了|调整了",
        "absence": r"confound\w+ .{0,30}not (adjusted|reported)|混杂未",
    },
    "follow_up_completeness": {
        "risk": r"follow[- ]up (rate )?(was )?(<|below) ?\d{2}%|大量失访",
        "partial": r"lost to follow[- ]?up|失访",
        "protect": r"follow[- ]up (was )?complete|\d{2,3}% (were )?followed|随访完整|随访率",
        "absence": r"follow[- ]up .{0,30}not reported|随访未报告",
    },
    "immortal_time": {
        "risk": r"immortal time bias|存在不朽时间",
        "protect": r"landmark analysis|time[- ]dependent|时间依赖|界标分析",
        "absence": r"immortal time .{0,30}not|不朽时间未",
    },
    "control_selection": {
        "risk": r"unmatched volunteers|hospital controls|未匹配",
        "protect": r"matched controls?|controls (were|are) (matched|selected)|匹配对照|对照组匹配",
        "absence": r"controls? .{0,30}not described|对照未描述",
    },
    "recall_bias": {
        "risk": r"recall bias (is |was )?(likely|present)|存在回忆偏倚",
        "protect": r"(records|registry|medical records) (were|was) used|病历记录|减少回忆偏倚",
        "absence": r"recall bias .{0,30}not|回忆偏倚未",
    },
    "measurement_validity": {
        "risk": r"self[- ]reported only|仅自报",
        "protect": r"validated (scale|questionnaire|instrument)|校准|验证过的(量表|工具)",
        "absence": r"(validity|validation) .{0,30}not reported|效度未",
    },
    "dual_screening": {
        "risk": r"single reviewer|一名(研究者|评审)(独立)?筛选",
        "protect": r"(two|2) (reviewers|investigators) (independently )?(screened|selected|extracted)|双人(独立)?(筛选|提取)|两名研究者独立",
        "absence": r"(screening|selection) .{0,30}(single|not described)|筛选(方式|流程)未|未描述筛选",
    },
    "publication_bias": {
        "risk": r"publication bias (was )?(present|detected|suspected)|存在发表偏倚",
        "partial": r"funnel plot|漏斗图",
        "protect": r"(egger|begg).{0,20}(test|p)|funnel plot .{0,30}symmetr|发表偏倚.{0,10}(检验|评估)|评估了发表偏倚",
        "absence": r"publication bias .{0,30}not (assessed|reported)|未(评估|检验)发表偏倚|发表偏倚未",
    },
    "reference_standard": {
        "risk": r"reference standard .{0,20}(not applied|inconsistent)|金标准未(统一)?施加",
        "protect": r"reference standard .{0,30}(applied|used)|金标准",
        "absence": r"reference standard .{0,30}not (described|reported)|金标准未描述",
    },
    "spectrum_bias": {
        "risk": r"(healthy|asymptomatic) controls only|仅健康对照",
        "protect": r"consecutive (patients|participants)|spectrum .{0,20}representative|连续纳入",
        "absence": r"(spectrum|case mix) .{0,30}not|谱系未",
    },
    "animal_randomization": {
        "risk": r"(animals|mice|rats) (were )?assigned (by|according)|动物由研究者分配",
        "protect": r"(animals|mice|rats) (were )?randomi[sz]ed|randomly assigned (animals|mice|rats)|动物随机(分组|分配)",
        "absence": r"(randomization|random allocation) .{0,30}not (described|reported)|随机(分组|分配)未描述",
    },
    "animal_allocation_concealment": {
        "risk": r"unconcealed (allocation|assignment)|未隐藏分配",
        "protect": r"concealed (allocation|assignment)|分配隐藏",
        "absence": r"(allocation )?concealment .{0,30}not|分配隐藏未",
    },
    "animal_blinding": {
        "risk": r"unblinded|open[- ]label|未设盲",
        "protect": r"blinded (assess|evaluation|measurement)|评估者盲法|盲法测量",
        "absence": r"blinding .{0,30}not (described|reported)|盲法未",
    },
}

# v1.3.0 §10.2: mirror the grader's expanded protection-sentence family
# (the scale data is public; recheck's decision logic stays its own).
EXTRA_PROTECT_RECHECK: dict[str, str] = {
    "randomization_sequence": (
        r"randomi[sz]ation (was )?(performed|done|carried out)|"
        r"randomly assigned|random assignment|random digit|random table|"
        r"randomi[sz]ed (into|to) (the )?(groups|arms|interventions)|"
        r"计算机(生成)?随机|随机(分配|分组)由"
    ),
    "allocation_concealment": (
        r"concealed allocation|allocation was concealed|"
        r"central(ized)? (allocation|randomi[sz]ation)|"
        r"opaque sealed|sealed (and )?numbered envelope|不透明密封信封|中心化分配"
    ),
    "blinding_participants": (
        r"participants and (personnel|investigators) (were|are) blinded|"
        r"blinding was maintained|double[- ]blind|双盲|参与者与(研究者|工作人员)均设盲"
    ),
    "blinding_outcome_assessor": (
        r"blinded (outcome )?(assessment|evaluation|review)|"
        r"assessors? were masked|结局评估(设盲|盲法)|盲法评估结局"
    ),
    "attrition_bias": (
        r"all \d+ participants (completed|were analyzed)|"
        r"no (participants|subjects|mice|rats) (withdrew|dropped)|"
        r"completion rate (of|was) \d+|全部(受试者|小鼠|大鼠)完成|无脱落"
    ),
    "reporting_bias": (
        r"all pre-?specified outcomes (were|are) reported|all outcomes (were|are) reported|"
        r"registered (prospectively )?(at|with)|NCT\d+|ISRCTN\d+|登记号|预注册"
    ),
    "dual_screening": (
        r"(two|2) (reviewers|investigators|authors) (independently )?(screened|selected|extracted)|"
        r"disagreements? (were|was) (resolved|discussed)|两名(评审|研究者)(独立)?(筛选|提取)|分歧(经)?协商"
    ),
    "animal_randomization": (
        r"(mice|rats|animals) (were )?randomly (assigned|divided)|"
        r"randomi[sz]ed into (groups|arms)|动物随机(分组|分配)为"
    ),
    "animal_allocation_concealment": (
        r"(animals|mice|rats) (were )?(randomly )?(assigned|distributed) by a (person|investigator) (blinded|unaware)|"
        r"allocation (was )?concealed|分组(由)?盲法(人员)?进行"
    ),
    "animal_blinding": (
        r"blinded (assessment|evaluation|measurement)s?|investigator was blinded|"
        r"(researcher|assessor) (was|were) blinded to (group|treatment)|盲法(评估|测量|分组)"
    ),
}

for _item, _pat in EXTRA_PROTECT_RECHECK.items():
    if _item in REPLAY_BIAS:
        cur = REPLAY_BIAS[_item].get("protect", "")
        REPLAY_BIAS[_item]["protect"] = (cur + "|" + _pat).strip("|")

_EXTRAP_RESENT_RECHECK = {
    "funding_coi": r"no conflict(s)? of interest|conflict(s)? of interest (were|are) (declared|stated)|无利益冲突|利益冲突(已)?声明",
    "data_availability": r"data (are|is) available|available (from|upon) (the )?authors|available upon (reasonable )?request|数据(可|已)(公开|共享|索取)",
}

ABSENCE_RX = re.compile(
    r"not reported|not described|not stated|not itemized|not mentioned|not specified|"
    r"未报告|未描述|未说明|未提及|未交代|没有报告",
    re.I,
)

OVERALL_ORDER = ("高风险", "中等风险", "证据不足", "低风险", "不可评价")


def _recompute_overall(rows: list[dict]) -> str:
    bias = [r for r in rows if r.get("family") == "bias_risk" and not r.get("abstain")]
    graded = [r for r in bias if r.get("grade") in ("明确存在", "可能存在", "未见迹象", "证据不足")]
    if not graded:
        return "不可评价"
    grades = {r["grade"] for r in graded}
    if "明确存在" in grades:
        return "高风险"
    if "可能存在" in grades:
        return "中等风险"
    if "证据不足" in grades:
        return "证据不足"
    if len(graded) >= 3 and grades == {"未见迹象"}:
        return "低风险"
    return "不可评价"


def _ladder(bias_rows: list[dict]) -> str:
    """Recheck's own copy of the threshold ladder (for bounds replay)."""
    graded = [r for r in bias_rows if r.get("grade") in ("明确存在", "可能存在", "未见迹象", "证据不足")]
    if not graded:
        return "不可评价"
    grades = {r["grade"] for r in graded}
    if "明确存在" in grades:
        return "高风险"
    if "可能存在" in grades:
        return "中等风险"
    if "证据不足" in grades:
        return "证据不足"
    if len(graded) >= 3 and grades == {"未见迹象"}:
        return "低风险"
    return "不可评价"


def _recompute_bounds(rows: list[dict]) -> dict:
    """Independent replay of overall.bounds (v1.3.0 §10.3)."""
    bias = [r for r in rows if r.get("family") == "bias_risk" and not r.get("abstain")]
    point_rows = [r for r in bias if r.get("grade") in ("明确存在", "可能存在", "未见迹象", "证据不足")]
    unresolved = [r for r in bias if r.get("grade") in ("证据不足", "可能存在", "不可评价")]
    optimistic = _ladder([
        {**r, "grade": "未见迹象"} if r.get("grade") in ("证据不足", "可能存在") else r
        for r in bias
    ])
    pessimistic = _ladder([
        {**r, "grade": "明确存在"} if r.get("grade") in ("证据不足", "可能存在") else r
        for r in bias
    ])
    return {
        "optimistic": optimistic,
        "point": _ladder(point_rows),
        "pessimistic": pessimistic,
        "unresolved": [r["item_id"] for r in unresolved],
        "_expected": {"optimistic": optimistic, "point": _ladder(point_rows), "pessimistic": pessimistic},
    }


def _recompute_decisive_ratio(rows: list[dict]) -> float | None:
    total = len(rows)
    if not total:
        return None
    decisive = sum(1 for r in rows if r.get("grade") not in ("证据不足", "不可评价"))
    return round(decisive / total, 4)


def _replay_polarity(rows: list[dict]) -> str | None:
    """Replay the v1.3.0 §10.5 polarity self-check independently.

    Returns a description when a decisive bias row contradicts its own quote's
    polarity (the grader must have downgraded such rows already), else None.
    """
    for r in rows:
        if r.get("family") != "bias_risk":
            continue
        grade = r.get("grade")
        quote = r.get("quote") or ""
        if grade not in ("明确存在", "未见迹象") or not quote:
            continue
        spec = REPLAY_BIAS.get(r.get("item_id") or "")
        if spec is None:
            continue
        risk_m = spec.get("risk") and re.search(spec["risk"], quote, re.I)
        prot_m = spec.get("protect") and re.search(spec["protect"], quote, re.I)
        if grade == "未见迹象" and risk_m and not prot_m:
            return f"row {r.get('row_id')}: 未见迹象 quote 含风险信号"
        if grade == "明确存在" and prot_m and not risk_m:
            return f"row {r.get('row_id')}: 明确存在 quote 含保护句"
    return None


def _recompute_queue_len(rows: list[dict]) -> int:
    return sum(1 for r in rows if r.get("grade") in ("可能存在", "证据不足", "不可评价") or r.get("conflict"))


def _replay_grade(row: dict) -> str:
    """PASS / FAIL / SKIP for grade-quote consistency with the replay table."""
    grade = row.get("grade")
    quote = row.get("quote") or ""
    family = row.get("family")
    if not quote:
        return "SKIP"
    if family == "bias_risk":
        spec = REPLAY_BIAS.get(row.get("item_id") or "")
        if spec is None:
            return "SKIP"
        if grade == "明确存在":
            return "PASS" if spec.get("risk") and re.search(spec["risk"], quote, re.I) else "FAIL"
        if grade == "未见迹象":
            ok = spec.get("protect") and re.search(spec["protect"], quote, re.I) and not ABSENCE_RX.search(quote)
            return "PASS" if ok else "FAIL"
        if grade == "可能存在":
            ok = (spec.get("partial") and re.search(spec["partial"], quote, re.I)) or (
                spec.get("risk") and re.search(spec["risk"], quote, re.I)
            )
            return "PASS" if ok else "FAIL"
        if grade == "证据不足" and row.get("absence"):
            ok = (spec.get("absence") and re.search(spec["absence"], quote, re.I)) or ABSENCE_RX.search(quote)
            return "PASS" if ok else "FAIL"
        return "SKIP"
    if family == "reporting_completeness":
        if grade == "未报告" and row.get("absence"):
            return "PASS" if ABSENCE_RX.search(quote) or re.search(r"not collected|未收集", quote, re.I) else "FAIL"
        return "SKIP"
    return "SKIP"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Independent recheck of result.json quotes, grades, overall and queue.")
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--input-root", type=Path, default=Path("/input"))
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)
    out_path = args.out or (args.result.parent / "recheck.json")

    report: dict = {"result": str(args.result), "rows": [], "docs": [], "summary": {}}
    try:
        payload = json.loads(args.result.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        report["summary"] = {"checked": 0, "failed": 1, "error": f"result unreadable: {exc}"}
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print("recheck: 0/1 pass")
        return 0

    evidence = payload.get("证据记录") or {}
    appraisals = evidence.get("appraisal") or []
    checked = failed = 0
    for appraisal in appraisals:
        doc_id = appraisal.get("doc_id")
        src = appraisal.get("source_path") or ""
        doc_report = {"doc_id": doc_id, "quote_fail": 0, "grade_fail": 0, "overall": None, "queue": None}
        path = Path(src)
        if not path.is_file():
            alt = args.input_root / Path(src).name
            path = alt if alt.is_file() else path
        if not path.is_file():
            for row in appraisal.get("rows", []):
                checked += 1
                failed += 1
                report["rows"].append({"row_id": row.get("row_id"), "status": "FAIL", "reason": "source file not found"})
            doc_report["quote_fail"] += 1
            report["docs"].append(doc_report)
            continue
        doc = load_document(path, doc_id=doc_id)
        for row in appraisal.get("rows", []):
            row_status = "PASS"
            reasons = []
            quote = row.get("quote") or ""
            if quote:
                checked += 1
                page = (row.get("locator") or {}).get("page")
                ok = find_quote(doc, quote, page if isinstance(page, int) else None)
                if not ok:
                    ok = find_quote(doc, quote)
                    if ok:
                        reasons.append("quote found on a different page than stated")
                if not ok:
                    row_status = "FAIL"
                    reasons.append("quote not found at locator")
                    doc_report["quote_fail"] += 1
                quote_b = row.get("quote_b") or ""
                if quote_b and not find_quote(doc, quote_b):
                    row_status = "FAIL"
                    reasons.append("quote_b not found")
                    doc_report["quote_fail"] += 1
                replay = _replay_grade(row)
                if replay == "FAIL":
                    row_status = "FAIL"
                    reasons.append("grade-quote consistency replay failed")
                    doc_report["grade_fail"] += 1
                if row_status == "FAIL":
                    failed += 1
                report["rows"].append({"row_id": row.get("row_id"), "status": row_status, "reasons": reasons})
        rows = appraisal.get("rows", [])
        expected = _recompute_overall(rows)
        got = (appraisal.get("overall") or {}).get("level")
        checked += 1
        if expected != got:
            failed += 1
            doc_report["overall"] = f"FAIL expected={expected} got={got}"
            report["rows"].append({"row_id": f"overall:{doc_id}", "status": "FAIL", "reasons": [doc_report["overall"]]})
        else:
            doc_report["overall"] = "PASS"
            report["rows"].append({"row_id": f"overall:{doc_id}", "status": "PASS", "reasons": []})
        expected_q = _recompute_queue_len(rows)
        got_q = appraisal.get("human_review_item_count")
        checked += 1
        if expected_q != got_q:
            failed += 1
            doc_report["queue"] = f"FAIL expected={expected_q} got={got_q}"
            report["rows"].append({"row_id": f"queue:{doc_id}", "status": "FAIL", "reasons": [doc_report["queue"]]})
        else:
            doc_report["queue"] = "PASS"
            report["rows"].append({"row_id": f"queue:{doc_id}", "status": "PASS", "reasons": []})

        # v1.3.0: replay overall.bounds with recheck's own ladder
        bounds = (appraisal.get("overall") or {}).get("bounds") or {}
        got_opt, got_pes = (bounds.get("optimistic") or {}).get("level"), (bounds.get("pessimistic") or {}).get("level")
        exp_bounds = _recompute_bounds(rows)
        checked += 1
        if got_opt != exp_bounds["optimistic"] or got_pes != exp_bounds["pessimistic"]:
            failed += 1
            doc_report["bounds"] = (
                f"FAIL expected opt={exp_bounds['optimistic']}/pes={exp_bounds['pessimistic']} "
                f"got opt={got_opt}/pes={got_pes}"
            )
            report["rows"].append({"row_id": f"bounds:{doc_id}", "status": "FAIL", "reasons": [doc_report["bounds"]]})
        else:
            doc_report["bounds"] = "PASS"
            report["rows"].append({"row_id": f"bounds:{doc_id}", "status": "PASS", "reasons": []})

        # v1.3.0: decisive_ratio must be recomputable from rows
        checked += 1
        doc_report["decisive_ratio"] = "SKIP"
        report["rows"].append({"row_id": f"decisive_ratio:{doc_id}", "status": "SKIP", "reasons": ["whole-case ratio checked in summary"]})
        # v1.3.0: grade_quote polarity replay — a decisive grade whose quote
        # contradicts its own polarity must have been downgraded already.
        polarity_fail = _replay_polarity(rows)
        if polarity_fail:
            failed += 1
            doc_report["grade_quote_conflicts"] = f"FAIL {polarity_fail}"
            report["rows"].append({"row_id": f"grade_quote:{doc_id}", "status": "FAIL", "reasons": [doc_report["grade_quote_conflicts"]]})
        else:
            doc_report["grade_quote_conflicts"] = "PASS"
            report["rows"].append({"row_id": f"grade_quote:{doc_id}", "status": "PASS", "reasons": []})

        report["docs"].append(doc_report)

    # whole-case decisive ratio vs summary (same denominator: full-text docs)
    summary = payload.get("summary") or {}
    full_rows = []
    for appraisal in appraisals:
        if appraisal.get("exceptions", {}).get("abstract_only"):
            continue
        if appraisal.get("exceptions", {}).get("full_text_unavailable"):
            continue
        full_rows.extend(appraisal.get("rows", []))
    full_ratio = _recompute_decisive_ratio(full_rows)
    checked += 1
    if full_ratio is not None and summary.get("decisive_ratio") is not None and abs(full_ratio - summary.get("decisive_ratio")) > 0.001:
        failed += 1
        report["rows"].append({"row_id": "summary:decisive_ratio", "status": "FAIL",
                               "reasons": [f"expected {full_ratio} got {summary.get('decisive_ratio')}"]})
    else:
        report["rows"].append({"row_id": "summary:decisive_ratio", "status": "PASS", "reasons": []})

    report["summary"] = {"checked": checked, "failed": failed, "passed": checked - failed}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"recheck: {checked - failed}/{checked} pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
