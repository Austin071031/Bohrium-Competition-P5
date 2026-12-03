# 多步骤数据分析 Agent（v1.1.0-增益补齐）

第五期（12 月赛）「科研数据分析」赛道「多步骤数据分析 Agent」的增益补齐版本。父版本 `v1.0.0-探针`（attempt 139550，已出分 56）。技能目录名与 `SKILL.md` frontmatter `name` 均为 `multi-step-data-analysis`。挑战 ID：`agent-6aefb2fd`。

它在父版本「一条命令串通五段」的基础上，补齐父版本还没做对的主产物行为：整数编码分组列识别、回归目标识别与回归分析、假设校验（正态性 + 多重比较事后检验）、结构化结论绑定效应量与区间。产出仍是 `/app/output/result.json`（含 `case_id` 与该案例声明的全部 `output_contract` 字段）以及清洗表、原始快照、规则与行数影响台账、统计（含回归）、图形、报告、自检与结构化结论。

## 解决的科研问题

科研人员交给 Agent 的常常是一批原始表格加一句需求。父版本已把导入、清洗、分析、可视化、报告五段串通并留下 `file:line` 证据；但它在三类固定案例形态上还有可证伪缺口：Wine 的整数编码 `class`（1/2/3）被当作数值测量而不做组间比较，Concrete 的预测目标未被识别而不做回归，多组比较缺正态性检验与多重比较校正，`result.json` 缺可机器核对的结构化结论。本版针对这四类缺口一次性补齐。

## 怎么运行

评测环境第一条命令（技能装在 `/skills/weekly-skill`）：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

脚本默认 `--input /input --work /app/work --output /app/output`，不带参数即可。本机用自带示例夹具复跑（夹具是合成示意数据，不是正式案例）：

```bash
python3 scripts/run.py --input examples/minimal --work /tmp/probe-work --output /tmp/probe-out
```

退出码在全部情况下都是 0，包括只能交付 `partial` 的情况；运行不消耗模型请求。

## 输入

- `/input/case.json`：`case_id`、`materials`（角色 → 文件路径）、`output_contract`。
- `/input/task.md`：任务说明，用于查找声明的分组字段、预测目标，并在 `case.json` 缺 `case_id` 时取名。
- 材料文件：`csv`/`tsv`/`json`/SQLite `.db/.sqlite/.sqlite3`/`.sql` 文本转储。

## 输出（写在 `/app/output`）

| 文件 | 内容 |
| --- | --- |
| `result.json` | `case_id`、`status`、`output_contract`、`contract_results`、`conclusion`（结构化结论）、`results`、带 `file:line` 的 `sources`、`uncertainty`、`change_records`、`notes`、`draft_contract_fields` |
| `cleaned_table.csv` | 清洗表，首列 `source_line` 指回原始文件行号 |
| `raw_snapshot.csv` | 未改动的原始文本快照（分隔符类来源） |
| `quality_report.json` | 规则表、逐规则计数、原始快照、运行备注 |
| `change_log.json` | 有序动作清单：哪条规则动了哪一行、原始值保留 |
| `statistics.json` | 描述统计、分组比较（含正态性/方差齐性/事后检验）、回归、相关 |
| `figures/*.png` | 分组均值柱（标 n）、直方图、散点，聚合值一律从清洗表重算 |
| `report.md` | 可直接进组会材料的说明（含回归表与结论段） |
| `verification.json` | 四项交付自检，全部从落盘文件回读 |

## 五段职责

1. **分类**：定位 `case.json` / `task.md`，解析材料并判型，文本按 UTF-8-BOM / UTF-8 / GBK / latin-1 逐级回退并记录用了哪一级。
2. **有界机械修复**：列名对齐字典（`exact`/`alias`/`substring`）；缺失单元格按列分类后保持缺失，不填补；仅在字典声明了换算因子时换算单位；越界值打标但保留；精确重复行删除并保留最早源行号；主键冲突两行都保留并打标。
3. **分析**：描述统计；分组字段依次按字典声明、`task.md` 提及、最低基数非数值列、整数编码分组因子选取并记录依据；先报 Shapiro-Wilk 正态性与 Levene 方差齐性再选检验——两组 Welch t、多组单因素 ANOVA F、>2 组补 Holm 校正的两两事后检验；效应量 Cohen's d、η²；配对完整相关；任务带预测信号时按目标列做简单线性回归（每预测变量）+ 多变量最小二乘模型。
4. **交付核验**：回读 `cleaned_table.csv` 重算每个上报均值；检查图形存在且体积非平凡；检查 `result.json` 可解析且契约字段齐备；检查交付文本无未填写标记词。
5. **契约预填**：把 `output_contract` 的每个键映射到交付产物；找不到对应产物的键写入实测事实并标 `{"draft": true, ...}`。

## 状态判定口径

`status = "success"` 要求：清洗后有行、四项自检全通过、无 draft 契约字段、存在数据字典且 `case.json` 可解析。任一不满足即 `partial`，并写 `status_reason`。缺 matplotlib 就不出图并记 `missing_software`；缺 scipy 时 p 值来自正态近似且每个字段带 `p_method`——软件状态不编造。

## 边界（不适用）

只处理表型数据；PDF、Office、图像类材料记为 `unsupported_format`；多表数据库取最大表分析、其余列入 `query_results`，不猜连接键；单位换算只认字典声明；回归只在任务出现预测信号且目标列可定位时启用，否则只做描述统计、组间比较与相关；不填补数据、不做实验设计、不代写论文。

## 示例

`examples/minimal/`：合成的混凝土养护强度表（父版本同款）。`examples/minimal/expected_output.md` 是该夹具的示意输出，标明为示例，不冒充正式案例结果。四类增益的失败/守成夹具与真实材料（UCI Wine/Iris/Concrete 公开数据）只用于本地校验，不进提交包、不进期次仓库，记录见 `SUBMISSION.md`。

## 依赖

Python 3.10+ 标准库；可选 `matplotlib`（图形）、`scipy`（精确分布检验、Shapiro-Wilk、Levene）、`numpy`（多变量最小二乘）。三者缺失都诚实降级并记录，不编造。无网络、无安装步骤、无作者个人路径。

## 维护

- 版本目录：`科研数据分析/多步骤数据分析 Agent/v1.1.0-增益补齐/`
- 提交记录与出分回填：同目录 `SUBMISSION.md`
- 变更记录：同目录 `CHANGELOG.md`
