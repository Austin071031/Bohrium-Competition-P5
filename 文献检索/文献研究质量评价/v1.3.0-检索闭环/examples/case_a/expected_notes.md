# case_a 预期（illustrative，非官方案例）

输入：查询日志 + Crossref 风格响应 + 引用图 + 2 篇全文。
预期：检索结果五块齐全（queries/candidates/ranking_or_filter/iterations/gap_notes）；
responses 中的纯题录记录为 metadata_only，appraisal_ref=null 且进 not_appraised；
2 篇全文进评价表；引用图里拿不到的文献进 gap_notes(unreachable)；decisive_ratio ≥ 0.80。
刻意构造：①paper_q.md 摘要自称 case-control 而方法段自称 cohort → study_type_check 两读数不一致，取方法/结果侧，产生 type_conflict 与 adjudication；②声明元数据 year=2023 而响应 year=2024 → metadata_check mismatch，进入 conflicts 与 adjudication。
