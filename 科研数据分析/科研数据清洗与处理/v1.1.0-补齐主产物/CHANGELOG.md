# CHANGELOG

## v1.1.0-补齐主产物

在父版本 `v1.0.0-初版`（attempt 139083，终分 55.6667）基础上，一次性补齐父版本尚未做对的四类主产物行为。每条行为均有失败夹具（父版本退出码非 0）与守成夹具（`examples/minimal`，父版本与新版 `cleaned_table.csv` 逐字节一致，退出码仍为 0）。

1. **多表读取与跨表主键去重**（`cleaned_table.csv`）
   - 输入槽：`case.json` 的 `materials.data` 支持字符串、列表、字典与多角色键，读全部数据表并合并。
   - 输出槽：合并后的 `cleaned_table.csv` 按主键跨表去重，重复组记录保留/丢弃的 `file:line`。
   - 失败夹具：`examples/fixture-multitable`（两张表共享记录 M2，父版本只读第一张、输出 3 行；新版输出 5 行且 M2 唯一）。
   - 检查脚本：`checks/check_multitable.py`。

2. **数据字典驱动的单位换算与 QC 规则**（`cleaned_table.csv` 的 `value`/`unit` + `change_log.json`）
   - 输入槽：`dictionary.json` 的 `conversion` / `unit_conversion` / `unit_rules` / `unit` 字段换算表，与内置表合并（字典优先，自动补反向因子）。
   - 输出槽：按字典规则把数值换算到分析物标准单位并记入 `change_log.json`；无规则时保留原值原单位并记 `unit_conversion_missing`（修正父版本把单位标签改成标准单位却不换算数值的静默错误）。
   - 失败夹具：`examples/fixture-dictconv`（字典声明 `μg/mL→μg/L=1000`，父版本硬编码表无此换算、输出 `0.004 μg/L` 错误；新版输出 `4 μg/L`）。
   - 检查脚本：`checks/check_dictconv.py`。

3. **工作单驱动的动作执行**（`cleaned_table.csv` + `change_log.json`）
   - 输入槽：`workorder.md` 可为纯 JSON 或内嵌 ` ```json ` 指令块，支持 `drop_rows`、`exclude_columns`、`missing_sentinels`、`conversions`、`primary_key`。
   - 输出槽：指令实际执行并以 `file:line` 记入 `change_log.json`。
   - 失败夹具：`examples/fixture-workorder`（工作单要求删除 `flag=reject` 的行，父版本不读工作单、保留 3 行；新版删除后 2 行）。
   - 检查脚本：`checks/check_workorder.py`。

4. **质量报告的重复组与影响范围**（`quality_report.json`）
   - 输入槽：数据表 + 字典（含重复行与转换）。
   - 输出槽：`quality_report.json` 新增 `duplicate_groups`（保留/丢弃定位）与 `impact_scope`（逐动作影响行数），并核验重复组计数与丢弃行数一致。
   - 失败夹具：`examples/minimal`（含 2 个重复组，父版本报告缺 `duplicate_groups`/`impact_scope`；新版两字段齐全且计数一致）。
   - 检查脚本：`checks/check_quality.py`。

所有夹具均为标记 EXAMPLE（非官方案例、非正式答案）。父版本退出码均为 1，新版均为 0。
