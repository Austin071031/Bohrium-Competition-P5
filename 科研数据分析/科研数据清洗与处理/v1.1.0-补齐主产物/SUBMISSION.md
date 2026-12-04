# v1.1.0-补齐主产物

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-a0e888fa |
| Attempt ID | 140023 |
| 状态 | 已出分（scored / final） |
| 得分 | 55.3333 |
| 查询命令 | `playground status --attempt-id 140023 --json` |
| 父版本 | v1.0.0-初版（attempt 139083，终分 55.6667） |
| 方向 | 补齐主产物：多表读取与跨表主键去重、数据字典驱动的单位换算、工作单驱动的动作执行、质量报告的重复组与影响范围 |

## 覆盖表（本题 content 列出的主产物行为，按父版本终分判定）

| # | 主产物行为 | 父版本判定 | 依据 |
| --- | --- | --- | --- |
| 1 | 缺失值按「未检测/低于检出限/录入缺失/真值 0」分类、不填补 | 已做对 | `cleaned_table.csv` 的 `value_missing`/`value_raw` 与 `quality_report.json` 的 `missing_subtypes` 已在初版落地，`examples/minimal` 守成通过 |
| 2 | 异常值按物理上下限打标并给「保留/剔除/盖帽」理由 | 已做对 | 初版按 `physical_bounds` 打标 `below_min`/`above_max` 并保留，change_log 记「kept and flagged」 |
| 3 | 单表内按主键精确 + 近似去重 | 已做对 | 初版对 `examples/minimal` 的精确重复与尾部空格重复去重通过 |
| 4 | 编码/分隔符/日期/科学计数法/千位分隔符格式修复 | 已做对 | 初版 `read_text_any`/`detect_delimiter`/`parse_number`/`normalize_date` 覆盖，守成通过 |
| 5 | 跨表主键对齐与去重（同一记录在多张表出现多次） | 还没做对 | 父版本只读第一张数据表，`materials.data` 为列表时未合并 |
| 6 | 按数据字典自身的换算表做单位换算（非硬编码） | 还没做对 | 父版本换算表硬编码，字典 `conversion` 未读；缺换算时还把单位标签改成标准单位却不换算数值 |
| 7 | 按清洗工作单执行显式动作 | 还没做对 | 父版本从不读取 `workorder.md`，工作单指令未执行 |
| 8 | 质量报告含重复组与逐动作影响范围，数字与清洗表一致 | 还没做对 | 父版本报告只有重复计数、无重复组与影响范围 |

「还没做对」的 4 条（5/6/7/8）已全部写齐四行并放进本版本，见下。

## 本版本新进的每条行为

### 行为 1：多表读取与跨表主键去重（覆盖表 #5）

- 输入槽：`/input/case.json` 的 `materials.data`（字符串、列表、字典或多角色键），读全部数据表并合并，每行带 `_source_file`/`_source_line`。
- 输出槽：`/app/output/cleaned_table.csv` 合并后按主键跨表去重；`quality_report.json` 的 `duplicate_groups` 记保留/丢弃定位。
- 失败夹具：`examples/fixture-multitable`（两张表共享记录 M2；父版本只读第一张、输出 3 行 → 检查退出码 1；本版本输出 5 行且 M2 唯一 → 退出码 0）。
- 守成夹具：`examples/minimal`（单表，`cleaned_table.csv` 与父版本逐字节一致，退出码 0）。
- 使用者少做的一步：不再需要人工把多张表合并后再逐键核对重复。

### 行为 2：数据字典驱动的单位换算与 QC 规则（覆盖表 #6）

