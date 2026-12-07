# 科研数据可视化 v1.4.0-复刻修复

本目录是玻尔 12 月赛「科研数据分析 / 科研数据可视化」（挑战 ID `challenge-9562cc8d`）的技能包。技能本体为英文 `SKILL.md` 与 `scripts/` 下的两个脚本；本文件、`CHANGELOG.md`、`SUBMISSION.md` 为中文说明。

- **父版本**：`v1.0.0-探针`（attempt 139268，终分 74.6667）。
- **本版本方向**：先按题面公开的三个真实案例（UCI Concrete 1030 / Iris 150 bezdek 变体 / Wine 178）在本地复刻，再用父本盲测出缺陷表；**计算层（选图、聚合、渲染几何）与父本逐字节一致**，全部新价值放在「可独立复算的核验产物、逐项完整的图注、可移植的复跑与 agent 交付协议」上。
- v1.1.0、v1.2.0、v1.3.0 的行为一律未进入本版本，详见 `SUBMISSION.md` 的禁用集核对。

## 这道题要解决的科研问题

科研数据可视化不是「画张图」，而是从原始数据表到可投稿图件的一条链条：先确认数据口径（缺失、异常、重复记录如何处理），再判断能否安全编码，然后选图表类型、决定编码通道（位置、长度、颜色、形状、分面）、补标注与图注，最后按期刊要求导出。题面列出的典型失败是：图型与数据结构不匹配、坐标轴处理不当、编码不可读、标注缺失、导出不可用、过程不可复核。

本技能用一条确定性 Python 管线覆盖这六个环节：**分类 → 有界机械准备 → 绘图 → 交付核验（含逐元素重算清单）→ 契约预填**。

## 怎么运行

技能安装目录为 `/skills/weekly-skill`，提交落点为 `/app/submission/SKILL.md`。评测环境里的第一条命令是：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

无参数时脚本自动读取 `/input/case.json` 与 `/input/task.md`，在 `/app/work` 下工作，产物写入 `/app/output`。本机用自带示例夹具复跑：

```bash
python3 scripts/run.py --input examples/minimal     --work /tmp/viz-work     --output /tmp/viz-out-minimal
python3 scripts/run.py --input examples/sqlite_case --work /tmp/viz-work-sql --output /tmp/viz-out-sql
```

退出码 0 表示 `result.json` 已写出；`status` 字段才是完成度判定。期望产物见 `examples/expected/`。

**独立复核（不信任管线自述）**：

```bash
python3 scripts/verify_manifest.py --input examples/minimal --output /tmp/viz-out-minimal
cd /tmp/viz-out-minimal && python3 plot_script.py   # 重画的图与管线产物逐字节一致
```

## 输入

- `/input/case.json`：`case_id`、材料角色（数据表、数据字典、工作单）与 `output_contract` 字段清单。
- `/input/task.md`：任务说明。管线从中提取分析目的（趋势/分布/相关/比较/构成）与显式点名的字段。
- 数据材料：CSV/TSV（自动探测 BOM、编码与分隔符，含 UTF-16 BOM）、SQLite 二进制库或 SQL 文本导出（题面固定案例给的是 UCI Concrete/Iris/Wine 的真实库）。

## 输出（均在 `/app/output`）

| 文件 | 内容 |
| --- | --- |
| `result.json` | `case_id`、诚实 `status`、契约全部字段预填、图件与代码定位、逐系列统计、异常与不确定性清单、改动记录 |
| `figures/figure_01.png` | 300 dpi 位图 |
| `figures/figure_01.pdf` | 矢量，`pdf.fonttype=42`，字体以 TrueType 嵌入 |
| `figures/figure_01.svg` | 矢量，文字保留为可编辑文本 |
| `plot_script.py` | 内嵌本次聚合数值、可独立重跑出图的绘图代码；重画的图与管线产物**逐字节一致** |
| `reproduce.sh` | 可移植的一条命令重跑全链条（不再内嵌构建机绝对路径） |
| `figure_caption.md` | 可脱离正文独立读懂的图注，并逐项回答题面点名的九个图件要素（未使用的写明原因） |
| `data_summary.csv` | 逐列描述统计 |
| `data_table_clean.csv` | 去重后的表，首列 `source_line` 回指源文件行号 |
| `quality_checks.json` | 图上元素与源数据的一致性校验，逐项带 `file:line` |
| `element_manifest.json` | **本版新增**：每个图上元素 → 源表 `file:line` → 重算公式 → 结果 → 实际交给渲染器的值，附输入表 SHA-256、运行环境与清洗规则 |
| `run_log.jsonl` | 机器可读步骤日志 |

### `element_manifest.json` 为什么不是自述

`verify_manifest.py` 自带 CSV/SQLite 读取器和数值解析器（不 import `run.py`），按清单记录的清洗规则从**源表**重算每个元素。直方图分箱边界与计数、箱线图四分位与须，还会与真正作图的实现本身对照（`numpy.histogram`、`matplotlib.cbook.boxplot_stats`）。任一重算值与画出的值不一致，都会计入 `totals.mismatches`、写入 `exceptions` 的 `element_manifest_mismatch`，并把 `status` 降为 `partial`。

## 关键方法

