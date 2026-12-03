# 科研数据清洗与处理

本目录是玻尔 12 月赛「科研数据清洗与处理」的 `v1.1.0-补齐主产物` 技能包。技能本体是 `SKILL.md`（英文）与 `scripts/run.py`，本文件是中文使用说明。本版本在父版本 `v1.0.0-初版`（终分 55.6667）基础上，一次性补齐父版本尚未做对的四类主产物行为。

## 这道题要解决的科研问题

科研数据进入分析之前往往要经过一段很脏的路：仪器导出的宽表列名是缩写，缺失值有的写成空格、有的写成 `-999`，同一个样品在多张表里出现多次，单位一处是 `mg/L`、一处是 `μg/L`；异常值可能是真实高值，也可能是加样失误；数据质量报告最后一页的数字和清洗后的表对不上。本题聚焦缺失值、异常值、重复记录、格式转换与数据质量报告五类处理，要求交付可复核的结果和规则。

## 本版本补齐的四类行为

| 行为 | 输入槽 | 输出槽（主产物变化） |
| --- | --- | --- |
| 多表读取与跨表主键去重 | `case.json` 的 `materials.data` 为多文件列表 | `cleaned_table.csv` 合并所有表并去重 |
| 数据字典驱动的单位换算 | `dictionary.json` 的 `conversion`/`unit` 字段换算表 | `cleaned_table.csv` 的 `value`/`unit` 与 `change_log.json` 换算记录 |
| 工作单驱动的动作执行 | `workorder.md` 内嵌 JSON 指令（删行、删列、缺失哨兵、主键覆盖） | `cleaned_table.csv` 与 `change_log.json` 的动作证据 |
| 质量报告的重复组与影响范围 | 数据表 + 字典（产生重复/转换） | `quality_report.json` 的 `duplicate_groups` 与 `impact_scope` |

## 使用这份 Skill 之后，使用者少做的一步

不再需要人工逐张表合并后手工比主键去重；不再需要人工读字典里的换算表后手改数值；不再需要人工把工作单的每一步翻译成代码再逐条执行；也不再需要人工核对报告里的重复组和每个动作影响的行数。这份 Skill 用一条命令按数据字典和工作单完成有界清洗，并在写报告时直接从清洗表重算缺失、异常、重复组与转换，报告数字不会与结果表漂移。

## 怎么运行

技能安装目录一般为 `/skills/weekly-skill`，提交落点是 `/app/submission/SKILL.md`。在评测环境里第一条命令是：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

在本机用自带示例夹具复跑（不改输入/输出时不需要任何参数）：

```bash
python3 scripts/run.py \
  --input examples/minimal \
  --work /tmp/cleaning-work \
  --output /tmp/cleaning-output
```

## 输入

- `/input/case.json`：案例 id、材料角色（数据表可为单文件或文件列表、数据字典、工作单）和输出契约 `output_contract`。
- `/input/task.md`：任务说明与清洗工作单。
- `/input/materials/`：一张或多张转写的数据表（可带 BOM、CRLF、混用单位、缺失哨兵、重复行、越界值）、数据字典（字段语义、缺失哨兵、单位与换算表、物理上下限、主键）、清洗工作单（可为纯文本，也可内嵌 JSON 指令）。

## 输出

`/app/output/result.json`（含 `case_id`、`status`、`output_contract`、`exceptions`、`uncertainty`、`change_records` 等）与配套的 `cleaned_table.csv`、`quality_report.json` / `quality_report.md`、`change_log.json`、`rules_applied.json`。缺失值按类型保留不填补，异常值打标不删除，重复行按主键去重并记录保留/丢弃的 `file:line`，每条改动带证据。质量报告含重复组与逐动作影响范围。

## 限制

不填补缺失值，不推断总体统计量，不静默删除异常或重复；找不到数据表时诚实返回 `refused`；字典未提供换算规则时保留原值与原单位并记为 `unit_conversion_missing`（不把单位标签改成标准单位却不换算数值）；无法确定的契约字段写 `null` 并在 `uncertainty` 里标 `draft`。
