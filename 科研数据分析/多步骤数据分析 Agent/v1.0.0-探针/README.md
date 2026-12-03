# 多步骤数据分析 Agent（v1.0.0-探针）

第五期（12 月赛）「科研数据分析」赛道「多步骤数据分析 Agent」的首个骨架。技能目录名与 `SKILL.md` frontmatter `name` 均为 `multi-step-data-analysis`。挑战 ID：`agent-6aefb2fd`。

它只做一件事：把一条真实分析任务从原始表推到可交回的报告，并把计算依据留在磁盘上。一条命令跑完五段——分类、有界机械修复、分析、交付核验、契约预填——产出 `/app/output/result.json`（含 `case_id` 与该案例声明的全部 `output_contract` 字段）以及清洗表、原始快照、规则与行数影响台账、统计结果、图形、报告、自检结果。

本版本是探针：目标是让主产物尽早落盘、管线在预算内跑通，不加方向检查。

## 解决的科研问题

科研人员交给 Agent 的常常是一批原始表格加一句需求。题面 point 出的失败模式是：任务边界不清、输入输出不固定、过程不可复核、关键证据缺失（清洗掉多少行、按什么规则筛、异常值怎么定都说不清）、失败后无法定位或恢复。本题要求覆盖缺失值、异常值、重复记录、统计假设、图表选择、代码运行、数据库字段等检查点。这份骨架把这条链条做成可复跑、可回算的固定流程，每一步都留下 `file:line` 证据。

## 怎么运行

评测环境第一条命令（技能装在 `/skills/weekly-skill`）：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

脚本默认 `--input /input --work /app/work --output /app/output`，因此不带参数即可。本机用自带示例夹具复跑（夹具是合成示意数据，不是正式案例）：

```bash
python3 scripts/run.py --input examples/minimal --work /tmp/probe-work --output /tmp/probe-out
```

退出码在全部情况下都是 0，包括只能交付 `partial` 的情况，保证链条不因脏输入中断；运行不消耗模型请求。

## 输入

- `/input/case.json`：`case_id`、`materials`（角色 → 文件路径）、`output_contract`。
- `/input/task.md`：任务说明，用于查找声明的分组字段，并在 `case.json` 缺 `case_id` 时取名。
- 材料文件：`csv`/`tsv`/`json`/SQLite `.db/.sqlite/.sqlite3`/`.sql` 文本转储。案例没有声明但输入树里存在的同类文件也会被读取，并记为 `undeclared_material`。

## 输出（写在 `/app/output`）

| 文件 | 内容 |
| --- | --- |
| `result.json` | `case_id`、`status`、`output_contract`、`contract_results`（契约逐字段预填）、`results`、带 `file:line` 的 `sources`、`uncertainty`、`change_records`、`notes`、`draft_contract_fields` |
| `cleaned_table.csv` | 清洗表，首列 `source_line` 指回原始文件行号 |
| `raw_snapshot.csv` | 未改动的原始文本快照（分隔符类来源） |
| `quality_report.json` | 规则表、逐规则计数、原始快照、运行备注 |
| `change_log.json` | 有序动作清单：哪条规则动了哪一行、原始值保留 |
| `statistics.json` | 描述统计、分组比较、相关 |
| `figures/*.png` | 分组均值柱（标 n）、直方图、散点，聚合值一律从清洗表重算 |
| `report.md` | 可直接进组会材料的说明 |
| `verification.json` | 四项交付自检，全部从落盘文件回读 |

## 五段职责

1. **分类**：定位 `case.json` / `task.md`，解析材料并判型，文本按 UTF-8-BOM / UTF-8 / GBK / latin-1 逐级回退并记录用了哪一级。
2. **有界机械修复**：列名对齐字典（`exact`/`alias`/`substring`，未映射列保留原名并上报）；缺失单元格按列分类后保持缺失，不填补；仅在字典声明了换算因子时换算单位；越界值打标但保留；精确重复行删除并保留最早源行号；主键冲突两行都保留并打标。每条规则的行/列影响写进 `quality_report.json → rules.impact_ledger`。
3. **分析**：清洗表的描述统计；分组字段依次按字典声明、`task.md` 提及、最低基数选取并记录依据；两组用 Welch t 检验、多组用单因素 ANOVA F，附 Levene 型方差齐性筛查，任一组 n<2 时拒绝比较；给出效应量（Cohen's d、η²）；配对完整的相关系数。
4. **交付核验**：回读 `cleaned_table.csv` 重算每个上报均值；检查图形存在且体积非平凡；检查 `result.json` 可解析且契约字段齐备；检查交付文本中没有未填写标记词（六个词，名单在 `run.py` 里运行时拼装，避免源码与文档自身出现该词而被误判）。
5. **契约预填**：把 `output_contract` 的每个键映射到交付产物；找不到对应产物的键写入实测事实并标 `{"draft": true, ...}`，列入 `draft_contract_fields`，`status` 保持 `partial`。

## 状态判定口径

`status = "success"` 要求：清洗后有行、四项自检全通过、无 draft 契约字段、存在数据字典且 `case.json` 可解析。任一不满足即 `partial`，并写 `status_reason` 说明原因。缺 matplotlib 就不出图并记 `missing_software`；缺 scipy 时 p 值来自正态近似且每个字段带 `p_method`——软件状态不编造。

## 边界（不适用）

只处理表型数据；PDF、Office、图像类材料记为 `unsupported_format` 而不猜测内容；多表数据库取最大表分析、其余列入 `query_results`，不猜连接键；单位换算只认字典声明；不做正态性检验，报告里明说并指向直方图；不填补数据、不做实验设计、不代写论文。

## 示例

`examples/minimal/`：合成的混凝土养护强度表，注入字段别名、`N/A`/`-`/`pending` 缺失、`32700 kPa`、`55 %`、越界温度、精确重复行、主键冲突、非数值文本。`examples/minimal/expected_output.md` 是该夹具的示意输出，标明为示例，不冒充正式案例结果。

## 依赖

Python 3.10+ 标准库（`csv`、`json`、`re`、`sqlite3`、`statistics`、`math`）；可选 `matplotlib`（图形）、`scipy`（精确 p 值尾概率）。无网络、无安装步骤、无作者个人路径。

## 维护

- 版本目录：`科研数据分析/多步骤数据分析 Agent/v1.0.0-探针/`
- 提交记录与出分回填：同目录 `SUBMISSION.md`
- 变更记录：同目录 `CHANGELOG.md`
