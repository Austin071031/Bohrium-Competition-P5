# CHANGELOG

## v1.2.0-跨表协议

代码父本 `v1.1.0-增益补齐`（attempt 140215，已出分 60.6667）。整份复制父本到新目录后，前五条来自从未被评分的 `第三次提交提示词.md`，后四条为本版新增。每条都改变主产物或改变 `SKILL.md` 对评测 Agent 的约束；父本已正确的行为不改。

**1. 比较任务的结论不再被回归触发词换掉。** `run.py` 新增 `pick_comparison`：已选出 `group_field` 且任务正文含比较/差异/组间/compare/difference/between groups 时，`conclusion` 用组间检验；任务在比较子句里点名的列优先，否则取绝对值最大的效应量（两组 Cohen's d，多组 eta squared），不再固定 `comparisons[0]`。`regression_analysis` 仍在跑，回归留在 `statistics.json -> regression`；无 `group_field` 时回归触发与目标列规则不变。`examples/minimal` 结论从 `simple linear regression`（`strongest_predictor=porosity_pct`）变为 `one-way ANOVA F`，`variable=strength_28d_mpa`，`group_field=curing_regime`；清洗计数与 8 张图的轴不变。

**2. 多表 SQLite 按主键把类别并到测量表上。** `pick_measurement_table` 按数值列最多选测量表（行数只打破平局），替代父本「取最长表」；`attempt_join` 要求同名列在另一张表非空值唯一、左连接后行数不变，才并入缺失列，`rules.join` 记 `left_table`/`right_table`/`key`/`added_columns`/`rows_in`/`rows_out`；不成立则 `applied:false`/`join_refused`，单表记 `single_table`。新增 `identity_columns`：非空取值个数等于行数的列是标识列（唯一连续测量不算，除非是 1..n 索引或名字里是独立 `id` 词元——避免 `flavanoids` 被误判），不进分组、比较、直方图与散点。

**3. 正态被拒绝时主检验改成秩检验。** `statx` 新增 `mannwhitney_u`、`kruskal_wallis`、`rank_biserial`、`epsilon_squared_from_kruskal`、`post_hoc_mannwhitney`、`normality_rejected_all`。仅当 scipy 给出每一组 `normal=false` 且每组 n≥3：两组改 `Mann-Whitney U`、多组改 `Kruskal-Wallis H`，父本 Welch/ANOVA 移到同一条目 `parametric`（F、t 不删），事后改两两 Mann-Whitney 仍用 Holm，效应量改 rank-biserial / epsilon squared，`conclusion.primary_test` 与之一致。任一组 `normal` 为 true 或 `null`（含无 scipy）不切换；两组方差齐性被拒但正态未被拒仍用 Welch。

**4. 图的轴跟着结论走。** 直方图与散点排除 `group_field` 与标识列。有分组时散点用前两个测量列（Wine 从 `[class, alcohol]` 变 `[alcohol, malic]`，Iris 仍 `[sepal_length, sepal_width]`，minimal 仍 `[curing_age_d, water_cement]`）。无分组且已算回归时，散点 y 是回归目标列、x 是简单回归 R² 最大的预测变量（Concrete 形状 y 为 `strength_mpa`）。分组柱仍最多 4 张、样本 SD、从清洗表重算。

**5. 超过 8 列的测量都进统计，`.data` 快照能读。** 去掉组间比较目标的 `[:8]` 与预测变量的 `[:12]`。`kind_of` 把 `.data` 按表处理；角色是 data 的 `.txt` 经 `looks_like_delimited_table` 嗅探后才按表读。`load_table` 检测无表头快照（首行与后续行同宽、≥80% 格子是纯数字）：该行是数据，列名按字典顺序字段名，无字典时 `column_1..column_N`；不写死 Wine 的 13 个化学名。

**6. `SKILL.md` 加使用协议，删掉与代码矛盾的句子。** 删掉 Limits 里 "Normality is not tested"；把「多表只分析最大表、不猜连接键」改写为新的连接口径；把 "Judgement steps left to the agent" 扩成 `## Final answer protocol (after the pipeline has run)` 七步协议（先跑命令再读产物、数字从文件抄、按 `conclusion` 结构说、说前提与后果、说多重比较、区分显著与重要、partial 先交代、SQLite 说表与连接）。输出表补 `plot_script.py`/`reproduce.sh`，第三、第五阶段描述同步。

**7. 交付可复跑的作图脚本与全链重跑脚本。** 出图后写 `plot_script.py`（自包含、内嵌本次图表清单、只读 `cleaned_table.csv`、重跑产出同名 png）与 `reproduce.sh`（注释 + 重跑整条管线 + `python3 plot_script.py`），两者写进 `quality_evidence`。无 matplotlib 时不写脚本并记 `missing_software`。

**8. 契约统计字段填计算值。** `fill_contract` 兜底顺序改为：产物路径映射 → 按统计量名归一化匹配已算出的值（`p_value`、`effect_size`、`cohens_d`、`eta_squared`、`ci95`/`confidence_interval`、`r_squared`、`slope`、`intercept`、`mean_diff`、`test_statistic`、`verdict`、`conclusion` 等，写 `__mapped_from`）→ 才落 draft；填了计算值的键不进 `draft_contract_fields`。

**9. `task.md` 里显式给出的 SELECT 只读执行。** `run_task_selects` 提取 `SELECT ... ;`，只在只读连接执行以 SELECT 开头且不含写/DDL 关键字的语句，结果写进 `query_results`（`statement`/`columns`/`row_count`/`preview`/`source`）；拒绝记 `query_refused`，失败记 `query_failed` 与异常文本，都不中断管线。无 SELECT 时完全惰性。

**保留的父本行为（未改）：** 缺失不填补、越界只打标不删、精确重复去重保留最早源行、单位只在字典声明因子时换算、退出码恒 0、先写 `result.json` 再覆盖；整数编码分组；预测回归与目标列规则；每组 Shapiro-Wilk 与 Levene；>2 组 Holm 事后；`conclusion` 结构；单表 SQLite 选表；契约别名匹配与 draft 兜底；分组柱样本 SD 与最多 4 张；`examples/minimal` 的清洗计数（32 进 31 出、`missing_sentinel=3`、`type_error=1`、`unit_converted=2`、`out_of_range=1`、`pk_conflict=1`、`row_dropped_exact_duplicate=1`）、`group_field=curing_regime` 与 8 张图的变量。

## v1.1.0-增益补齐

父版本 `v1.0.0-探针`（attempt 139550，已出分 56）。整份复制父版本后新增 `scripts/statx.py` 并在分析段接上四类增益：整数编码分组列识别、回归目标识别与回归分析、假设校验（Shapiro-Wilk + Levene + Holm 事后）、结构化结论绑定效应量与区间。修掉三处实现缺陷（整数分组名提示子串误判、`y_col` 关键词过宽、`regression_analysis` 内循环覆盖引用）。详见该版本 `CHANGELOG.md`。

## v1.0.0-探针

本题首个版本，父版本「无」。五段管线（分类 → 有界机械修复 → 分析 → 交付核验 → 契约预填）一条命令串通，产出带全部 `output_contract` 字段与 `case_id` 的 `result.json`，以及清洗表、原始快照、规则与行数影响台账、统计、图形、报告、自检。详见该版本 `README.md` 与 `SUBMISSION.md`。
