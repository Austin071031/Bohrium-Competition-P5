# v1.2.0-使用与创新 提交记录

| 项目 | 内容 |
| --- | --- |
| 挑战 ID | challenge-c0e1e220 |
| 父版本 | v1.1.0-增益补齐（attempt 140123，已出分 65，harbor_errors=0，outcome=partial） |
| 本版本 | v1.2.0-使用与创新 |
| Attempt ID | 140739 |
| 状态 | 已出分（status=scored，harbor_status=scored，scoreIsFinal=true，state=final，harbor_errors=0，outcome=partial） |
| 得分 | 57.33（低于父本 65，本版不作为后续父本） |
| 查询命令 | `playground status --attempt-id 140739 --json` |
| 查询时间 | 2026-12-07 23:27（北京时间） |
| 方向 | 列级单位绑定、多预测变量多重回归主结果、跨结局家族 Holm 与图选择、SQLite 按行数选表 |

## 父本与保留行为

父本是 v1.1.0（140123，65），不是 v1.0.0。v1.1.0 相对 v1.0.0 的四条行为全部保留、
未删：① 低基数整数编码列（Wine `class`=1/2/3）判为分组因子；② `predict/预测/
regression/回归` 在分组判断之前返回，目标列按显式字段→列名语义→末列数值的顺序找；
③ 契约字段先按计算值名匹配；④ `conclusion` 结构（verdict/primary_test/p_value/
effect_size/ci95/practical_significance/caveats/needs_human_review）不拆。组间检验
选择矩阵（Shapiro-Wilk、Levene、Student t、Welch t、Mann-Whitney U、ANOVA+Tukey、
Kruskal-Wallis+Holm 事后）、α=0.05、缺失不填 0 不静默删行、异常值 1.5×IQR 只打标、
精确重复保留首行、退出码（完成 0 / 契约缺口 2 / 未捕获异常 1）均不改变。Wine 与 Iris
上每列的检验名与 v1.1.0 相同（本地 Wine 形状夹具逐列核对）。

## 本份新增（每条都改变主产物 `result.json` 字段）

1. **列级单位绑定**：`data_dictionary.<列>.unit` 只在列名自带单位或「同一句同时出现
   列名与单位」时写入；对不上的数值列 `unit=null`、`unit_stated=false`，写入
   `conclusion.needs_human_review` 与 `uncertainty`（原因 `unit_unbound`）。
2. **多重回归主结果**：`task_type=regression` 且预测变量 ≥2 时新增
   `analysis.tests["multiple_regression"]`，`conclusion.primary_test=multiple linear
   regression`、`conclusion.p_value`=整体 F 的 p、`conclusion.effect_size.name=
   adjusted_r_squared`；简单回归保留并标 `role: unadjusted_association`。
3. **家族 Holm 与图选择**：≥2 测量列跨列 Holm（`p_value_holm_family`/
   `survives_family_holm`，不覆盖 p 值）；Kruskal 事后比较 `p_value_raw` 写校正前
   Mann-Whitney p；`result.json` 新增 `chart_choice`（boxplot/residual_plot/
   scatter_with_fit + not_this），图只画选中的列。
4. **SQLite 按行数选表**：选非 `sqlite_%` 表中行数最多的一张（行数相同按表名升序），
   选中表名写入 `data_provenance`，未选表写入 `sqlite_tables_skipped`。

相关与简单回归同时改为按行成对删除非有限值再计算，`n_dropped_pairwise` 写入该条检验
（完整数据为 0，单预测变量的 r/斜率/p 因此不变）。

增益可验证性（5 分）与创新证据（5 分）由平台对固定案例做加载/不加载对照，本技能不写
自述对照表、不写「高于基础 Agent」、不在 `result.json` 里写分数。

## 新进的四条检查（每条四行 + 使用者少做的一步）

### 检查 1：字段单位只在有列级证据时绑定（质量增益 / 结果完整性）

