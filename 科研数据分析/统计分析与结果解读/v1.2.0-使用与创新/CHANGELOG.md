# CHANGELOG

## v1.2.0-使用与创新

父版本 v1.1.0-增益补齐（attempt 140123，65 分）。本版在父版本整份复制的基础上只
改四件事，每件都改变主产物 `result.json` 的字段；v1.1.0 的四条行为（整数编码分组、
预测目标识别、契约统计字段填值、结构化结论）原样保留，组间检验选择矩阵、α、缺失/
异常/重复策略、契约预填优先级、`conclusion` 结构与退出码逻辑均不改变。

1. **字段单位只在有列级证据时绑定**（`detect_units`）：单位只来自列名本身（下划线
   感知，`dose_mg`→`mg`）或「同一句同时出现列名与单位」；对不上的数值列
   `unit=null`、`unit_stated=false`，写入 `conclusion.needs_human_review` 与
   `uncertainty`（原因 `unit_unbound`）。父版本把 `task.md` 第一个单位抄给每一列
   （examples 里 age 被写成 μg/mL），本版 age 为 null、biomarker 仍为 μg/mL。
2. **多预测变量主结果改为一个多重线性回归**（`stat_engine.multiple_regression` +
   `_primary_test` 优先返回）：`task_type=regression` 且预测变量 ≥2 时用 numpy
   最小二乘（含截距）给出系数/标准误/95% t 区间、R²/调整 R²、整体 F 与 p，残差
   Shapiro-Wilk 只写入 `residual_normality` 与 caveats；`conclusion.primary_test`
   为 `multiple linear regression`，`effect_size.name` 为 `adjusted_r_squared`。
   简单回归全部保留并标 `role: unadjusted_association`。奇异/`lstsq` 失败记 note、
   不抛异常、主检验退回简单回归。相关与简单回归改为按行成对删除非有限值，
   `n_dropped_pairwise` 写入该条检验。
3. **多个结局做家族 Holm、图跟着主效应、事后比较留原始 p**（`analyze` +
   `_chart_choice` + `make_figures`）：≥2 个测量列时跨列 Holm 校正（
   `p_value_holm_family` / `survives_family_holm`，不覆盖原 p、不改 significant、
   不改插入顺序）；Kruskal 事后比较把 `p_value_raw` 写成校正前 Mann-Whitney p。
   `result.json` 新增 `chart_choice`（组间 boxplot、多重回归 residual_plot、单预测
   变量 scatter_with_fit，并写明 `not_this`），图只画 `chart_choice` 选的列。
4. **SQLite 按行数选表**（`_read_sqlite`）：列出非 `sqlite_%` 表及各表行数，选行数
   最多的表（行数相同按表名升序）；选中表名写入 `data_provenance`，没选的写入
   `sqlite_tables_skipped`。查询失败/无表/空表仍走原 partial 路径，不抛未捕获异常。

本版不引入新依赖（numpy/scipy/pandas/matplotlib），不新增 FILL/占位符，不新增第二
入口，脚本零模型请求。
