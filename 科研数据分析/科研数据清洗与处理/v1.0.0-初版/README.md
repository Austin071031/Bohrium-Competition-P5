# 科研数据清洗与处理

本目录是玻尔 12 月赛「科研数据清洗与处理」的 `v1.0.0-初版` 技能包。技能本体是 `SKILL.md`（英文）与 `scripts/run.py`，本文件是中文使用说明。

## 这道题要解决的科研问题

科研数据进入分析之前往往要经过一段很脏的路：仪器导出的宽表列名是缩写，缺失值有的写成空格、有的写成 `-999`，同一个样品在表里出现多次，单位一处是 `mg/L`、一处是 `μg/L`；异常值可能是真实高值，也可能是加样失误；数据质量报告最后一页的数字和清洗后的表对不上。这些事单看都不难，但在真实课题里必须一次做对、反复做对，并且让别人也能核对。本题聚焦缺失值、异常值、重复记录、格式转换与数据质量报告五类处理，要求交付可复核的结果和规则。

## 使用这份 Skill 之后，使用者少做的一步

不再需要人工把数据字典里的字段语义、缺失值口径、单位换算和物理上下限逐条翻译成清洗代码，再逐行核对质量报告数字是否与清洗表一致。这份 Skill 用一条命令按数据字典和工作单完成有界清洗，并在写报告时直接从清洗表重算缺失、异常、重复和转换的数目，报告数字不会与结果表漂移。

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

- `/input/case.json`：案例 id、材料角色（数据表、数据字典、工作单）和输出契约 `output_contract`。
- `/input/task.md`：任务说明与清洗工作单。
- `/input/materials/`：转写的数据表（可带 BOM、CRLF、混用单位、缺失哨兵、重复行、越界值）、数据字典（字段语义、缺失哨兵、单位、物理上下限、主键）、清洗工作单。

## 输出

`/app/output/result.json`（含 `case_id`、`status`、`output_contract`、`exceptions`、`uncertainty`、`change_records` 等）与配套的 `cleaned_table.csv`、`quality_report.json` / `quality_report.md`、`change_log.json`、`rules_applied.json`。缺失值按类型保留不填补，异常值打标不删除，重复行按主键去重并留日志，每条改动带 `file:line` 证据。

## 限制

不填补缺失值，不推断总体统计量，不静默删除异常或重复；找不到数据表时诚实返回 `refused`；无法确定的契约字段写 `null` 并在 `uncertainty` 里标 `draft`。