1. 输入槽：`/input/case.json` 与 `/input/task.md`。失败夹具用 `examples/`（biomarker
   那一句有 μg/mL，age 那一句没有）。
2. 输出槽：`result.json` 的 `data_dictionary.age.unit` 与 `conclusion.needs_human_review`。
3. 失败夹具：`examples/`。父版本把 age 的 unit 写成 μg/mL（把 biomarker 的单位抄到
   age），检查退出码 1；本版 age 的 unit 为 `null`、`needs_human_review` 点名 age、
   biomarker 的 unit 仍是 μg/mL，退出码 0。
4. 守成夹具：列名 `dose_mg`、任务正文不提单位。父版本因 `\b` 词边界不识别下划线后缀
   给 null；本版将列名单位匹配改为下划线感知，`dose_mg` 的 unit 为 `mg`（严格增强，
   不影响 examples 的 biomarker/age 与三个固定案例），退出码 0。
   - 使用者少做的一步：不用再把任务里顺带提到的单位从每一列上擦掉。

### 检查 2：多预测变量主结果改为一个多重线性回归（任务完成度 / 结果正确性）

1. 输入槽：`/input/task.md` 含「预测」，表有 3 个数值预测列和 1 个目标列（EXAMPLE）。
2. 输出槽：`result.json` 的 `conclusion.primary_test`、`conclusion.p_value`、
   `conclusion.effect_size.name`。
3. 失败夹具：3 预测变量。父版本 `primary_test` 是第一条简单回归的检验名（simple
   linear regression）、效应量不是调整 R²，检查退出码 1；本版 `primary_test` 为
   `multiple linear regression`、`effect_size.name` 为 `adjusted_r_squared`、整体 F 的
   p 与父版本第一条简单回归的 p 不相等，退出码 0。
4. 守成夹具：只有 `x`/`y` 两列、任务写「用 x 预测 y」。父版本与本版都没有
   `multiple_regression`，`r_squared`、斜率、p 相同，退出码均为 0。
   - 使用者少做的一步：不用再把多条简单回归手加成一个预测模型。

### 检查 3：多个结局家族 Holm、图跟主效应、事后比较留原始 p（结果完整性 / 图表选择）

1. 输入槽：三组、两个测量列（第一列各组相同、第二列组间分离且非正态 → Kruskal），
   EXAMPLE。
2. 输出槽：第二列的 `survives_family_holm`、第一列的 `survives_family_holm`、
   `chart_choice.measure`、事后比较的 `p_value_raw`。
3. 失败夹具：父版本没有 `survives_family_holm`、`chart_choice` 不存在、图是第一列、
   `p_value_raw` 为 null，检查退出码 1；本版第一列为 false、第二列为 true、
   `chart_choice.measure` 是第二列、`p_value_raw` 是有限数、`p_value_holm` 与父版本
   相同，退出码 0。
4. 守成夹具：`examples/` 的 biomarker。父版本与本版 biomarker 的 `p_value`、检验名、
   效应量相同；`p_value_holm_family` 新出现（等于原 p），不改写 `p_value`，退出码均为 0。
   - 使用者少做的一步：不用再从十几列检验里手挑一张图，也不用再从日志里翻校正前的 p 值。

### 检查 4：SQLite 读行数最多的表（数据库字段 / 结果正确性）

1. 输入槽：一个 SQLite 文件，表 `iris_codes` 3 行 2 列、表 `observations` 150 行且含
   分组列和数值列（EXAMPLE）。
2. 输出槽：`result.json` 的 `data_provenance` 里实际读入的行数，以及
   `analysis.plan.task_type`。
3. 失败夹具：父版本读入 3 行（名字匹配优先压过行数），检查退出码 1；本版读入 150 行
   并跑出组间检验（`multi_group`），`data_provenance` 记录表名 `observations`、
   `sqlite_tables_skipped=["iris_codes"]`，退出码 0。
