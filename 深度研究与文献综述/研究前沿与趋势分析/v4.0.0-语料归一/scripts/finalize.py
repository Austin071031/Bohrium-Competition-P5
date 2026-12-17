"""Assemble /app/output/result.json for the trend skill.

Contract passthrough, same rule as the sibling deep-research skill: every key the
case `output_contract` names becomes a top-level key. A contract key the skill
cannot fill becomes an explicit `{status: "unavailable"}` object, never a made-up
value.

The four trend products (time_trend, theme_evolution, representative_works,
research_gaps) are the main result. Every trend claim carries the evidence ids it
rests on, and those ids only exist if the fail-closed gate accepted the quote and
its locator.
"""
from __future__ import annotations

import csv
import io
import os
import re
from collections import OrderedDict

from common import SCHEMA_VERSION, atomic_write_json, atomic_write_text, clip, normalise

CONTRACT_ALIASES = OrderedDict([
    ("caseid", "case_id"),
    ("id", "case_id"),
    ("researchquestion", "research_question"),
    ("question", "research_question"),
    ("topic", "research_question"),
    ("timetrend", "time_trend"),
    ("time_series", "time_trend"),
    ("trend", "time_trend"),
    ("trendanalysis", "time_trend"),
    ("yearlydistribution", "time_trend"),
    ("themeevolution", "theme_evolution"),
    ("themes", "theme_evolution"),
    ("topic_evolution", "theme_evolution"),
    ("topicmodel", "theme_evolution"),
    ("representativeworks", "representative_works"),
    ("representatives", "representative_works"),
    ("keypapers", "representative_works"),
    ("researchgaps", "research_gaps"),
    ("gaps", "research_gaps"),
    ("openquestions", "research_gaps"),
    ("evidencerequirements", "evidence_matrix"),
    ("evidencematrix", "evidence_matrix"),
    ("evidencetable", "evidence_matrix"),
    ("evidence", "evidence_matrix"),
    ("conflicts", "conflicts"),
    ("conflictevidence", "conflicts"),
    ("synthesis", "synthesis"),
    ("conclusions", "synthesis"),
    ("mainresult", "synthesis"),
    ("researchproduct", "synthesis"),
    ("findings", "synthesis"),
    ("uncertainty", "uncertainty"),
    ("uncertainties", "uncertainty"),
    ("limitations", "uncertainty"),
    ("runstatus", "run_status"),
    ("status", "run_status"),
    ("qualitymetrics", "quality_metrics"),
    ("metrics", "quality_metrics"),
    ("sources", "sources"),
    ("references", "sources"),
    ("literature", "sources"),
    ("toolcalls", "tool_calls"),
    ("timeline", "time_trend"),
    ("stagepartition", "theme_evolution"),
    ("stages", "theme_evolution"),
])


def _normkey(k):
    return re.sub(r"[^a-z0-9]", "", (k or "").lower())


# ------------------------------------------------------------- evidence ----

