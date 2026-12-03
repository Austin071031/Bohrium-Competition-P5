# CHANGELOG

## v1.2.0-不可用处置

- 只改一条：`scripts/run.py` 的漏检归因与补检逻辑中，带撤稿/撤回/无法获取全文标记的参考条目不再被归因为查询式/字段/来源问题，也不再被补检"找回"成命中，而是归因为 `unavailable_record`（带原因）并保留为残余漏检。
- `supplementary_search.new_hits` 不再包含不可用条目；`miss_count_after` 与 `coverage_rate_after_supplement` 不再被不可用条目虚抬；`coverage.denominator_definition` 同步说明不可用条目保留但不补检找回。
- SKILL.md / README.md 同步说明该约束；其余流水线、输出字段与契约预填不变。
- 附带开发用检查 `checks/check_unavailable_records.py` 与失败夹具 `checks/fixtures/retracted-unavailable/`（均标明 EXAMPLE，不进入提交包）。