4. 守成夹具：只有一张表 `wine`、6 行。父版本与本版读入的行列数相同（6×3），退出码
   均为 0。
   - 使用者少做的一步：不用再打开数据库看哪张表才是测量表。

## 检查前后退出码（本地校验脚本 `dev-v12-stat/checks/check.py`）

| 检查 | 失败夹具·父版本 | 失败夹具·本版 | 守成夹具·父版本 | 守成夹具·本版 |
| --- | --- | --- | --- | --- |
| 1 列级单位 | 1 | 0 | 0 | 0 |
| 2 多重回归主结果 | 1 | 0 | 0 | 0 |
| 3 家族 Holm + 图 | 1 | 0 | 0 | 0 |
| 4 SQLite 按行数选表 | 1 | 0 | 0 | 0 |

补充：缺失错位 EXAMPLE（x=[10,None,30]、y=[10,20,30]）本版 `n=2` 且
`n_dropped_pairwise=1`；Wine 形状整数 `class`(1/2/3)+4 数值列本版与父版本每列检验名
相同（v1:v3:v4=one-way ANOVA、v2=Kruskal-Wallis）。

## examples 守成

`examples/` 上父版本与本版各跑一次，退出码均为 0；`analysis.tests.biomarker` 的
`test`（Mann-Whitney U）、`p_value`（0.004329）、效应量（rank_biserial_r=1.0）、
`conclusion.verdict`（significant_difference）两份逐值相同。本版
`data_dictionary.age.unit` 为 null（父版本为 μg/mL）。

## 未使用的公开表

Yeh 1998 的 Concrete Compressive Strength 公开表本机不可读（工作区无此文件），本次
未用它做额外对照；多预测变量行为用同结构 EXAMPLE 夹具（3 预测列 + 1 目标列，标明
EXAMPLE，不进包、不进期次仓库）验证。这不是平台的 3 个隐藏案例，本地通过不等于平台
分数。

## 出分卡

- 评分点原文和分值：题面分值表（实际效果 40、使用增益 25、创新增益 15、可靠体验 10、
  生态贡献 10），本版不做增益自述表、不写分数。
- 检查前后退出码：见上表。
- 包自检：`outputs/` 根有且只有 1 份 SKILL.md（frontmatter name 仍是
  `statistical-analysis-interpretation`）；无 PLACEHOLDER / `independent_characterization_pending`；
  无 `__pycache__`/`*.pyc`；无符号链接；全部 UTF-8；JSON 可解析；py_compile 通过；
  无 GITHUB_URL.txt；运行时 png 不进包。
- 父版本 attempt：140123（65）。
- 领取 GitHub 附加分：否（仓库保持私有）。

<!-- platform-verbatim attempt=140739 -->
status: scored
score: 57.3333
outcome: partial
non_scored_subtype: null
resultsJson: {"harbor_errors": 0, "harbor_reward": 0.57333333, "harbor_score": 57.333332999999996, "harbor_status": "scored", "score_percent": 57.333333, "scored_by": "playground-worker/harbor-lbg", "trace_score": null, "trace_score_engine": null}
scoringState: {"actionNeeded": false, "displayScore": 57.3333, "overrideInEffect": false, "provisionalScore": null, "scoreIsFinal": true, "scoreMax": 100, "state": "final", "workerStatus": null, "zeroEvidence": {}, "zeroReason": null}
zeroReason: null
scoringDetails.summary: Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.
scoringDetails: {"gradable": true, "harbor_reward": 0.57333333, "playground_score": 57.333333, "source": "harbor_worker", "summary": "Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.", "total_score": 57.333333, "trace_factor": 1}
execStatus: completed
countsTowardQuota: false
execLog: （空，平台未返回执行日志文本）
harness: dsh
modelTag: SciMaster
createdAt: 2026-12-04T11:44:14+08:00（北京时间）
updatedAt: 2026-12-04T12:35:04+08:00（北京时间）
<!-- platform-verbatim-end attempt=140739 -->
