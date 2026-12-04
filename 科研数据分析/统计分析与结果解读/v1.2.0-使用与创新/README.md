# 统计分析与结果解读 Skill（v1.2.0-使用与创新）

## 解决的科研问题

科研人员拿到的往往不是干净的表，而是实验测量记录、临床随访表、组学结果表、
问卷导出或数据库查询结果。要回答的问题具体：两组之间有没有差异、差异多大、
结论多确定、能不能写进报告。现成脚本几分钟就能算出一串数字，问题在数字之外——
缺失值被当成 0、整行删除不说删了多少、异常值直接进均值、重复记录让样本量凭空
变大、三组数据塞进两样本 t 检验、正态性与方差齐性从不检验、报告只有 p 没有
效应量和置信区间、多重比较不校正。本 Skill 把「清洗 → 统计 → 检验 → 效应量与
置信区间 → 结果解读」收成一条可复跑、可审计的确定性管线，每个数字都带方法选择
理由、自由度和证据出处，缺什么就诚实说缺什么。

## 怎么运行

```bash
python3 scripts/reproduce.py --input /input --work /app/work --output /app/output
```

一条命令跑完五段职责：分类 → 有界机械修复 → 分析 → 交付核验 → 契约预填。
先在 `/app/output` 落一份 `partial` 的 `result.json`，跑完再覆盖为最终版，
超时也不会空手。

**硬规定**：先跑上面这条命令，回答里的每一个统计数字都从 `/app/output/result.json`
抄，不要在模型里重算 p 值或效应量。脚本失败时交已经落盘的 `result.json`，
不要用口头数字替换它。

## 输入

`/input/case.json`（`case_id`、`output_contract`、内嵌数据或 `data_path`/`db_path`）、
`/input/task.md`（研究问题与单位）、以及 `/input` 下的 CSV/JSON/SQLite 数据文件。

## 输出

`/app/output/result.json`（含 `case_id`、契约全部字段、`status`、`conclusion`、
`chart_choice`、`data_dictionary`、`data_provenance`、`sqlite_tables_skipped`、
`sources`、`uncertainty`、`change_records`），以及 `cleaned_data.csv`、
`cleaning_report.json`、`stats_results.json`、`analysis_report.md`、
`figures/*.png`、`run.log`、`change_records.jsonl`。

## v1.1.0 已落地的四条行为（本版原样保留）

1. **整数编码分组识别**：低基数整数列（如 `class`=1/2/3）与名字含 group/
   class/species/label/category 的列被识别为分组因子，不再漏跑组间比较。
2. **预测目标识别**：`预测/回归/predict` 信号下自动定位目标列（显式字段 → 列名
   语义 → 末列约定），并对每个预测变量跑简单线性回归。
3. **契约字段填计算值**：`output_contract` 里 p_value、effect_size、ci95、
   r_squared、conclusion 等统计字段直接填实测值，不再一律 `null`。
4. **结构化结论**：`result.json.conclusion` 把 p 值、效应量、置信区间绑定到一个
   明确结论，区分统计显著与实际意义，并列出需要人工确认的环节。

组间检验选择矩阵（Shapiro-Wilk + Levene → Student t / Welch t / Mann-Whitney U /
ANOVA + Tukey / Kruskal-Wallis + Holm 事后）、α=0.05、缺失不填 0 不静默删行、
异常值 1.5×IQR 只打标、精确重复保留首行、契约字段先按计算值名匹配、退出码
(0/2/1) 均不改变。

## v1.2.0 相对 v1.1.0 新增

1. **字段单位只在有列级证据时绑定**：单位只来自列名本身（如 `dose_mg`→`mg`）
   或「同一句同时出现列名与单位」；对不上的数值列 `unit=null` 且 `unit_stated=false`，
   写入 `conclusion.needs_human_review` 与 `uncertainty`（原因 `unit_unbound`），
   不再把别的列的单位抄过去，也不换算数值。
2. **多预测变量主结果改为一个多重线性回归**：`task_type=regression` 且预测变量
   ≥2 时，用 numpy 最小二乘（含截距）给出系数/标准误/95% t 区间、R²/调整 R²、
   整体 F 与 p，残差做一次 Shapiro-Wilk 只写入 `residual_normality` 与 caveats。
   主检验优先返回 `multiple_regression`，`conclusion.effect_size` 用
   `adjusted_r_squared`；简单回归全部保留并标 `role: unadjusted_association`。
   设计矩阵奇异或 `lstsq` 失败时不抛异常，主检验退回简单回归。
3. **多个结局做家族 Holm、图跟着主效应、事后比较留原始 p**：≥2 个测量列时跨列
   Holm 校正（`p_value_holm_family` / `survives_family_holm`，不覆盖原 p、不改
   significant、不改顺序）；Kruskal 事后比较把原先恒为 null 的 `p_value_raw`
   写成校正前 Mann-Whitney p。`result.json` 新增 `chart_choice`（组间 boxplot、
   多重回归 residual_plot、单预测变量 scatter_with_fit，并写明 `not_this`）。
4. **SQLite 按行数选表**：列出非 `sqlite_%` 表及各表行数，选行数最多的表（行数
   相同按表名升序），选中的表名写入 `data_provenance`，没选的写入
   `sqlite_tables_skipped`。3 行的 `iris_codes` 不再压过 150 行的测量表。

相关与简单回归改为**按行成对删除非有限值**再计算，`n_dropped_pairwise` 写入该条
检验（完整数据上为 0，单预测变量的 r/斜率/p 因此不变）。

## 相对手工完成，使用者少做的一步

使用者不再需要自己判断用哪个检验、哪一列是分组或目标、效应量口径对不对、要不要
做多重比较校正，也不再需要把 p 值与效应量手动改写成结论，不再需要从十几列检验里
手挑一张图或从日志里翻校正前的 p 值，不再需要打开数据库看哪张表才是测量表，也不
需要把任务里顺带提到的单位从每一列上擦掉——这些判断与绑定由脚本按固定规则完成并
留痕，研究者只需复核结论与单位。