def collect_evidence(trend, sources):
    """Turn the trend products into gate-able evidence items with locators.

    Only items that already carry a quote cut from a real source are collected.
    Nothing is synthesised here: this function cannot invent a quote.
    """
    items, seen = [], set()

    def add(source_id, page, line, quote, claim, kind, sub_question=None, extra=None):
        key = (source_id, page, normalise(quote)[:120])
        if key in seen or not quote:
            return None
        seen.add(key)
        item = {"source_id": source_id, "page": page, "line": line, "quote": quote,
                "claim": claim, "stance": "quantitative", "kind": kind,
                "confidence": "high"}
        if sub_question:
            item["sub_question_id"] = sub_question
        if extra:
            item.update(extra)
        items.append(item)
        return item

    for sid, r in trend["year_basis"]["per_source"].items():
        basis = r.get("resolved_basis")
        if r.get("resolved_year") is None:
            continue
        if basis == "venue_year" and r.get("venue_evidence"):
            ev = r["venue_evidence"]
        elif basis == "arxiv_first_posting_year" and r.get("arxiv_evidence"):
            ev = r["arxiv_evidence"]
        else:
            ev = None
        if ev:
            add(sid, ev["page"], ev["line"], ev["quote"],
                "the resolved year of this source is %s (%s)" % (r["resolved_year"], basis),
                "year_basis", "SQ_TIME",
                {"comparison_fields": {"year": r["resolved_year"], "year_basis": basis}})
        elif r.get("venue_evidence") or r.get("arxiv_evidence"):
            ev = r.get("venue_evidence") or r.get("arxiv_evidence")
            add(sid, ev["page"], ev["line"], ev["quote"],
                "the resolved year of this source is %s (%s)" % (r["resolved_year"], basis),
                "year_basis", "SQ_TIME",
                {"comparison_fields": {"year": r["resolved_year"], "year_basis": basis}})
    for row in trend["theme_evolution"]["themes"]:
        fe = row.get("first_evidence")
        if fe:
            add(fe["source_id"], fe["page"], fe["line"], fe["quote"],
                "theme '%s' is first evidenced here (%s)" % (row["theme"], fe.get("year")),
                "theme_first", "SQ_THEME", {"comparison_fields": {"theme": row["theme"],
                                                                  "year": fe.get("year")}})
        for ev in row.get("supporting_evidence") or []:
            add(ev["source_id"], ev["page"], ev["line"], ev["quote"],
                "theme '%s' is also evidenced here (%s)" % (row["theme"], ev.get("year")),
                "theme_support", "SQ_THEME", {"comparison_fields": {"theme": row["theme"],
                                                                    "year": ev.get("year")}})
    for d in trend["theme_evolution"]["term_drift"]:
        for side in ("meaning_a_evidence", "meaning_b_evidence"):
            for ev in d.get(side, [])[:3]:
                add(ev["source_id"], ev["page"], ev["line"], ev["quote"],
                    "term '%s' used with %s" % (d["term"], side.replace("_evidence", "")),
                    "term_drift", "SQ_THEME")
    for g in trend["trend_gaps"]["quoted_gaps"]:
        add(g["source_id"], g["page"], g["line"], g["quote"],
            "the source states this question is unresolved", "unresolved_question", "SQ_GAP")
    for st in trend["representative_works"]["stages"]:
        for p in st["representatives"]:
            claims = p.get("self_claims") or ([p["self_claim"]] if p.get("self_claim") else [])
            for c in claims:
                add(p["source_id"], c["page"], c["line"], c["quote"],
                    "%s is a %s representative: the source states its own contribution "
                    "through '%s'" % (p["source_id"], st["stage"], c["cue"]),
                    "representative_claim", "SQ_REP",
                    {"comparison_fields": {"stage": st["stage"],
                                           "source_id": p["source_id"],
                                           "novelty_statement": c.get("novelty_statement"),
                                           "themes_introduced": p["themes_introduced"]}})
    for a in trend["quantitative_anchors"]["anchors"]:
        if not a.get("quote"):
            continue
        add(a["source_id"], a["page"], a["line"], a["quote"],
            "the %s this source declares is quoted here" % a["field"].replace("_", " "),
            "quantitative_anchor", "SQ_METRIC",
            {"comparison_fields": {"field": a["field"]}})
    return items


# -------------------------------------------------------------- sections ----

