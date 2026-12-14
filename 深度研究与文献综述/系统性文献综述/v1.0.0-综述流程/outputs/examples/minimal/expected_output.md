# Example output (EXAMPLE ONLY - not a formal case result)

This file shows the interface and the shape of `result.json` produced by the
minimal example under `examples/minimal/`. **It is an illustrative example, not
a formal case result and not a platform score.** The example material is one
short local record, so the counts are small.

Command:

```bash
python3 scripts/run.py \
  --input  examples/minimal \
  --work   /tmp/slr-example/work \
  --output /tmp/slr-example/out
```

Exit code `0`, `run_status.status = "success"`, runtime < 1 s, 0 model requests.

## Excerpt of result.json (keys trimmed for readability)

```json
{
  "case_id": "example-minimal-slr",
  "review_protocol": {
    "concept_blocks": [
      {"block_id": "P", "concept": "population", "terms": ["benchmark", "forecast", "linear"], "intent": "明确研究结论适用的对象、数据集或领域边界"},
      {"block_id": "I", "concept": "intervention", "terms": ["architecture", "model", "transformer"], "intent": "定位被评估的方法或干预"},
      {"block_id": "O", "concept": "outcome", "terms": ["accuracy", "error", "metric", "performance"], "intent": "确定用什么指标衡量结果"},
      {"block_id": "S", "concept": "design", "terms": ["benchmark", "comparison", "evidence"], "intent": "限定纳入的研究类型"},
      {"block_id": "L", "concept": "limit", "terms": ["year", "language"], "intent": "把检索限制在事先声明的时间窗与语言内"}
    ],
    "search_strategy": {
      "databases": "local-fixed-corpus (1 readable text sources)",
      "expressions": [
        {"expr_id": "Q1", "field": "ti,ab,ft", "expression": "(\"benchmark\" OR \"forecast\" OR \"linear\") AND (\"architecture\" OR \"model\") AND (\"accuracy\" OR \"error\") AND (\"benchmark\" OR \"comparison\")", "limits": {"time_range": "2019-2025", "language": "en"}, "intent": "宽检索：概念块之间 AND、同义词之间 OR"}
      ]
    }
  },
  "eligibility_criteria": {
    "inclusion": [{"clause_id": "I1", "text": "材料必须为本机可读取的全文文本", "priority": 1}],
    "exclusion": [{"clause_id": "E1", "text": "仅元数据、无正文或不可读的来源不纳入", "priority": 1}],
    "priority_order": ["E1", "I1", "E3", "I2", "E2", "I3", "I4"],
    "conflict_handling": "条款冲突时按 priority_order 取最高优先级条款的判定，并在筛选记录里标 clause_conflict=true"
  },
  "screening": {
    "prisma_counts": {"identified": 2, "screened_title_abstract": 2, "excluded_title_abstract": 1,
                       "screened_full_text": 1, "excluded_full_text": 0, "included": 1, "reasons": {"E1": 1}},
    "included_source_ids": ["S01"],
    "records": [
      {"record_id": "R1-S01", "round": "title_abstract", "decision": "include", "clause_id": "I2",
       "concept_hits": ["I"], "reason": "题录命中概念块 I，进入全文轮", "screener": "auto"},
      {"record_id": "R2-S01", "round": "full_text", "decision": "include", "clause_id": "I3",
       "concept_hits": ["P", "I", "O", "S"], "reason": "全文命中概念块 P, I, O, S 且报告了结局数据，纳入",
       "screener": "auto", "basis": {"page": 1, "line": 3}}
    ]
  },
  "appraisal": {
    "instrument": "SLR-MQ 5-domain methodological quality checklist",
    "studies": [{"source_id": "S01", "score": 3, "score_max": 5, "overall_level": "moderate",
                 "domains": [{"domain_id": "D5", "domain": "局限与偏倚讨论", "judgement": "partial",
                              "basis": {"page": 1, "line": 5}}],
                 "effect_on_conclusions": "该研究的证据只支撑限定条件下的一般性结论，需与同题研究交叉"}]
  },
  "evidence_matrix": [
    {"evidence_id": "E0001", "source_id": "S01",
     "locator": {"page": 1, "line": 3, "source_id": "S01", "quote": "The transformer architecture achieves state-of-the-art accuracy and outperforms the linear baseline by 12.5 percent on the heuristic benchmark."},
     "quote": "The transformer architecture achieves state-of-the-art accuracy and outperforms the linear baseline by 12.5 percent on the heuristic benchmark.",
     "stance": "supports", "claim_direction": "positive",
     "screening_reason": "included at full-text round; see screening.records",
     "inclusion_reason": "admitted: verbatim quote in S01 p1; sub-question SQ1; kind=prose; source=auto"}
  ],
  "research_verdict": {"direction": "supports_positive", "confidence": "low",
                       "statement": "总体判断：就本批纳入研究看，支持被评估方案占优的证据更多。来自 1 个来源的 N 条可核验证据（正向 a / 反向 b）..."},
  "run_status": {"status": "success",
                 "status_breakdown": {"material_missing": [], "undetermined": [], "run_failure": []}},
  "quality_metrics": {"quote_veracity": 1.0, "locator_veracity": 1.0, "back_link_rate": 1.0}
}
```

## What to check after a real run

- `run_status.status` and `run_status.status_breakdown`
- `quality_metrics.quote_veracity` and `locator_veracity` (must be 1.0)
- `screening.prisma_counts` arithmetic (`screened_full_text >= included`)
- every `evidence_matrix[].inclusion_reason` and `screening_reason` present
- `contract_map` shows no contract key left unmapped
