# 统计分析与结果解读 Skill（v1.4.0-解释增益）

## 用途与适用边界

把一份「不干净」的科研表格，收成一条可复跑、可审计的确定性统计管线：
**分类 → 有界机械修复 → 分析（假设先行）→ 交付核验 → 契约预填**，输出
`result.json` 与配套产物，每个数字都带方法选择理由、自由度、效应量与 95% 置信区间。

**适用**：表格数据的两组比较、多组比较、配对比较、相关、回归、分类关联与描述统计；
数据可来自 `case.json` 内嵌、CSV/TSV/JSON 或 SQLite；允许缺失值、异常值、重复行、
零方差列与单位不明字段。

**不适用**：实验方案设计、随机化/区组设计、样本量与检验效能估算、论文/摘要/基金写作，
以及任何没有明确研究问题的非表格数据。

## 快速开始（一条命令）

```bash
python3 scripts/reproduce.py --input /input --work /app/work --output /app/output
```

唯一入口；只用 numpy + scipy + pandas + matplotlib，无 statsmodels、无联网、无模型请求。
先落一份 `partial` 的 `result.json`，跑完覆盖为最终版，超时不会空手。

输入：`/input/case.json`（`case_id`、`output_contract`、内嵌 `data` 或
`data_path`/`db_path`）、`/input/task.md`（研究问题与单位）、`/input` 下的数据文件。

输出（`/app/output`）见下节「输出与题面对应」。

## 决策矩阵摘要（完整版见 `references/decision_matrix.md`）

先做假设检查（Shapiro-Wilk 正态性、Levene 方差齐性），再按数据选检验，绝不看 p 值挑方法：

| 设计 | 选择的检验 | 效应量 | 校正 |
| --- | --- | --- | --- |
| 两组，均正态 + 方差齐 | Student t | Cohen's d + Hedges' g（95% CI） | 无 |
| 两组，均正态 + 方差不齐 | Welch t | 同上 | 无 |
| 两组，至少一组非正态 | Mann-Whitney U | rank-biserial r（附 Cohen's d 参考） | 无 |
| 配对两组 | 差值正态→配对 t；否则 Wilcoxon 符号秩 | 差值 Cohen's d + 差值均值 95% CI | 无 |
| ≥3 组，全正态 + 方差齐 | 单因素 ANOVA | η²、ω² | Tukey HSD |
| ≥3 组，否则 | Kruskal-Wallis | ε²（基于秩） | 两两 Mann-Whitney U + Holm-Bonferroni |
| 两个数值变量 | Pearson r（正态）/ Spearman ρ | r + Fisher-z 95% CI | 无 |
| 一个自变量 + 一个目标 | 简单线性回归 | 斜率 95% CI + R² | 每个预测变量各一次 |
| 两个分类变量 | χ² / 小 2×2 Fisher 精确 | Cramér's V | 无 |

每一行对应的函数名与 `result.json` 路径见 `references/decision_matrix.md`。

## 失败模式表（对应现有行为，不改代码）

管线对以下情况**显式识别并处置**，不静默修改、不掩盖。退出码：
`0` = `status=complete`（或「无数据可加载」的 partial 早退）；`2` = `status=partial`（契约核验有缺口）；`1` = `status=failed`（未处理异常）。

| 情形 | 识别 | 处置 | 退出码 |
| --- | --- | --- | --- |
| 样本量不足（相关/回归 n<3；两组各 n<2 无法给 CI） | 各检验入口的样本量检查 | 该统计量返回 `null` + `note`，不硬算；描述统计仍给出 | 0（契约无缺口时） |
| 组内方差为零 / 常数列 | `repair` 检查 `std(ddof=1)==0` 或唯一值 ≤1 | 记入 `cleaning.zero_variance`，排除出需要方差的检验，报告，不伪造 | 0 |
| 缺失比例过高 | `repair` 逐列计数缺失与比例 | 不设阈值中止；逐列计数写入 `cleaning.missing`，分析用 pairwise-complete，**不零填充、不静默删行**；比例与影响写入最终交付 | 0 |
| 统计假设不成立（非正态 / 方差不齐） | `normality` / `homogeneity` | 自动改用非参数或 Welch，理由写入 `rationale` 与 `conclusion.caveats` | 0 |
| 字段单位不明 / 与数值矛盾 | `detect_units` / `build_data_dictionary` | 保留原值不换算，`unit` 为 `null`、`unit_stated=false`，写入 `uncertainty` 与 `needs_human_review` | 0 |
| SQLite 无可用表 | `_read_sqlite` 返回 `None` | 回退到 `/input` 下其它数据文件；全部失败则 `status=partial` + `status_reason` | 0 |
| SQLite 查询/读取失败 | `_read_file` 捕获异常，记录原因 | 不崩溃；记录失败来源，回退其它文件；无数据则 partial | 0 |
| 无任何可加载数据 | `load_dataframe` 返回空 | `status=partial`，`status_reason` 写明，`result.json` 仍落盘 | 0 |
| 契约字段无对应产物 | `verify_contract` | 该字段置 `null` 并写明原因，`status=partial`；**绝不填占位符或编造路径** | 2 |
| 未处理异常 | 顶层 `try/except` | `status=failed` + `status_reason`，尽量落盘并写日志 | 1 |
| 异常值 | `repair` 1.5×IQR 规则 | **标记并保留**，不自动删除；`conclusion.caveats` 提示参数估计对异常值敏感 | 0 |
| 重复记录 | `repair` 精确重复检测 | 删除精确重复行（保留首现），计数与索引写入 `cleaning.duplicates`，样本量修正后再统计 | 0 |