def build_synthesis(trend, accepted, decomposition):
    """Conclusions that answer the question, each linked to accepted evidence ids."""
    by_kind = {}
    for i in accepted:
        by_kind.setdefault(i.get("kind"), []).append(i)
    out = []
    tt = trend["time_trend"]
    yev = by_kind.get("year_basis", [])
    covered = sorted({i.get("comparison_fields", {}).get("year") for i in yev} - {None})
    if tt["years_covered"]:
        tp = tt["turning_points"]
        fl = tt["fluctuations"]
        out.append({
            "kind": "overall_verdict",
            "statement": ("总体判断：按 %s 口径，本批 %d 个有年份的来源覆盖 %s–%s；"
                          "产出变化中 %d 处达到转折点判据、%d 处只是单年波动；"
                          "峰值年份为 %s。趋势方向%s依赖年份口径。"
                          % (tt["year_basis"], tt["span"]["sources_with_a_year"],
                             tt["span"]["first"], tt["span"]["last"], len(tp), len(fl),
                             (tt["basis_sensitivity"] or [{}])[0].get("peak_year"),
                             "" if tt["basis_changes_conclusion"] else "不")),
            "evidence_ids": [i["evidence_id"] for i in yev if
                             i.get("comparison_fields", {}).get("year") in tt["years_covered"]],
            "answer_fields": {"year_basis": tt["year_basis"], "years": tt["years_covered"],
                              "turning_points": len(tp), "fluctuations": len(fl),
                              "basis_changes_conclusion": tt["basis_changes_conclusion"]},
            "confidence": "high" if len(yev) >= 5 else ("medium" if yev else "none"),
            "scope": "仅对本次可读取的本机材料有效；不向材料之外外推",
            "caveats": ([] if not tt["basis_changes_conclusion"] else
                        ["结论的峰值年份随年份口径变化"]),
        })
    themes = trend["theme_evolution"]["themes"]
    ev_th = [t for t in themes if t.get("years")]
    out.append({
        "kind": "theme_conclusion",
        "statement": ("主题演化：%d/%d 个词表主题在本批材料中有可引用证据，%d 个无证据；"
                      "其中衰退 %d 个、持续 %d 个、增长 %d 个。" % (
                          len(ev_th), len(themes), len(themes) - len(ev_th),
                          sum(1 for t in ev_th if t["status"] == "faded"),
                          sum(1 for t in ev_th if t["status"] == "continuous"),
                          sum(1 for t in ev_th if t["status"] == "growing"))),
        "evidence_ids": [i["evidence_id"] for i in by_kind.get("theme_first", [])],
        "answer_fields": {"themes_evidenced": [t["theme"] for t in ev_th],
                          "themes_without_evidence": [t["theme"] for t in themes if not t.get("years")],
                          "drift_cases": len(trend["theme_evolution"]["term_drift"])},
        "confidence": "medium",
        "scope": "词表只决定查什么；主题只在有可引用片段时报告",
        "caveats": ["无证据主题是覆盖结果，不等于该主题在文献中不存在"],
    })
    reps = trend["representative_works"]
    out.append({
        "kind": "representative_works_conclusion",
        "statement": ("代表性工作：按 %d 个阶段给出代表文献，选取规则为%s；阶段覆盖 %d/%d。" % (
            len(reps["stages"]), reps["selection_rule"] and "方法首创加权（非总被引）" or "未定义",
            len(reps["sources_covered"]), reps["sources_total_with_year"])),
        "evidence_ids": [i["evidence_id"] for i in accepted
                         if i.get("kind") in ("theme_first", "year_basis")],
        "answer_fields": {"stages": [s["stage"] for s in reps["stages"]],
                          "representatives": {s["stage"]: [p["source_id"] for p in s["representatives"]]
                                              for s in reps["stages"]},
                          "coverage_ratio": reps["coverage_ratio"]},
        "confidence": "medium",
        "scope": "本机材料没有引用数，故不使用总被引排序",
        "caveats": [],
    })
    gaps = trend["trend_gaps"]
    out.append({
        "kind": "gaps_conclusion",
        "statement": ("研究空白：%d 条空白带原文未决陈述与检索范围，其中 %d 条被跨来源重复提出；"
                      "%d 条只是检索覆盖缺口。" % (gaps["counts"]["quoted"],
                                                   gaps["counts"]["repeated_across_sources"],
                                                   gaps["counts"]["coverage_only"])),
        "evidence_ids": [i["evidence_id"] for i in by_kind.get("unresolved_question", [])],
        "answer_fields": gaps["counts"],
        "confidence": "medium" if gaps["quoted_gaps"] else "low",
        "scope": "空白判据要求原文未决陈述 + 检索范围 + 排除条件",
        "caveats": ["未检索到的内容不作为空白"],
    })
    return out


def build_conflicts(trend, accepted):
    out = []
    for sid, r in trend["year_basis"]["per_source"].items():
        if not r.get("basis_conflict"):
            continue
        pairs = []
        for basis in ("venue_year", "arxiv_first_posting_year", "metadata_year"):
            if r.get(basis) is not None:
                ev = r.get("venue_evidence") if basis == "venue_year" else (
                    r.get("arxiv_evidence") if basis == "arxiv_first_posting_year" else None)
                pairs.append({"basis": basis, "year": r[basis],
                              "quote": (ev or {}).get("quote"),
                              "page": (ev or {}).get("page") if ev else None,
                              "locator": ("provenance metadata, not quotable" if not ev else None)})
        out.append({
            "topic": "year of %s differs by year basis" % sid,
            "side_a": [p for p in pairs if p["basis"] == "venue_year"],
            "side_b": [p for p in pairs if p["basis"] != "venue_year"],
            "strength_note": ("the venue year is printed on the paper and is quotable; the arXiv "
                              "first-posting year comes from the identifier; the metadata year is "
                              "provenance only" ),
            "scope_note": "this disagreement is a property of the year basis, not of the evidence",
        })
    return out


