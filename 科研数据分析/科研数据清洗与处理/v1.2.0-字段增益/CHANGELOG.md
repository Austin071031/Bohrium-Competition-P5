# CHANGELOG

## v1.2.0-字段增益

整份复制自父版本 `v1.0.0-初版`（attempt 139083，终分 55.6667）。`examples/minimal` 的 `cleaned_table.csv` 与父版本逐字节相同。只新增三处，每处都改变主产物字段；不并入 v1.1.0 的任何改动。

1. **按字段处理宽指标列**（`cleaned_table.csv` 的指标列 + `change_log.json`）
   - 长表 `value`/`measure`/`result`/`concentration` 分支原样保留（缺失分类、`UNIT_FACTORS` 换算、`physical_bounds` 打标）。
   - 对字典里其余字段再走一遍：进入条件是名字不是上面四个、且 `type` 为 `numeric`/`measure`，或字段带 `factor`/`multiplier`/`canonical_unit`/`min`/`max`。
   - 缺失：字段 `missing_sentinels` ∪ 全局哨兵，命中写 `<字段>_missing`/`<字段>_raw`，动作 `mark_missing`；真值 0 不算缺失；一律不填补。
   - 上下限：字段 `min`/`max`，否则 `qc.min`/`qc.max`，否则 `physical_bounds[字段名]`；越界只写 `<字段>_outlier`，动作 `flag_outlier`，行保留。
   - 换算：只有字段有正的显式 `factor`/`multiplier`，且 `stored_unit` 与 `canonical_unit` 不同，才乘因子；动作 `unit_convert` 带 `before_value`/`after_value`/`factor`/`inverse_factor`。无因子则数值原样、单位不改写。
   - 单元格 latin-1 乱码 `Î¼` 只替换为 `μ`，动作 `encoding_repair`。
   - 字典未提及的列只做空白折叠，`uncertainty` 记 `field_without_rule`。

2. **工作单步骤账**（`quality_report.json` 的 `workorder_steps[]`）
   - 读取工作单（角色 `workorder`），按 `^\s*\d+\.` 识别步骤，每条带 `step_index`/`source`（file:line）/`text`/`applied`/`action`/`fields`。
   - 删行（drop/delete/删除/剔除）→ `delete_refused`；填补（mean/median/mode/impute/填补/均值等）→ `impute_refused`；两者 `applied: false`，不执行。
   - 只有步骤同时出现列名和显式因子（factor/×/*/乘以 后正数）才记为换算；其余按已发生的动作记账（空白/日期/缺失/越界/去重/报告/单位），对不上记 `not_applied`。
   - 无工作单时 `workorder_steps` 为空数组。

3. **可复算一致性与可逆换算**（`quality_report.json` 的 `consistency`）
   - `row_count`/`missing_count`/`outlier_count`/`conversion_count` 各带 `from_table`、`from_changelog`、`equal`，数字不手写。
   - `reversible` 对每条 `unit_convert` 用 `after_value × inverse_factor == before_value`（Decimal）核验，列出失败 `source`。
   - `imputed_cell_count` 恒为 0，`population_statistics_inferred` 恒为 false。
   - 任一 `equal` 为 false 或可逆失败：`result.json` 的 `status` 保持 `partial`，差异写入 `exceptions`；不改清洗表数字凑一致。

本机 EXAMPLE（不进提交包、不进仓库）：
- 宽表夹具 `checks/fixtures/wide-metrics/`（本机 dev 目录）：`study_id` + `nitrate_mg_L` + `lead_ug_L`，无 `value` 列。父版本 `nitrate_mg_L` 仍为 `1.5`、检查退出码 1；本版本 `1.5→1500`、`-999` 记缺失、`250` 留行并打 `above_max`、`impute_refused` 与 `delete_refused` 在步骤账、`consistency.reversible.ok=true`、`imputed_cell_count=0`、退出码 0。
- 真实发表汇总表（本机）：WHO《Guidelines for drinking-water quality》第 4 版（2017）化学品健康参考值示例子集（arsenic 0.01、cadmium 0.003、lead 0.01、mercury 0.006、nitrate 50 mg/L），本地字典对前四列给 `canonical_unit=μg/L, factor=1000`。父版本数值不变；本版本 0.01→10、0.003→3、0.006→6，`imputed_cell_count=0`、`status=success`。仅为本地功效示例，不是平台 3 个隐藏案例。