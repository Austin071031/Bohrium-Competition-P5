# 多步骤数据分析 Agent（v1.2.0-跨表协议）

第五期（12 月赛）「科研数据分析」赛道「多步骤数据分析 Agent」的跨表协议版本。代码父本是 `v1.1.0-增益补齐`（attempt 140215，已出分 60.6667），不是 `v1.0.0-探针`（attempt 139550，56）。技能目录名与 `SKILL.md` frontmatter `name` 均为 `multi-step-data-analysis`。挑战 ID：`agent-6aefb2fd`。

它在父本「一条命令串通五段」以及父本已落地的四条行为（整数编码分组、预测回归、Shapiro-Wilk + Levene + Holm、结构化 `conclusion`）之上，补齐父本在固定案例形态上仍然做错的主产物行为，并补上父本没有的两类交付：**评测 Agent 的使用协议**与**可复跑的作图/全链脚本**。

## 解决的科研问题

固定案例已从三行占位换成完整表（UCI Concrete 1030、Iris 150、Wine 178）与真实 SQLite 数据库，材料里会出现无表头的 `.data` 快照和拆成两张表的测量/类别。父本在这些形态上还有可证伪缺口：

- 比较任务的结论被「结果」「strength」等回归触发词换成末列回归，组间结论丢失；
- 多表 SQLite 取「最长表」，行数相同时错拿标签表，测量列根本没进表；
- Shapiro 拒绝正态后检验名仍写 ANOVA，没有换成秩检验；
- 分组编码（`class`）被当成测量轴，画进直方图与散点；
- 组间比较目标列被 `[:8]` 裁掉，预测变量被 `[:12]` 裁掉；
- `.data` 快照没有表头就整份读不出；
- 契约里点名统计量的键（`primary_p_value` 等）落成 draft；
- `task.md` 里显式写出的 `SELECT` 从未执行；
- 交付物只有 png，别人无法一键重画图、一键重跑全链；
- `SKILL.md` 的 Limits 还写着 "Normality is not tested"，与代码行为矛盾。

本版逐条修掉，并保持父本已正确的行为不变。

## 怎么运行

评测环境第一条命令（技能装在 `/skills/weekly-skill`）：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

脚本默认 `--input /input --work /app/work --output /app/output`，不带参数即可。本机用自带示例夹具复跑（夹具是合成示意数据，不是正式案例）：

```bash
python3 scripts/run.py --input examples/minimal --work /tmp/msda-work --output /tmp/msda-out
```

退出码在全部情况下都是 0，包括只能交付 `partial` 的情况；运行不消耗模型请求。

## 输入

- `/input/case.json`：`case_id`、`materials`（角色 → 文件路径）、`output_contract`。
- `/input/task.md`：任务说明，用于查找分组字段、预测目标、比较变量，以及显式给出的 `SELECT`。
- 材料文件：`csv`/`tsv`/`.data` 快照/`json`/SQLite `.db/.sqlite/.sqlite3`/`.sql` 文本转储。角色是 data 的 `.txt` 只有在内容能嗅探成列数一致的分隔表时才按表读，字典与任务说明仍走文本路径。

## 输出（写在 `/app/output`）

| 文件 | 内容 |
| --- | --- |
| `result.json` | `case_id`、`status`、`output_contract`、`contract_results`、`conclusion`（结构化结论）、`results`、带 `file:line` 的 `sources`、`uncertainty`、`change_records`、`notes`、`draft_contract_fields` |
| `cleaned_table.csv` | 清洗表，首列 `source_line` 指回原始文件行号 |
| `raw_snapshot.csv` | 未改动的原始文本快照（分隔符类来源） |
| `quality_report.json` | 规则表（含 `rules.join`、`rules.identifier_columns`）、逐规则计数、原始快照、运行备注 |
| `change_log.json` | 有序动作清单：哪条规则动了哪一行、原始值保留 |
| `statistics.json` | 描述统计、分组比较（含正态性/方差齐性/事后检验/秩检验）、回归、相关 |
| `figures/*.png` | 分组均值柱（标 n、样本 SD 误差线）、直方图、散点，聚合值一律从清洗表重算 |
| `plot_script.py` | 自包含重画脚本，只读 `cleaned_table.csv`，重跑产出同名 png |
| `reproduce.sh` | 重跑整条管线，再执行 `plot_script.py` |
| `report.md` | 可直接进组会材料的说明（含回归表与结论段） |
| `verification.json` | 四项交付自检，全部从落盘文件回读 |

## 五段职责

