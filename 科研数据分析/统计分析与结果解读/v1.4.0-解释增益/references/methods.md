# 统计方法与检验选择规则

本技能只依赖 numpy + scipy + pandas + matplotlib（无 statsmodels、无联网）。
所有计算落在 `scripts/stat_engine.py`，检验选择规则固定、可审计，不以
「先看 p 值再挑方法」的方式事后拟合。

## 描述统计

样本量（含缺失计数）、均值、标准差（ddof=1）、中位数、Q1/Q3、最小值、
最大值、偏度、峰度，以及均值的 95% t 分布置信区间。缺失值按列计数并报告，
不做零填充、不做静默整行删除。

## 假设检验

- 正态性：Shapiro-Wilk（3 ≤ n ≤ 5000；n>5000 时取种子固定的随机子样本 5000）。
- 方差齐性：Levene（每组 n≥2）。

## 检验选择矩阵

可读、可引用的完整版（含设计→假设→检验→效应量→校正与实现函数名）见
`references/decision_matrix.md`；下表是它的紧凑摘要。

| 情形 | 检验 | 效应量 |
| --- | --- | --- |
| 两组均正态、方差齐 | Student t | Cohen's d + Hedges' g（带 95% CI） |
| 两组均正态、方差不齐 | Welch t | 同上 |
| 两组至少一方非正态 | Mann-Whitney U | rank-biserial r（并附 Cohen's d 作参考） |
| ≥3 组均正态且方差齐 | 单因素 ANOVA + Tukey HSD | η²、ω² |
| ≥3 组否则 | Kruskal-Wallis + 两两 Mann-Whitney U（Holm 校正） | ε²（基于秩） |
| 配对两组、差值正态 | 配对 t | 差值均值 + 差值 95% CI |
| 配对两组、否则 | Wilcoxon 符号秩 | 差值中位数 |
| 两个数值变量 | Pearson r（正态）或 Spearman ρ（非正态） | r + Fisher-z 95% CI |
| 一个数值自变量 + 一个因变量 | 简单线性回归（linregress） | 斜率/截距 + 95% CI + R² |
| 两个分类变量 | χ²（小 2×2 用 Fisher 精确检验） | Cramér's V |

## 效应量口径

- Cohen's d：`(m1-m2)/s_pooled`，`s_pooled = sqrt(((n1-1)s1²+(n2-1)s2²)/(n1+n2-2))`；
  Hedges' g = d·(1 - 3/(4(n1+n2)-9))；d 的 95% CI 用
  `se = sqrt((n1+n2)/(n1·n2) + d²/(2(n1+n2)))`。
- rank-biserial r = `1 - 2U/(n1·n2)`（与 Mann-Whitney U 匹配，范围 [-1,1]）。
- η² = SS_between/SS_total；ω² = (SS_between - (k-1)·MS_within)/(SS_total + MS_within)。
- ε²（Kruskal-Wallis）= `H / ((n²-1)/(n+1))`。
- Cramér's V = `sqrt(χ²/(n·min(r-1,c-1)))`。
- 相关系数 CI 用 Fisher z 变换：`z=atanh(r)`，`se=1/sqrt(n-3)`。

## 多重比较

事后两两比较的 p 值做 Holm-Bonferroni 校正，报告原始与校正值，避免
「反复换方法凑显著性」。

## 解读约定

- p 值与检验名、自由度、效应量、置信区间同框出现，不单独给 p。
- 显著（p<0.05）≠ 实际意义：效应量给 small/medium/large 标签。
- 假设不成立时说明「哪里不成立、因此改用哪个检验」。
- 异常值保留并标注，参数化估计（均值、Cohen's d）标注为对异常值敏感。
- 单位不明或与数值矛盾时写入 `uncertainty`，交人工确认，不自动换算。