def build_uncertainty(trend, accepted, rejected, sources, decomposition):
    tt = trend["time_trend"]
    themes = trend["theme_evolution"]["themes"]
    unread = [s["source_id"] for s in sources if not s.get("readable")]
    metadata_only = [s["source_id"] for s in sources if s.get("readable") and not s.get("searchable")]
    undetermined = []
    for sid in trend["year_basis"]["unknown_year_sources"]:
        undetermined.append({"kind": "undetermined_item", "item": sid,
                             "reason": "no year stated on a quotable page and no metadata year"})
    for t in themes:
        if not t.get("years"):
            undetermined.append({"kind": "undetermined_item", "item": "theme:%s" % t["theme"],
                                 "reason": "no passage with a lexicon term in the material"})
    for r in rejected:
        undetermined.append({"kind": "undetermined_item",
                             "item": "quote rejected for %s" % r.get("source_id"),
                             "reason": r.get("gate_reason")})
    return {
        "conflicts": build_conflicts(trend, accepted),
        "bias_notes": [
            {"kind": "year_basis_sensitivity",
             "detail": "the peak year changes with the year basis" if tt["basis_changes_conclusion"]
                       else "all year bases agree on the peak year in this material",
             "table": tt["basis_sensitivity"]},
            {"kind": "selection_bias",
             "detail": "the corpus is a local convenience sample; a stage's source count is not the "
                       "field's output and must not be read as a trend in the field"},
            {"kind": "lexicon_bias",
             "detail": "the theme lexicon decides which terms are looked for; a theme absent from the "
                       "lexicon cannot be reported"},
        ],
        "material_limits": {
            "sources_total": len(sources), "sources_readable": sum(1 for s in sources if s.get("readable")),
            "sources_unreadable": unread, "sources_metadata_only": metadata_only,
            "citation_data_available": False,
            "citation_note": "no citation counts exist in the local material, so representative works "
                             "are chosen by a stated non-citation rule",
        },
        "undetermined_items": undetermined,
        "scope_statement": "结论只对本次实际读取到的本机材料成立；阶段覆盖是材料覆盖，不是领域趋势",
    }


def build_quality_metrics(trend, accepted, rejected, sources, decomposition):
    tt = trend["time_trend"]
    reps = trend["representative_works"]
    themes = trend["theme_evolution"]["themes"]
    ci = trend.get("corpus_identity") or {}
    recon = trend.get("reconciliation") or {}
    return {
        "evidence_accepted": len(accepted),
        "evidence_rejected": len(rejected),
        "quote_veracity_accepted": 1.0 if accepted else None,
        "year_coverage_ratio": round(tt["span"]["sources_with_a_year"] /
                                     max(1, tt["span"]["sources_total"]), 4),
        "year_basis_declared": bool(tt["year_basis"]),
        "turning_point_criteria_declared": True,
        "theme_coverage_ratio": round(sum(1 for t in themes if t.get("years")) /
                                      max(1, len(themes)), 4),
        "representative_stage_coverage": reps["coverage_ratio"],
        "gap_with_retrieval_range": sum(1 for g in trend["trend_gaps"]["quoted_gaps"]
                                        if g.get("retrieval_range")),
        "gap_with_exclusion": sum(1 for g in trend["trend_gaps"]["quoted_gaps"] if g.get("exclusion")),
        "drift_cases": sum(1 for d in trend["theme_evolution"]["term_drift"]
                           if d["same_name_different_meaning"]),
        "sources_readable": sum(1 for s in sources if s.get("readable")),
        "sources_total": len(sources),
        "work_count": ci.get("work_count"),
        "duplicate_file_count": ci.get("duplicate_file_count"),
        "ghost_record_count": len(ci.get("ghost_records") or []),
        "reconciliation_all_pass": recon.get("all_pass"),
    }