- 输入槽：`/input/materials/dictionary.json` 的 `conversion` / `unit_conversion` / `unit_rules` / `unit` 字段换算表，与内置表合并（字典优先，自动补反向因子）。
- 输出槽：`/app/output/cleaned_table.csv` 的 `value`/`unit` 按字典规则换算到标准单位；`change_log.json` 记 `unit_convert` 与因子；无规则时记 `unit_conversion_missing` 并保留原值原单位。
- 失败夹具：`examples/fixture-dictconv`（字典声明 `μg/mL→μg/L=1000`；父版本硬编码表无此换算、输出 `0.004 μg/L` 错误 → 退出码 1；本版本输出 `4 μg/L` → 退出码 0）。
- 守成夹具：`examples/minimal`（`mg/L↔μg/L` 换算结果与父版本一致，退出码 0）。
- 使用者少做的一步：不再需要人工读字典换算表后手改数值。

### 行为 3：工作单驱动的动作执行（覆盖表 #7）

- 输入槽：`/input/materials/workorder.md`，可为纯 JSON 或内嵌 ` ```json ` 指令块，支持 `drop_rows`、`exclude_columns`、`missing_sentinels`、`conversions`、`primary_key`。
- 输出槽：`/app/output/cleaned_table.csv` 与 `change_log.json`（动作以 `file:line` 记 `workorder_drop_row` / `workorder_exclude_columns`）。
- 失败夹具：`examples/fixture-workorder`（工作单要求删除 `flag=reject` 的行；父版本不读工作单、保留 3 行 → 退出码 1；本版本删除后 2 行 → 退出码 0）。
- 守成夹具：`examples/minimal`（工作单为纯文本、无冲突指令，`cleaned_table.csv` 与父版本一致，退出码 0）。
- 使用者少做的一步：不再需要人工把工作单的每一步翻译成代码再逐条执行。

### 行为 4：质量报告的重复组与影响范围（覆盖表 #8）

- 输入槽：数据表 + 数据字典（含重复行与换算）。
- 输出槽：`/app/output/quality_report.json` 新增 `duplicate_groups`（保留/丢弃定位）与 `impact_scope`（逐动作影响行数），并核验 `duplicate_groups` 计数与 `duplicate_rows_dropped` 一致。
- 失败夹具：`examples/minimal`（含 2 个重复组；父版本报告缺 `duplicate_groups`/`impact_scope` → 退出码 1；本版本两字段齐全且计数一致 → 退出码 0）。
- 守成夹具：`examples/minimal`（重复组 2 个、丢弃 2 行，数字与清洗表一致，退出码 0）。
- 使用者少做的一步：不再需要人工核对报告里的重复组和每个动作影响的行数。

## 各夹具退出码

| 夹具 | 脚本 | 父版本退出码 | 本版本退出码 |
| --- | --- | --- | --- |
| 跨表去重（失败） | `checks/check_multitable.py` | 1 | 0 |
| 字典换算（失败） | `checks/check_dictconv.py` | 1 | 0 |
| 工作单删行（失败） | `checks/check_workorder.py` | 1 | 0 |
| 质量报告重复组（失败） | `checks/check_quality.py` | 1 | 0 |
| 守成 `examples/minimal` | `scripts/run.py --input examples/minimal ...` | 0 | 0 |

所有夹具均为标记 EXAMPLE（非官方案例、非正式答案）。

<!-- platform-verbatim attempt=140023 -->
- status：`scored`；resultsJson.harbor_status：`scored`；scoringState.scoreIsFinal：`true`；scoringState.state：`final`；score：`55.3333`（harbor_reward 0.55333333，score_percent 55.333333）
- 评语（scoringDetails.summary）：Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.
- zeroReason：（空）
- execLog：（空）
- outcome：`partial`；execStatus：`completed`
- 分类：已出分（final；较父版本 55.6667 低 0.3334 分，本版本不并入父版本）
- createdAt：2026-12-03 14:51:00 UTC（北京时间 2026-12-03 22:51:00）；updatedAt：2026-12-03 15:51:03 UTC（北京时间 2026-12-03 23:51:03）
<!-- /platform-verbatim attempt=140023 -->