1. **分类**：定位 `case.json` / `task.md`，解析材料并判型，文本按 UTF-8-BOM / UTF-8 / GBK / latin-1 逐级回退并记录。
2. **有界机械修复**：列名对齐字典（`exact`/`alias`/`substring`）；缺失按列分类后保持缺失，不填补；仅在字典声明了换算因子时换算单位；越界值打标但保留；精确重复行删除并保留最早源行号；主键冲突两行都保留并打标。
3. **分析**：描述统计；分组字段依次按字典声明、`task.md` 提及、最低基数非数值列、整数编码分组因子选取；标识列（非空取值个数等于行数）不作分组、测量或图轴。先报 Shapiro-Wilk 与 Levene，再选检验——两组 Welch t、多组 ANOVA F；**每一组都拒绝正态时主检验改为 Mann-Whitney U / Kruskal-Wallis H，参数检验结果留在 `parametric`**；>2 组补 Holm 校正的事后检验；效应量含秩检验版本；做配对完整相关；任务带预测信号时做简单 + 多变量回归。所有测量列都进统计，不再有 8 列/12 列上限。
4. **交付核验**：回读 `cleaned_table.csv` 重算每个上报均值；检查图形存在且体积非平凡；检查 `result.json` 可解析且契约字段齐备；检查交付文本无未填写标记词。
5. **契约预填**：先按产物路径映射，再按统计量名归一化匹配填入**已算出的** `conclusion` / `statistics.json` 值（写 `__mapped_from`），两者都不命中才落 `{"draft": true, ...}`。

## 跨表与数据库

- 多表 SQLite 的测量表按**数值列最多**挑选，行数只在数值列数相同时打破平局。
- 另一张表与测量表有同名列、该列非空值唯一、左连接后行数等于测量表行数时，把测量表还没有的列并进来，并在 `quality_report.json -> rules.join` 记录 `left_table`/`right_table`/`key`/`added_columns`/`rows_in`/`rows_out`。
- 键不唯一或连接会改变行数时不连接，记 `applied: false` / `join_refused` 与原因；单表不写成功 join。
- `task.md` 里显式给出的 `SELECT ... ;` 在只读连接上执行并写进 `query_results`（`statement`/`columns`/`row_count`/`preview`/`source`）；含写/DDL 关键字的语句记 `query_refused`，执行失败记 `query_failed`，都不中断管线。

## 状态判定口径

`status = "success"` 要求：清洗后有行、四项自检全通过、无 draft 契约字段、存在数据字典且 `case.json` 可解析。任一不满足即 `partial`，并写 `status_reason`。缺 matplotlib 就不出图、也不写重画脚本并记 `missing_software`；缺 scipy 时 p 值来自正态近似、`normal` 为 `null` 且不切换秩检验——软件状态不编造。

## 评测 Agent 使用协议

`SKILL.md` 的 `## Final answer protocol (after the pipeline has run)` 一节规定评测 Agent 跑完命令后必须：先读 `result.json` 与 `statistics.json` 再组织回答，数字与图轴从文件抄；按 `conclusion` 结构说 verdict/检验/效应量/区间/待确认项；读 `assumption_checks` 说前提与后果；说明检验组数与是否 Holm 校正；区分显著与重要；`partial` 先交代 `status_reason`；SQLite 来源交代表、行数与是否做了主键对齐。

## 边界（不适用）

只处理表型数据；PDF、Office、图像类材料记为 `unsupported_format`；不做未声明的主键猜测连接；单位换算只认字典声明；回归只在任务出现预测信号且目标列可定位时启用；不填补数据、不做实验设计、不代写论文。

## 示例

`examples/minimal/`：合成的混凝土养护强度表（父本同款，字段与清洗计数不变）。`examples/minimal/expected_output.md` 是该夹具的示意输出，标明为示例，不冒充正式案例结果。本版的失败/守成夹具（Wine 形状、Concrete 预测、两表 SQLite、单表 SQLite、偏态三组、正态两组、字符串物种、10 测量列、无表头 `.data`、统计键契约、含 SELECT 的 SQLite）全部是合成 EXAMPLE，放在开发目录 `checks/fixtures/`，不进提交包、不进期次仓库。

## 依赖

Python 3.10+ 标准库；可选 `matplotlib`（图形与重画脚本）、`scipy`（精确分布检验、Shapiro-Wilk、Levene、秩检验）、`numpy`（多变量最小二乘）。三者缺失都诚实降级并记录，不编造。无网络、无安装步骤、无作者个人路径。

## 维护

- 版本目录：`科研数据分析/多步骤数据分析 Agent/v1.2.0-跨表协议/`
- 提交记录与出分回填：同目录 `SUBMISSION.md`
- 变更记录：同目录 `CHANGELOG.md`