## 依赖与版本

- Python ≥ 3.9；依赖 `numpy`、`scipy`、`pandas`、`matplotlib`（题面预装的
  `scientific-python` 工具集），**无 statsmodels、无联网、零模型请求**。
- 随机性：仅 n>5000 的正态性检验使用 `numpy.random.default_rng(0)` 固定种子子采样；
  其余计算无随机性，重复运行结果一致。
- 依赖版本由平台运行时记录；脚本不伪造版本号，`run.log` 与 `result.json.sources`
  记录本次实际产物与执行状态。

## 如何复算验证

```bash
# 随包示例（示例，非正式案例）
python3 scripts/reproduce.py --input examples --work /tmp/work --output /tmp/output
```

预期退出码 0，且 `examples/README.md` 的「期望输出」表逐项命中
（主检验 Mann-Whitney U、`p=0.004329`、`rank-biserial r=1.0`、
`conclusion.verdict=significant_difference`、`age.unit=μg/mL`、
图名 `biomarker_by_group_boxplot.png`）。两次运行的 `result.json` /
`stats_results.json` / `analysis_report.md` 逐值相同（仅 `change_records` 的时间字段变化）。
完整核对清单与命令见 `examples/README.md`。

## 输出与题面对应

题面「交付要求」的三行，与本包产物逐行对应如下：

| 题面输出要求 | 本包产物 | 说明 |
| --- | --- | --- |
| 分析结果 · 清洗表 | `cleaned_data.csv` | 去重、类型转换后的表；缺失与异常保留并报告 |
| 分析结果 · 统计结果 | `stats_results.json`（`result.json.analysis` 同内容） | 描述统计、检验、效应量、CI、选择理由 |
| 分析结果 · 图表 | `figures/*.png` | 组间箱线图，或相关/回归散点图 |
| 分析结果 · 代码/查询结果 | `scripts/reproduce.py` + `change_records.jsonl` | 唯一入口脚本与每次变更的六要素记录 |
| 质量与复现证据 · 规则表 | `cleaning_report.json` | 缺失/重复/异常/类型转换/零方差，每项带规则 |
| 质量与复现证据 · 日志 | `run.log`、`change_records.jsonl` | 执行状态与变更留痕 |
| 质量与复现证据 · 版本 | `result.json.sources`、`data_provenance`、`CHANGELOG.md` | 产物清单、数据来源与行数、版本沿革 |
| 异常说明 · 缺失 | `cleaning.missing`、`uncertainty` | 逐列计数与比例、pairwise-complete 口径 |
| 异常说明 · 异常值 | `cleaning.outliers`、`conclusion.caveats` | 1.5×IQR 标记并保留，参数估计敏感性提示 |
| 异常说明 · 失败查询 | `status_reason`、`change_records.jsonl` | SQLite/文件读取失败的原因与回退 |
| 异常说明 · 人工确认 | `conclusion.needs_human_review`、`uncertainty` | 单位、异常值、假设不成立等逐条交人工 |

## v1.4.0 相对 v1.1.0 新增（只改文档与 Agent 协议层，计算层逐字节相同）

1. **Final answer protocol**（`SKILL.md`）：agent 跑完脚本后按固定 7 步交付解释，
   只引用 `result.json` / `stats_results.json` 的数字，并附「never」清单；
   frontmatter `description` 写清触发时机与不适用场景。
2. **`references/decision_matrix.md`**：把代码里的检验选择矩阵写成可读、可引用的表，
   每行注明实现函数名。
3. **`references/interpretation_playbook.md`**：四类设计（two_group / multi_group /
   regression / correlation）的结论模板、占位符路径与禁用写法反例。
4. **`examples/README.md`**：补「期望输出 + 一条复算命令 + 逐项核对清单」，标注为示例。
5. **`README.md` / `CHANGELOG.md`**：补适用边界、快速开始、失败模式表、依赖版本、
   复算方法、已知局限与题面输出逐行映射。

`scripts/reproduce.py` 与 `scripts/stat_engine.py` 与 v1.1.0 逐字节相同；v1.2.0 的
多重回归主结果/按效应量换图/按列绑定单位/按行数选 SQLite 表，以及 v1.3.0 的
`descriptive_by_group`，均未并入。

## 已知局限

- 单位识别按**文档作用域**回退：列名未声明单位时，会取 `task.md` 中出现的第一个单位，
  因此可能把同一单位写到一个未声明单位的列上（示例里 `age.unit=μg/mL` 即此既有行为）。
  这一处属于冻结的计算层，本版不修改；最终交付按 `SKILL.md` 的口径应以 `task.md` 的
  列级说明为准，单位存疑时写「单位待确认」并交人工复核。
- 相关与回归在缺失值上采用 pairwise-complete（不做成对删除后重算），不同统计量的
  有效 n 可能不同，各自在 `analysis.tests.*` 里给出 `n`。
- 一次运行只处理一个数据表/一个目标列组，多表关联、时序/混合模型、生存分析不在范围。
- 描述统计不自动判断分布族；分布形态以偏度/峰度与正态性检验呈现，不做分布拟合。
- 图表为固定两张之一（组间箱线图或相关/回归散点图），不做出版级排版。
