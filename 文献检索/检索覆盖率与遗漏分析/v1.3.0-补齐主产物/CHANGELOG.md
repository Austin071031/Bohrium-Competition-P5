# CHANGELOG

## v1.3.0-补齐主产物

- 补齐两条父版本还没做对的主产物行为（各带失败夹具 + 守成夹具）：
  1. 漏检归因（`source_not_indexed` / `time_window_cutoff`）改用参考集自身 `source`/`year` 元数据，不再取本地导入记录的 `source`/`year`（两者不一致时父版本会把归因误写为 `residual_unclassified`）。
  2. 补检命中判定（`local_query_match`）不再拿本地记录的 `source`/`provider` 标签与查询来源比对，也不再用本地年份卡窗口；按标识符（或标题+作者+年份）先锁定、再用查询词命中，避免 Crossref 等 provider 标签被误拒导致遗漏不下降。
- `evidence` 中漏检归因的 `file:line` 定位点由本地导入记录改为参考集条目（与归因主体一致）。
- SKILL.md / README.md 同步说明；附带开发用检查 `checks/check_attribution_metadata.py`、`checks/check_supplement_recovery.py` 与失败夹具 `checks/fixtures/attribution-metadata/`、`checks/fixtures/supplement-source-label/`（均标明 EXAMPLE，不进入提交包）。

## v1.2.0-不可用处置

- 只改一条：`scripts/run.py` 的漏检归因与补检逻辑中，带撤稿/撤回/无法获取全文标记的参考条目不再被归因为查询式/字段/来源问题，也不再被补检"找回"成命中，而是归因为 `unavailable_record`（带原因）并保留为残余漏检。
- `supplementary_search.new_hits` 不再包含不可用条目；`miss_count_after` 与 `coverage_rate_after_supplement` 不再被不可用条目虚抬；`coverage.denominator_definition` 同步说明不可用条目保留但不补检找回。
- SKILL.md / README.md 同步说明该约束；其余流水线、输出字段与契约预填不变。
- 附带开发用检查 `checks/check_unavailable_records.py` 与失败夹具 `checks/fixtures/retracted-unavailable/`（均标明 EXAMPLE，不进入提交包）。
