# 科研数据清洗与处理

本目录是玻尔 12 月赛「科研数据清洗与处理」的 `v1.2.0-字段增益` 技能包。技能本体是 `SKILL.md`（英文）与 `scripts/run.py`，本文件是中文使用说明。代码整份复制自父版本 `v1.0.0-初版`（终分 55.6667），只新增三处、每处都改变主产物字段。

## 本份新进的三处（相对父版本 v1.0.0）

| # | 新进 | 落在哪个主产物 |
| --- | --- | --- |
| 1 | 按字段处理汇总表指标列（`nitrate_mg_L` 这类宽列，各自 sentinels、上下限、显式 factor 换算） | `cleaned_table.csv` 的指标列 + `change_log.json` |
| 2 | 工作单步骤账（删行/填补请求记为 `delete_refused`/`impute_refused`，不执行） | `quality_report.json` 的 `workorder_steps[]` |
| 3 | 可复算一致性与可逆换算 | `quality_report.json` 的 `consistency` |

父版本 `v1.0.0` 的 `value`/`measure`/`result`/`concentration` 长表分支原样保留，`examples/minimal` 的 `cleaned_table.csv` 与本版本逐字节相同。

## 这道题要解决的科研问题

科研数据进入分析之前往往很脏：宽表列名是缩写，缺失值有的写成空格、有的写成 `-999`，同一记录在多表重复，单位一处 `mg/L`、一处 `μg/L`，异常值可能是真实高值也可能是加样失误，质量报告最后一页数字和清洗后的表对不上。本题聚焦缺失值、异常值、重复记录、格式转换与数据质量报告五类处理。案例是发表过的汇总表转写，带故意注入的存储/编码故障、数据字典、按指标写的单位与 QC 规则、明确的清洗工作单；不是原始实验长表，禁止根据总体分布推断、禁止填补缺失或无效原值。

## 使用这份 Skill 之后，使用者少做的一步

不再需要人工把宽表里每一个指标列（`nitrate_mg_L`、`lead_ug_L`…）的缺失哨兵、上下限和单位换算因子逐列翻译成代码，再逐字段核对这些格子是否真的被处理。这份 Skill 用一条命令按数据字典对每个指标列各按各的规则处理，并在报告里留一份从清洗表现数的 `consistency`（含可逆换算）与逐步骤的工作单账，让使用者能复核每个字段、每一步，而不用重跑一遍手改。

## 怎么运行

评测环境第一条命令：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

本机复跑 `examples/minimal`：

```bash
python3 scripts/run.py \
  --input examples/minimal \
  --work /tmp/cleaning-work \
  --output /tmp/cleaning-output
```

## 输入

- `/input/case.json`：案例 id、材料角色（数据表、数据字典、工作单）与输出契约 `output_contract`。
- `/input/task.md`：任务说明。
- `/input/materials/`：转写的数据表（可带 BOM、CRLF、混用单位、缺失哨兵、重复行、越界值）、数据字典（字段语义、缺失哨兵、单位与显式换算因子、上下限、主键）、清洗工作单（按 `1.` 编号展开步骤账）。

## 输出

`/app/output/result.json` 与 `cleaned_table.csv`、`quality_report.json`/`quality_report.md`、`change_log.json`、`rules_applied.json`。缺失值按类型标记不填补；异常值打标不删除；宽指标列按该列自己的规则处理；重复行按主键去重并记日志；每条改动带 `file:line`。报告含 `workorder_steps[]`（删行/填补请求拒绝并记录）与 `consistency`（数字从清洗表和 change_log 双向现数，换算可逆，`imputed_cell_count` 恒为 0，`population_statistics_inferred` 恒为 false）。

## 限制

不填补缺失值，不推断总体统计量，不按 z 分数或箱线删除行，不静默修删；找不到数据表时诚实返回 `refused`；字段没有显式换算因子时数值原样留下、单位不改写；无工作单时 `workorder_steps` 为空数组。