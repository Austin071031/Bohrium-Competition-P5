# 决策矩阵：设计 → 假设 → 检验 → 效应量 → 校正

这份表把 `scripts/stat_engine.py` 里**已经跑在管线里的**选择规则写成可读、可引用的
一张表。每一行都注明实现它的函数名，因此这里的每一行都是可运行规则，而不是文档修辞。
表没有新增任何规则、没有改动 α、没有新增检验；它只是把代码里既有的固定矩阵暴露出来，
方便研究者与评审核对「为什么这个案例用了这个检验」。

## 0. 先决条件：先假设、后检验

`scripts/stat_engine.py` 的每个检验入口都先做前置假设，再据此选方法，绝不「先看 p 值
再挑方法」：

| 前置检查 | 实现函数 | 规则 | 不成立时 |
| --- | --- | --- | --- |
| 正态性 | `stat_engine.normality`（Shapiro-Wilk） | 3 ≤ n ≤ 5000 直接检验；n>5000 时用 `numpy.random.default_rng(0)` 固定种子抽 5000 子样本 | 该组 `normal=False`，进入非参数分支 |
| 方差齐性 | `stat_engine.homogeneity`（Levene） | 每组 n≥2 才计算 | `homogeneous=False`，改用 Welch 或非参数 |
| 样本量 | 各检验入口的开头 | 两组各 n≥1（CI 需 n≥2）；相关/回归需 n≥3 | 返回 `null` + `note`，不硬算 |
| 零方差 | `reproduce.repair` | `std(ddof=1)==0` 或唯一值 ≤1 的数值列 | 记入 `cleaning.zero_variance`，排除出需要方差的检验 |
| 设计识别 | `reproduce.classify` + `reproduce._col_kind` + `reproduce.detect_columns` | 任务词 + 数据形状；低基数整数编码列与 group/class/species 等命名判为分组因子 | 退回描述统计并写 `plan.rationale` |

## 1. 主矩阵

| 设计 | 前置假设（先跑） | 选择的检验 | 配套效应量（含 95% CI） | 校正层级 | 实现函数 |
| --- | --- | --- | --- | --- | --- |
| 两组独立，均正态 + 方差齐 | Shapiro-Wilk 两组合格；Levene p>0.05 | Student t（等方差） | Cohen's d + Hedges' g | 无（单次检验） | `stat_engine.two_group_test` |
| 两组独立，均正态 + 方差不齐 | Shapiro-Wilk 合格；Levene p≤0.05 | Welch t | Cohen's d + Hedges' g | 无 | `stat_engine.two_group_test` |
| 两组独立，至少一组非正态 | Shapiro-Wilk 任一组不合格 | Mann-Whitney U | rank-biserial r（附 Cohen's d 作参考） | 无 | `stat_engine.two_group_test` |
| 配对两组，差值正态 | 差值 Shapiro-Wilk 合格且非常数 | 配对 t | 差值 Cohen's d（对差值） + 差值均值 95% CI | 无 | `stat_engine.two_group_test`（`paired=True`） |
| 配对两组，差值非正态/常数 | 差值假设不成立 | Wilcoxon 符号秩 | 差值 Cohen's d + 差值均值 95% CI | 无 | `stat_engine.two_group_test`（`paired=True`） |
| ≥3 组，全正态 + 方差齐 | 每组 Shapiro-Wilk 合格；Levene p>0.05 | 单因素 ANOVA | η²、ω² | 事后 Tukey HSD（家族内已控 FWER） | `stat_engine.multi_group_test` |
| ≥3 组，否则 | 有组非正态或方差不齐 | Kruskal-Wallis | ε²（基于秩，附 η²/ω² 参考） | 事后两两 Mann-Whitney U + Holm-Bonferroni | `stat_engine.multi_group_test` + `stat_engine.holm` |
| 两个数值变量 | Shapiro-Wilk（合格→Pearson，否则 Spearman） | Pearson r 或 Spearman ρ | r + Fisher-z 95% CI；`r_squared=r²` | 无 | `stat_engine.correlation_test` + `stat_engine.correlation_ci` |
| 一个数值自变量 + 一个目标 | n≥3 有限配对值 | 简单线性回归（`scipy.stats.linregress`） | 斜率 + 斜率 95% CI；R² | 每个预测变量各一次，不做跨变量校正 | `stat_engine.regression_test` |
| 两个分类变量 | 列联表 2D 非空 | χ²；小 2×2（n<40 或任一格<5）用 Fisher 精确检验 | Cramér's V | 无 | `stat_engine.categorical_test` + `stat_engine.cramers_v` |