def run_status(accepted, rejected, sources, trend):
    unread = [s["source_id"] for s in sources if not s.get("readable")]
    limits, status = [], "success"
    if unread:
        status = "partial"
        limits.append("unreadable sources: %s" % ", ".join(unread))
    if trend["year_basis"]["unknown_year_sources"]:
        status = "partial"
        limits.append("works without a datable year: %s" %
                      ", ".join(trend["year_basis"]["unknown_year_sources"]))
    ci = trend.get("corpus_identity") or {}
    if ci.get("ghost_records"):
        status = "partial"
        limits.append("%d metadata record(s) have no matching file (ghost records; provenance "
                      "only, never counted)" % len(ci["ghost_records"]))
    recon = trend.get("reconciliation") or {}
    if recon and not recon.get("all_pass"):
        status = "partial"
        limits.append("reconciliation failed: %s" % ", ".join(
            c["check"] for c in recon.get("checks", []) if not c.get("pass")))
    if not accepted:
        status = "failed"
        limits.append("no evidence passed the gate")
    if rejected:
        status = "partial" if status != "failed" else status
        limits.append("%d quote(s) rejected by the gate" % len(rejected))
    breakdown = {
        "material_missing": [] if sources else ["no material file found under the input directory"],
        "undetermined": [s for s in trend["year_basis"]["unknown_year_sources"]],
        "run_failure": [r.get("gate_reason") for r in rejected] if not accepted else [],
    }
    return {
        "status": status,
        "limits": limits,
        "status_breakdown": breakdown,
        "outcome_note": ("partial means the named limits hold; what it still supports is stated in "
                         "uncertainty.scope_statement"),
        "partial_supports": ("trend, theme, representative and gap statements that carry accepted "
                             "evidence ids remain valid for the sources named in them"),
    }


def build_result(case, trend, ledger, gate_out, sources, synthesis, conflicts, uncertainty,
                 metrics, decomposition, reproducibility, timestamp=None):
    accepted, rejected = gate_out["accepted"], gate_out["rejected"]
    sections = OrderedDict()
    sections["case_id"] = case.get("case_id")
    sections["research_question"] = case.get("research_question")
    sections["corpus_identity"] = trend.get("corpus_identity")
    sections["reconciliation"] = trend.get("reconciliation")
    sections["time_trend"] = trend["time_trend"]
    sections["theme_evolution"] = trend["theme_evolution"]
    sections["representative_works"] = trend["representative_works"]
    sections["research_gaps"] = trend["trend_gaps"]
    sections["quantitative_anchors"] = trend["quantitative_anchors"]
    sections["year_basis"] = trend["year_basis"]
    sections["decomposition"] = decomposition
    sections["tool_calls"] = ledger.entries
    sections["tool_call_summary"] = ledger.summary()
    sections["evidence_matrix"] = [
        {"evidence_id": i.get("evidence_id"), "source_id": i.get("source_id"),
         "locator": {"page": i.get("page"), "line": i.get("line")},
         "quote": i.get("quote"), "claim": i.get("claim"), "kind": i.get("kind"),
         "stance": i.get("stance"), "sub_question_id": i.get("sub_question_id"),
         "comparison_fields": i.get("comparison_fields"),
         "quote_veracity": i.get("quote_veracity"), "locator_veracity": i.get("locator_veracity"),
         "inclusion_reason": "verbatim quote cut from %s at page %s line %s and accepted by the "
                             "fail-closed gate" % (i.get("source_id"), i.get("page"), i.get("line"))}
        for i in accepted]
    sections["gate_report"] = gate_out["report"]
    sections["rejected_evidence"] = [
        {"evidence_id": i.get("evidence_id"), "source_id": i.get("source_id"),
         "gate_reason": i.get("gate_reason"), "exclusion_reason": i.get("gate_reason"),
         "quote": clip(i.get("quote", ""), 160)} for i in rejected]
    sections["conflicts"] = conflicts
    sections["synthesis"] = synthesis
    sections["research_verdict"] = next(
        (x for x in synthesis if x.get("kind") == "overall_verdict"), None)
    sections["uncertainty"] = uncertainty
    sections["sources"] = [
        {"source_id": s["source_id"], "rel": s["rel"], "sha256": s["sha256"], "bytes": s["bytes"],
         "kind": s.get("kind"), "readable": s["readable"], "searchable": bool(s.get("searchable")),
         "quotable": bool(s.get("readable") and s.get("searchable")),
         "extraction_method": s["extraction_method"], "pages": s["pages"],
         "passages": s.get("passage_count", 0), "errors": s.get("errors", [])} for s in sources]
    sections["quality_metrics"] = metrics
    sections["reproducibility"] = reproducibility
    sections["change_log"] = reproducibility.get("change_log", [])
    sections["run_status"] = run_status(accepted, rejected, sources, trend)
    if timestamp:
        sections["generated_at"] = timestamp
    result = OrderedDict()
    result["case_id"] = sections["case_id"]
    result["research_question"] = sections["research_question"]
    contract = case.get("output_contract") or {}
    contract_map = OrderedDict()
    for key in contract:
        target = CONTRACT_ALIASES.get(_normkey(key))
        if target and target in sections:
            result[key] = sections[target]
            contract_map[key] = {"filled_by": target, "status": "mapped"}
        else:
            result[key] = {"draft": True, "status": "unavailable",
                           "reason": "本次运行无字段映射到该契约键；不编造值",
                           "declared": contract[key]}
            contract_map[key] = {"filled_by": None, "status": "unavailable"}
    for name, value in sections.items():
        if name not in result:
            result[name] = value
    result["contract_map"] = contract_map
    return result


