# 合成案例说明（CASES）

三个合成案例位于 `examples/`，均为 **illustrative（示意）** 夹具，不是官方案例，也不冒充
正式结果。每个案例由 `tests/make_examples.py` 生成（本机脚本，不进包），输入由
`case.json` + `task.md` + `materials/` 与 `expected_notes.md` 组成。

## case_a：检索日志 + 响应 + 引用图 + 2 篇全文

- 输入：`materials/queries.json`（1 条查询日志，hits=12）、`responses.json`（3 条
  Crossref 风格题录）、`references.json`（引用图，含 2 条本地拿不到的引用）、
  `paper_p.md`（RCT 全文）、`paper_q.md`（队列全文，摘要自称 case-control）。
- 预期（`expected_notes.md`）：
  - 检索结果五块齐全：queries / candidates / ranking_or_filter / iterations / gap_notes；
  - 3 条纯题录为 `metadata_only`：`appraisal_ref=null` 且进 `状态说明.not_appraised`；
  - 2 篇全文进评价表；引用图里的不可得文献进 `gap_notes(unreachable)`；
  - 声明元数据 year=2023 vs 响应 year=2024 → `metadata_check` 有 mismatch；
  - 论文 q 摘要（case-control）与方法（cohort）两读数不一致 → `study_type_check.agree=false`，
    取方法/结果侧，产生 `type_conflict` 与 `adjudication`；
  - 全文本 `decisive_ratio ≥ 0.80`，recheck FAIL = 0。

## case_b：只有全文（语料筛选降级路径）

- 输入：仅 3 篇全文（RCT、队列、横断面诊断），无查询日志/响应/引用图。
- 预期：
  - 检索层降级为语料筛选：queries 一条本地合成检索式（`source=local_synthetic`），
    `iterations` 记一跳（合成检索式 → 本地候选集），`gap_notes` 至少一条
    `off_scope`（明确不做联网检索）；
  - `counts` 与 `状态说明.resolution_summary` 写明降级，不假装做过联网检索；
  - 3 篇全文全部进评价表，`decisive_ratio ≥ 0.80`。

## case_c：元数据冲突 + 缺标识符

- 输入：`case.json` 声明 2 条元数据（含 1 条错误年份）、`responses.json`（2 条响应，其中
  1 条无 DOI/PMID）、`paper.md`（哮喘 RCT 全文）。
- 预期：
  - `metadata_check` 同时有 match 与 mismatch（年份 2005 vs 2006），冲突进
    `状态说明.conflicts` 与 `证据记录.adjudication`；
  - 无 DOI/PMID 的记录进 `状态说明.missing_metadata`；
  - `gap_notes` 有 `metadata_missing` 与 `access_limited`；
  - 原文句子不被覆盖（引文均来自原文）。

## 复跑

```bash
python3 scripts/run.py --case examples/case_a/case.json --input-root examples/case_a --work /tmp/w --output /tmp/r.json
python3 scripts/run.py --self-check   # 包内 selftest 跑三案例全部断言
python3 scripts/contrast.py --case examples/case_a --work /tmp/w  # full vs generic 对照
```

差异由 `expected_notes.md` 逐条对照；`selftest.py` 的断言与 `expected_notes.md` 一致，
退出码 0 即三者全过。