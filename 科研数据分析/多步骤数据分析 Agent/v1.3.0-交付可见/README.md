# 多步骤数据分析 Agent（v1.3.0-交付可见）

第五期（12 月赛）「科研数据分析」赛道「多步骤数据分析 Agent」的交付可见性版本。代码父本 `v1.1.0-增益补齐`（attempt 140215，已出分 60.6667，本题最高终分）。技能目录名与 `SKILL.md` frontmatter `name` 均为 `multi-step-data-analysis`。挑战 ID：`agent-6aefb2fd`。

父本已经把导入、清洗、分析、可视化、报告五段串通并留下 `file:line` 证据，但在题面点名的三个正式案例上，它是**裸数据快照、没有数据字典材料**。父本遇到这种输入会自报 `partial`、字段映射表整列 `None / unmapped`、清洗台账行空白、没有可交给评审的成品正文——读交付物的人第一眼看到的是四个自我否定信号，而不是一份完整交付。

本版只改这条「无字典」真实路径上的**可见交付面**：字典改为从数据本身推断（映射不再有空值），状态口径改为按「交付物是否齐全」判定，题面点名的七个检查点做成可逐条核对的表，管线自己写出 `answer.md` 作为最终回答正文，清洗台账永远打印全部计数器（含 0）；另回取父本两处在交付物表面可见的修复（比较任务的结论不再被回归触发词换掉、组间比较覆盖全部测量列）。

## 解决的科研问题

科研人员交给 Agent 的常常是一批原始表格加一句需求，而表格旁边往往没有数据字典。父本在这种输入上把「没有字典」当成降级理由，于是每个无字典案例都必然 `partial`，字段映射表每一行都是 `None / unmapped`，清洗台账渲染成空行——读的人会以为没做映射、没做清洗。真实情况是：列名和取值本身就足以推断 `kind`、`role`、`unit` 与观测范围，缺的只是把这份推断写出来。

本版把「有没有字典」从**状态判据**里拿掉，改为**交付完整性的判据**：字典由材料提供或由数据推断，两者都是合法基准；推断带来的不确定写进 `uncertainty` 与限制段，不写进 `status`。同时把题面点名的七个检查点（缺失值、异常值、重复记录、统计假设、图表选择、代码运行、数据库字段）做成七条带 `evidence` 的表，并把结论、清洗台账、结果数字组织成一份管线自己写出的 `answer.md`。

## 怎么运行

评测环境第一条命令（技能装在 `/skills/weekly-skill`）：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

脚本默认 `--input /input --work /app/work --output /app/output`，不带参数即可。本机用自带示例夹具复跑（夹具是合成示意数据，不是正式案例）：

```bash
python3 scripts/run.py --input examples/minimal --work /tmp/probe-work --output /tmp/probe-out
```

退出码在全部情况下都是 0，包括只能交付 `partial` 的情况；运行不消耗模型请求。跑完后把 `answer.md` 作为最终回答正文交出。

## 输入

- `/input/case.json`：`case_id`、`materials`（角色 → 文件路径）、`output_contract`。
- `/input/task.md`：任务说明，用于查找声明的分组字段、判断是比较还是预测，并在 `case.json` 缺 `case_id` 时取名。
- 材料文件：`csv`/`tsv`/`json`/SQLite `.db/.sqlite/.sqlite3`/`.sql` 文本转储。
- 数据字典（可选）：案例给就用（`exact`/`alias`/`substring`，与父本一致）；**不给就按数据推断**：逐列写 `kind`（numeric/integer/categorical/datetime/text）、`role`（id/group/measure/target）、`unit`（仅当列名或取值带单位记号）、观测 `min`/`max` 与出现过的缺失哨兵。

## 输出（写在 `/app/output`）