def write_result(output_dir, result, report_md):
    atomic_write_json(os.path.join(output_dir, "result.json"), result)
    buf = io.StringIO()
    cols = ["evidence_id", "kind", "source_id", "page", "line", "claim", "quote"]
    writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore", quoting=csv.QUOTE_ALL)
    writer.writeheader()
    for row in result.get("evidence_matrix", []):
        writer.writerow({"evidence_id": row.get("evidence_id"), "kind": row.get("kind"),
                         "source_id": row.get("source_id"),
                         "page": (row.get("locator") or {}).get("page"),
                         "line": (row.get("locator") or {}).get("line"),
                         "claim": row.get("claim"), "quote": row.get("quote")})
    atomic_write_text(os.path.join(output_dir, "evidence_matrix.csv"), buf.getvalue())
    atomic_write_text(os.path.join(output_dir, "run_report.md"), report_md)
    return {"result.json": True, "evidence_matrix.csv": True, "run_report.md": True}


def render_report(result):
    L = ["# Research trend run report", "",
         "- case_id: `%s`" % result.get("case_id"),
         "- research_question: %s" % result.get("research_question"),
         "- schema_version: %s" % SCHEMA_VERSION, ""]
    tt = result.get("time_trend") or {}
    L += ["## Time trend", "", "- year basis: `%s`" % tt.get("year_basis"),
          "- years: %s" % tt.get("years_covered"), ""]
    L += ["| year | count | delta | class |", "| --- | --- | --- | --- |"]
    for c in tt.get("changes", []):
        L.append("| %s | %s | %s | %s |" % (c["year"], c["count"], c["delta"], c["classification"]))
    L += ["", "## Themes", "", "| theme | status | years |", "| --- | --- | --- |"]
    for t in (result.get("theme_evolution") or {}).get("themes", []):
        L.append("| %s | %s | %s |" % (t["theme"], t.get("status"), t.get("years")))
    L += ["", "## Representative works", ""]
    for st in (result.get("representative_works") or {}).get("stages", []):
        L.append("- stage %s: %s (coverage %s)" % (
            st["stage"], [p["source_id"] for p in st["representatives"]], st["coverage"]["coverage_ratio"]))
    L += ["", "## Gaps", "", "- quoted: %s" % (result.get("research_gaps") or {}).get("counts"),
          "", "## Quality metrics", ""]
    for k, v in (result.get("quality_metrics") or {}).items():
        L.append("- %s: %s" % (k, v))
    L += ["", "## Run status", "", "- status: `%s`" % (result.get("run_status") or {}).get("status")]
    for lim in (result.get("run_status") or {}).get("limits", []):
        L.append("- limit: %s" % lim)
    L.append("")
    return "\n".join(L) + "\n"
