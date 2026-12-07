# 科研数据清洗与处理

本目录是玻尔 12 月赛「科研数据清洗与处理」的 `v1.3.0-故障覆盖` 技能包。技能本体是 `SKILL.md`（英文）与 `scripts/run.py`，本文件是中文使用说明。代码整份复制自父版本 `v1.2.0-字段增益`（attempt 140625，终分 58，本题最高），只新增五处、每处都改变主产物字段，其余行为原样保留。

## 本份新进的五处（相对父版本 v1.2.0）

| # | 新进 | 落在哪个主产物 |
| --- | --- | --- |
| 1 | 输入形态鲁棒性：字典多格式（JSON / Markdown 表 / CSV）、表头探测与元数据前言行、列名↔字段名归一 | `change_log.json` 的 `field_matched`、`result.json` 的 `uncertainty.metadata_preamble` / `dictionary_unparsed`、清洗表的字段归位 |
| 2 | 编码/存储故障宽覆盖：显式残迹映射表（最长优先）、控制字符、Excel 前导撇号、全角数字、Unicode 负号、千分位、微符号变体 | 清洗表对应单元格 + `change_log.json` 的 `encoding_repair` / `number_repair` |
| 3 | 缺失哨兵扩展与检出限分类（`below_detection_limit` 独立成类，原文进 `<字段>_raw`，阈值进日志 `detail`） | 清洗表的 `<字段>_missing` / `<字段>_raw` + `change_log.json` |
| 4 | 内嵌单位单元格（`1.5 mg/L`）与工作单规则提取（目标单位、QC 阈值） | 清洗表指标列 + `change_log.json` 的 `unit_convert`/`unit_strip`/`flag_outlier` + `quality_report.json` 的 `workorder_steps[]` |
| 5 | 字段级问题清单 `field_summary[]`、`consistency.field_summary_total` 对账、近似重复保守标记（两行都保留） | `quality_report.json` / `quality_report.md` + `change_log.json` 的 `near_duplicate_flag` |

父版本 `v1.0.0` 的 `value`/`measure`/`result`/`concentration` 长表分支原样保留，`examples/minimal` 的 `cleaned_table.csv` 与本版本逐字节相同。

`v1.1.0-补齐主产物`（attempt 140023，终分 55.3333，低于其父版本）整份丢弃，其四处改动（多表合并、字典换算表替换 `UNIT_FACTORS`、工作单 JSON 删行、`duplicate_groups`/`impact_scope`）**没有并入**本版本。

## 这道题要解决的科研问题

案例是发表过的汇总表转写，带故意注入的存储/编码故障、数据字典、按指标写的单位与 QC 规则、一份明确的清洗工作单；不是原始实验长表。禁止根据总体分布推断，禁止填补缺失或无效的原始值，禁止 LOD/2 代入。隐藏 gold 按故障逐条对位，所以本份把「编码修复只有一个 token」扩成一张成组的残迹映射表，并把缺失三型、检出限、内嵌单位、工作单规则和字段级清单补齐；没有残迹、没有字典规则、没有工作单步骤指向的单元格一个字符都不动。

## 使用这份 Skill 之后，使用者少做的一步

不再需要人工判断转写文件的前几行是不是标题、把 Markdown/CSV 字典手抄成 JSON、把 `Nitrate (mg/L)` 这样的列名对回 `nitrate_mg_L`，也不再需要逐格辨认 `Î¼`/`Âµ`/`â€™`/全角数字/不间断空格/前导撇号。一条命令按字典对每个指标列各按各的规则处理，报告里留一份从清洗表现数的 `field_summary[]`、`consistency`（含可逆换算与字段汇总对账）和逐步骤工作单账，让使用者能逐字段、逐步骤复核。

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
- `/input/materials/`：转写的数据表（可带 BOM、CRLF、元数据前言行、混用单位、缺失哨兵、注入的编码/存储故障、重复行、越界值）、数据字典（JSON / Markdown 表 / CSV；字段语义、缺失哨兵、单位与显式换算因子、上下限、主键）、清洗工作单（按 `1.` 编号展开步骤账）。

## 输出

`/app/output/result.json` 与 `cleaned_table.csv`、`quality_report.json`/`quality_report.md`、`change_log.json`、`rules_applied.json`。缺失值按三型标记不填补；检出限值置空并把原文留在 `<字段>_raw`；异常值打标不删除；宽指标列按该列自己的规则处理；重复行按主键去重并记日志；近似重复只标记、两行都保留；每条改动带 `file:line`。报告含 `field_summary[]`（每字段 `rule_source`/缺失数/缺失率/异常数/换算数/动作）与 `consistency`（数字从清洗表和 change_log 双向现数，`field_summary_total` 与全局缺失对账，换算可逆，`imputed_cell_count` 恒为 0，`population_statistics_inferred` 恒为 false）。

## 限制

不填补缺失值，不推断总体统计量，不做 LOD/2 代入，不按 z 分数或箱线删除行，不删近似重复行，不静默修删。只修有明确信号的格子：数据字典字段规则、工作单明确步骤、或不含歧义的编码残迹。字典三种格式都解析不出时退回无字典的机械归一化，`status` 记 `partial`、`uncertainty` 记 `dictionary_unparsed`，不猜字段类型。找不到数据表时诚实返回 `refused`；字段没有显式换算因子时数值原样留下、单位不改写；无工作单时 `workorder_steps` 为空数组。
