# CHANGELOG

## v1.4.0-定向增益

- 只改 `scripts/run.py` 的 `supplementary()` 与它写进 `supplementary_search` 的字段：把原来一条混着所有原因的 `supplement-001`，改成按漏检主类各做一条定向本地查询（同义词补未覆盖词、字段放宽到 title+abstract、时间窗扩到记录年份、来源改为记录所在来源），每条查询单独成一次 pass，命中断只属于该 pass。
- `supplementary_search` 新增 `passes[]`（query_id、designed_from_code、query、fields、time_window、source、new_hit_ids、miss_count_before/after、marginal_hits、stopped_because）与 `same_reference_set_comparison`（denominator_before/after 相等、numerator_before/after、miss_count_before/after、misses_decreased、explained_by_new_hits）。
- `identifier_anomaly`、`not_in_local_corpus`、`residual_unclassified`、`unavailable_record` 不发明查询，在 `passes` 写明不触发原因；`unavailable_record` 不进 `new_hits`。
- 修一处归因落点（不改读哪份元数据）：`source_not_indexed` 的 `query` 从固定 `queries[0]` 改为「来源列表里确实没有该记录来源」的那条查询，evidence 仍带 `file:line`。
- 未并入 v1.1.0（补检命中须有本地记录背书）与 v1.3.0（归因改读参考集自身元数据、补检放宽来源/年份过滤）的三处改动；`target = local_hit or ref`、`record_year/record_source(local_hit or ref)`、`local_query_match` 的来源/年份过滤保持 v1.2.0 原样。
- 附带开发用检查 `checks/check_directed_supplement.py` 与失败夹具 `checks/fixtures/directed-supplement/`（均标明 EXAMPLE，不进入提交包）。

## v1.2.0-不可用处置

- 只改一条：`scripts/run.py` 的漏检归因与补检逻辑中，带撤稿/撤回/无法获取全文标记的参考条目不再被归因为查询式/字段/来源问题，也不再被补检"找回"成命中，而是归因为 `unavailable_record`（带原因）并保留为残余漏检。
- `supplementary_search.new_hits` 不再包含不可用条目；`miss_count_after` 与 `coverage_rate_after_supplement` 不再被不可用条目虚抬；`coverage.denominator_definition` 同步说明不可用条目保留但不补检找回。
- SKILL.md / README.md 同步说明该约束；其余流水线、输出字段与契约预填不变。
- 附带开发用检查 `checks/check_unavailable_records.py` 与失败夹具 `checks/fixtures/retracted-unavailable/`（均标明 EXAMPLE，不进入提交包）。