- **图型选择**按「数据结构 + 分析目的」，自上而下首个匹配生效；完整规则表（含每种被排除图型的理由与实现分支）见 `references/chart_selection_matrix.md`。饼图对无序多分类一律排除。
- **编码**：Okabe–Ito 色盲安全调色板；折线与散点额外用线型与标记区分，保证灰度打印可辨；柱/箱/直方图/堆叠柱只用位置与色相，图注如实写明没有线型通道。
- **标注**：轴标目取数据字典的语义标签与单位；字典没给单位时保留源列名原文，不编造单位。柱图误差线明确写为样本标准差（SD）；不宣称任何显著性；不上图写 `n=`，样本量放在图注与清单里。
- **中文字形**：按实际待绘文本的字形覆盖率在可用 CJK 字体中挑选，并把选中的字体写进 `plot_script.py`，避免方框乱码且保证复现。
- **导出**：PNG 300 dpi + PDF（TrueType 嵌入）+ SVG（文字保留），画布 6.5 × 4.0 in。

## 题面输出要求逐行映射

题面「Skill 运行后的输出要求」三行，以及「评分维度概要 → 实际效果」列出的图表要素，对应关系如下。

| 题面要求 | 落点 | 可核验方式 |
| --- | --- | --- |
| 分析结果：清洗表、统计结果、图表、代码，且与数据字典、规则和任务一致 | `data_table_clean.csv`、`data_summary.csv`、`figures/figure_01.*`、`plot_script.py` | `result.json` → `analysis.chart_selection`；`quality_checks.json` |
| 质量与复现证据：原始快照、规则表、日志、代码和版本；他人可复算 | `element_manifest.json`（输入 SHA-256 + 清洗规则 + 逐元素重算）、`run_log.jsonl`、`reproduce.sh`、`verify_manifest.py` | `verify_manifest.py` 退出码 0；`plot_script.py` 重画的图与产物逐字节一致 |
| 异常说明：缺失、异常、失败查询、无法解释与人工确认，不静默修改或掩盖 | `result.json` → `exceptions`、`uncertainty` | 逐条带 `file:line`；样本量不足、重算不一致都会显式降级为 `partial` |
| 图表要素：坐标轴标目与刻度、单位、图例、误差线与显著性标记、色标范围、图注、面板编号、比例尺、导出格式与分辨率 | `figure_caption.md` 的「Figure elements named by the task statement」小节逐项一行 | 对照图面逐项读；未使用的要素写明原因 |

## 失败模式表

| 情形 | 退出码 | `status` | 处理 |
| --- | --- | --- | --- |
| 正常 CSV/TSV/SQLite 输入 | 0 | `success` | 出图 + 全产物 |
| 输入目录没有任何可读数据表 | 0 | `partial` | `input_missing` / 无表格；不画无源之图 |
| 纯文本（无表格结构的散文） | 0 | `partial` | `no_plottable_structure`；`result.json` 仍写出 |
| 单行表 / 只有一个观测进入图 | 0 | `partial` | `insufficient_observations`；一点都不成趋势，不冒称 `success` |
| 表存在但无可绘结构（全分类列等） | 0 | `partial` | `no_plottable_structure` |
| 某重算元素与画出值不一致 | 0 | `partial` | `element_manifest_mismatch`，并计入 `totals.mismatches` |
| matplotlib 缺失 | 0 | `partial` | 统计、图注、代码照常产出，`exceptions` 记导入错误，不伪造图件 |
| 数据文件不可读 / 列缺失 | 0 | `partial` | 记录确切路径与原因 |
| SQLite 查询失败 | 0 | `partial` | 失败的 SQL 与错误记入 `exceptions` |
| 类别基数 > 12 的颜色编码、某列缺失 > 80% | 0 | 继续（可 `success`） | 作为可读性异常显式记录并给出建议，其余可用部分继续出图 |
| UTF-16 表（带 BOM） | 0 | `success` | 依 BOM 正确解码；父本在此情形会降级为 `partial` 且不出图 |
| 分号 / 竖线分隔、UTF-8 BOM、GBK | 0 | 按内容 | 自动探测 |

## 依赖与版本

| 项 | 值 |
| --- | --- |
| Python | 3.10+（开发与验证于 3.12.2） |
| 运行必需 | 标准库（`csv`、`sqlite3`、`statistics`、`re`、`argparse`、`hashlib`、`platform`） |
| 可选 | `matplotlib`（缺失则 `partial`）；`numpy` 随 matplotlib 安装，用于清单里的渲染器交叉核对 |
| 网络 | 不需要。管线不发起模型请求、不联网。 |
| 参考运行环境 | matplotlib 3.9.2 / numpy 1.26.4 / macOS-26.5.1-arm64 |

## 适用边界与不适用情况

- 适用：案例给出可读的数据表（CSV/TSV/SQLite/SQL），任务是选图、成图、标注与发表级导出。
- 不适用：需要实验设计、统计方法创新、论文写作或图像后期美化的任务；材料中没有可读表时给出诚实 `partial`，不画无源之图。
- 已知限制：**单位说明中的数值解析只接受「前导可选符号 + 数字 + 可选小数」，因此 UCI 原始 `wine.data` 里 `.28` 这类裸前导小数点会被判为非数值并记为转换失败**。这是父本既有行为，本版为保持选图回归一致而未改动；`element_manifest.json` 的 `cleaning_rule.numeric_parser` 如实记录该规则，`exceptions` 如实记录受影响的单元格数。同样未改的还有：整数类别列按整数处理（不改成分组轴）、不做分面、不做显著性检验、不对数变换轴。

## 维护信息

- 版本：`v1.4.0-复刻修复`；父本 `v1.0.0-探针`。
- 变更记录：`CHANGELOG.md`；本次提交与禁用集核对：`SUBMISSION.md`。
- 规则索引：`references/chart_selection_matrix.md`（选图规则）、`references/annotation_export_checklist.md`（标注/核验/导出清单）。
- 期望产物与复算清单：`examples/expected/`。