| 文件 | 内容 |
| --- | --- |
| `result.json` | `case_id`、`status`（`status_reason` 只在 `partial` 时出现）、`output_contract`、`contract_results`、`checkpoints`（七条）、`conclusion` 与 `conclusion_basis`、`results`（含 `data_dictionary`、`field_mapping`）、带 `file:line` 的 `sources`、`uncertainty`、`change_records`、`notes`、`draft_contract_fields` |
| `cleaned_table.csv` | 清洗表，首列 `source_line` 指回原始文件行号 |
| `raw_snapshot.csv` | 未改动的原始文本快照（分隔符类来源） |
| `quality_report.json` | 规则表、逐规则计数、`dictionary_source`、`data_dictionary`、原始快照、运行备注 |
| `change_log.json` | 有序动作清单：哪条规则动了哪一行、原始值保留 |
| `statistics.json` | 描述统计、分组比较（含正态性/方差齐性/事后检验）、回归、相关 |
| `figures/*.png` | 分组均值柱（标 n）、直方图、散点，聚合值一律从清洗表重算 |
| `report.md` | 可直接进组会材料的说明；清洗计数行永远列出全部计数器（含 0） |
| `answer.md` | **管线写出的最终回答正文**：九个固定段，每个数字与 `result.json` 同源 |
| `verification.json` | 五项交付自检，全部从落盘文件回读 |

## 七条检查点（题面点名）

`result.json -> checkpoints` 逐条回答题面点名的检查点：`missing_values`、`outliers`、`duplicates`、`statistical_assumptions`、`chart_selection`、`code_execution`、`database_fields`。每条写 `status`（`performed` / `not_applicable` / `not_available`）、`evidence`（具体 `file:field` 或 `file:line`）与 `detail`；没做的检查写原因，不写成 `performed`。`answer.md` 里是同一张表。

## 状态判定口径

`status = "success"` 要求：清洗后有行、`verification.json` 五项自检全过、无 draft 契约字段、`case.json` 可解析且声明了 `output_contract`。字典由材料提供或由数据推断，**两者都是合法基准**。

`status = "partial"` 只留给真正的缺口：读不到表、编码不可恢复、`case.json` 不可解析导致契约未知、未声明 `output_contract`、清洗后零行、或某个声明的契约字段没有确定性产物只能落 draft。`status_reason` 只在这些情况出现，并指名缺什么；不再出现 `no data dictionary was found` 这类把假设当缺口的表述。

缺 matplotlib 就不出图并记 `missing_software`；缺 scipy 时 p 值来自正态近似且每个字段带 `p_method`——软件状态不编造。

## 边界（不适用）

只处理表型数据；PDF、Office、图像类材料记为 `unsupported_format`；多表数据库取最大表分析、其余列入 `query_results`，不猜连接键；单位换算只认字典声明；推断字典的 `unit` 与 `role` 需要人工确认；不填补数据、不做实验设计、不代写论文。已知边界：只有已声明为 `csv`/`tsv`/`json`/`db`/`sqlite`/`.sql` 的素材才会被当表读取，扩展名未知的裸快照（例如无表头的 `.data`）会被记为 `unsupported_format`，本版按父本口径未改（该路径仍交付九段 `answer.md` 与七条 `checkpoints`，只是 `status=partial` 并写明原因）。

## 示例

`examples/minimal/`：合成的混凝土养护强度表（父本同款，带字典）。`examples/minimal/expected_output.md` 是该夹具**本次真实运行**的示意输出，标明为示例，不冒充正式案例结果。七条改动各自的失败与守成夹具只在仓库外的开发目录里，不进提交包、不进期次仓库，记录见 `SUBMISSION.md`。

## 依赖

Python 3.10+ 标准库；可选 `matplotlib`（图形）、`scipy`（精确分布检验、Shapiro-Wilk、Levene）、`numpy`（多变量最小二乘）。三者缺失都诚实降级并记录，不编造。无网络、无安装步骤、无作者个人路径。

## 维护

- 版本目录：`科研数据分析/多步骤数据分析 Agent/v1.3.0-交付可见/`
- 提交记录与出分回填：同目录 `SUBMISSION.md`
- 变更记录：同目录 `CHANGELOG.md`