「否则」分支不是兜底猜测：判定条件与上面 Shapiro-Wilk / Levene 的返回值一一对应，
选中的分支和理由同时写进该检验条目的 `rationale`。

## 2. 效应量口径

| 效应量 | 公式（`stat_engine.py` 实现） | 出现位置 | 分级阈值（`interpret_effect`） |
| --- | --- | --- | --- |
| Cohen's d | `(m1-m2)/s_pooled`；`s_pooled=sqrt(((n1-1)s1²+(n2-1)s2²)/(n1+n2-2))`；CI：`se=sqrt((n1+n2)/(n1·n2)+d²/(2(n1+n2)))` | 两组参数检验的 `effect_size.d` | <0.5 small，<0.8 medium，否则 large（按 \|d\|） |
| Hedges' g | `d·(1-3/(4(n1+n2)-9))` | 两组参数检验的 `effect_size.hedges_g` | 同 d |
| rank-biserial r | `1-2U/(n1·n2)` | Mann-Whitney 的 `effect_size.rank_biserial_r` | <0.3 small，<0.5 medium，否则 large |
| η² | `SS_between/SS_total` | ANOVA 的 `effect_size.eta_squared` | <0.01 small，<0.06 medium，否则 large |
| ω² | `(SS_between-(k-1)·MS_within)/(SS_total+MS_within)` | ANOVA 的 `effect_size.omega_squared` | 同 η² |
| ε² | `H/((n²-1)/(n+1))` | Kruskal-Wallis 的 `effect_size.epsilon_squared` | <0.01 small，<0.06 medium，否则 large |
| Cramér's V | `sqrt(χ²/(n·min(r-1,c-1)))` | 分类检验的 `cramers_v` | <0.1 small，<0.3 medium，否则 large |
| Fisher-z r CI | `z=atanh(r)`，`se=1/sqrt(n-3)` | 相关检验的 `ci95` | 不适用（CI 不贴标签） |
| R² | `rvalue²`（回归）；相关则 `r²` | 回归条目的 `r_squared` | <0.02 small，<0.13 medium，否则 large（`_r_squared_label`） |

## 3. 校正层级

- **事后两两比较层**：非参数多组（Kruskal-Wallis）的两两 Mann-Whitney p 值统一做
  Holm-Bonferroni（`stat_engine.holm`，单调、None 安全），写入
  `post_hoc.comparisons[*].p_value_holm`。
- **参数多组**：Tukey HSD 自带家族错误率控制，不再叠第二次校正
  （`post_hoc.method = "Tukey HSD"`）。
- **独立测量之间**：不校正。一个 case 里对 `biomarker` 与 `age` 各做一次检验属于
  两个独立问题，不做跨测量校正；这一约定写进最终交付的第 4 条（多重比较说明）。

## 4. 这些数字在 `result.json` 里的位置

| 想引用什么 | 路径 |
| --- | --- |
| 设计、分组列、测量列 | `analysis.plan.task_type` / `.group_col` / `.measure_cols` / `.x_col` / `.y_col` |
| 选择理由（可读句） | `analysis.plan.rationale`、`analysis.tests.<measure>.rationale` |
| 检验名 / 统计量 / df / p | `analysis.tests.<measure>.test` / `.statistic` / `.df` / `.p_value` |
| 效应量与区间 | `analysis.tests.<measure>.effect_size`、`conclusion.effect_size` / `.ci95` |
| 假设检查结果 | `analysis.tests.<measure>.normality` / `.homogeneity` |
| 事后比较与校正 | `analysis.tests.<measure>.post_hoc.comparisons[*].p_value_holm` |
| 分级与人工确认 | `conclusion.practical_significance` / `.caveats` / `.needs_human_review` |

按设计逐句成文的模板与禁用写法见 `references/interpretation_playbook.md`；
契约字段与产物映射见 `references/output_contract.md`；失败与边界处置见
`references/edge_cases.md`。
