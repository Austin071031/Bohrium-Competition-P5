# 解释模板：把 `result.json` 变成科研人员能判断的句子

本文件给四类设计各一段**结论模板**。模板里的每个占位符都给出它在
`/app/output/result.json` 或 `stats_results.json` 中的取值路径；成文时只替换占位符，
不新增、不记忆、不估算任何数字（见 `SKILL.md` 的 Final answer protocol）。每段模板后面
列出**被禁止的写法**（反例），这些写法在题面里被逐条点名。

模板中的 `conclusion.*` 占位符由 `reproduce.build_conclusion` 生成，
`effect_size.label` / `practical_significance` 的分级由 `stat_engine.interpret_effect`
给出；两者都在本次运行的 `result.json` 里，成文时只读不重算。

通用口径（四类设计都适用）：

- p 值永远与检验名、df、效应量、95% CI 同框出现，不单独出现。
- 「显著」只说「在 α=0.05 下拒绝/未能拒绝零假设」，不说「证明」。
- 单位只取自 `data_dictionary.*.unit`；为 `null` 就写「单位未注明」，不凭记忆补。
- 收尾固定一句：**95% CI 是估计的不确定性，不是个体取值范围。**

---

## 1. two_group（两组比较）

**模板：**

> 本研究比较 `{analysis.plan.group_col}` 两个水平（`{analysis.tests.<m>.name_a}` 对
> `{analysis.tests.<m>.name_b}`）在 `{m}` 上的差异，每组有效样本量分别为
> `{analysis.tests.<m>.n_a}` 与 `{analysis.tests.<m>.n_b}`（总有效
> `{analysis.descriptive.<m>.n_valid}`，缺失 `{analysis.descriptive.<m>.n_missing}`）。
> 两组正态性检查结果为 `{analysis.tests.<m>.normality.a.p_value}` 与
> `{analysis.tests.<m>.normality.b.p_value}`，方差齐性 Levene p=
> `{analysis.tests.<m>.homogeneity.p_value}`；据此选择
> `{analysis.tests.<m>.test}`（理由：`{analysis.tests.<m>.rationale[0]}`）。
> 检验结果：统计量 `{analysis.tests.<m>.statistic}`，df `{analysis.tests.<m>.df}`，
> p=`{analysis.tests.<m>.p_value}`，`{analysis.tests.<m>.significant}` 在 α=0.05 下
> 是否显著。效应量 `{analysis.tests.<m>.effect_size}`，分级
> `{conclusion.effect_size.label}`；均值差 `{analysis.tests.<m>.mean_diff}`，
> 其 95% CI `[{analysis.tests.<m>.mean_diff_ci.low}, {analysis.tests.<m>.mean_diff_ci.high}]`。
> 因此 `{conclusion.verdict}`：差异在统计上
> {显著/不显著}，实际意义为 `{conclusion.practical_significance}`。
> 需人工确认：`{conclusion.needs_human_review}`。

**方向与单位：** 均值差方向来自 `mean_diff` 的正负（正 = `name_a` 高于 `name_b`），
先写方向再写大小；单位写 `{data_dictionary.<m>.unit}`，为 `null` 就写「单位未注明」。

**反例（禁止）：**

- 「biomarker 两组有差异，p=0.004」——只给 p，没有检验名、效应量、CI、样本量。
- 「treatment 显著更高，证明该处理有效」——把拒绝零假设写成证明有效。
- 「95% CI 是 [-59.1, 21.4]，说明个体值在这个范围内」——把估计区间误读为个体范围。
- 非正态时仍报告「Student t 检验」，或看到 p 不显著就改报非参数结果。

## 2. multi_group（多组比较）

**模板：**

> 本研究比较 `{analysis.plan.group_col}` 的 `{analysis.tests.<m>.k}` 个水平
> （`{analysis.tests.<m>.names}`）在 `{m}` 上的差异。各组正态性与 Levene 结果为
> `{analysis.tests.<m>.normality}` / `{analysis.tests.<m>.homogeneity.p_value}`，
> 因此选择 `{analysis.tests.<m>.test}`（理由：`{analysis.tests.<m>.rationale[0]}`）。
> 总体检验：`{analysis.tests.<m>.statistic}`，df `{analysis.tests.<m>.df}`，
> p=`{analysis.tests.<m>.p_value}`，`{analysis.tests.<m>.significant}`。效应量
> `{analysis.tests.<m>.effect_size}`，分级 `{conclusion.effect_size.label}`。
> 事后比较方法 `{analysis.tests.<m>.post_hoc.method}`，共
> `{len(analysis.tests.<m>.post_hoc.comparisons)}` 对；**校正层级**：非参数分支的两两
> p 值已做 Holm-Bonferroni，报告 `post_hoc.comparisons[*].p_value_holm`，参数分支为
> Tukey HSD 自带的家族控制，不叠第二层校正。

**多重比较必须写清：** 做了几次检验、校正的是哪一层（事后两两层）、独立测量之间不校正。
把 `p_value_holm` 当作结论依据，不要用未校正的原始 p 下结论。

**反例（禁止）：**

- 三组以上用两两 t 检验并且不校正，或只报最显著的那一对。
- 总体 Kruskal-Wallis 不显著却挑一对「显著」的比较来下结论。
- 把 Tukey 事后区间当成总体检验的置信区间。

## 3. regression（预测 / 回归）

**模板：**

> 本研究以 `{analysis.plan.x_col}` 预测 `{analysis.plan.y_col}`，有效配对
> n=`{analysis.tests['regression(<y>)'].n}`。简单线性回归结果：斜率
> `{analysis.tests['regression(<y>)'].slope}`（95% CI
> `[{...slope_ci95.low}, {...slope_ci95.high}]`，标准误 `{...slope_se}`），
> 截距 `{...intercept}`，R²=`{...r_squared}`，p=`{...p_value}`，
> `{...significant}`。斜率方向表示 `{x_col}` 每增加一个单位，
> `{y_col}` 平均变化 `slope` 个 `{data_dictionary.<y>.unit}`。
> 效应量口径为 R²（解释比例），分级 `{conclusion.effect_size.label}`。
> 剩余不确定性：R² 未解释的 `{1 - r_squared}` 部分、`conclusion.caveats`、
> `uncertainty`。

**口径提醒：** R² 是**解释比例**，不是相关系数；斜率 CI 是斜率的抽样不确定性，
不是预测区间，更不是个体取值范围。逐变量回归会跑多条，报告时写清每条的目标列。

**反例（禁止）：**

- 用斜率或 R² 说「证明 `x` 导致 `y`」——回归不建立因果。
- 把 R² 说成「相关强度」或直接当作 r。
- 把斜率 95% CI 说成「新样本的预测范围」。

## 4. correlation（相关）

**模板：**

> 本研究考察 `{analysis.plan.x_col}` 与 `{analysis.plan.y_col}` 的关联，有效配对
> n=`{analysis.tests['correlation(...)'].n}`。正态性检查
> `{...normality.x.p_value}` / `{...normality.y.p_value}`，据此选择
> `{...test}`（理由 `{...rationale[0]}`）。结果 r=`{...r}`（95% CI
> `[{...ci95.low}, {...ci95.high}]`），r²=`{...r_squared}`，p=`{...p_value}`，
> `{...significant}`；分级 `{conclusion.effect_size.label}`，`{conclusion.verdict}`。

**口径提醒：** 相关只说明**线性关联的方向与强度**，不说明因果，也不说明数值一致性。
Fisher-z CI 越宽，说明估计越不确定（小样本时尤其宽）。

**反例（禁止）：**

- 「r=0.9 说明两者一致」——相关不度量一致性（那是 Bland-Altman 的问题）。
- 「相关显著，因此 A 导致 B」——相关不是因果。
- 只报 p 不报 r 与 CI。

---

## 其它设计

- **categorical / descriptive**：分类关联报告 `test` / `df` / `p_value` / Cramér's V；
  纯描述任务只报告 `analysis.descriptive` 的样本量、中心与离散，并**明确说明没有做
  推断检验**（此时 `conclusion.verdict` 为 `not_testable`，照实转述，不编造显著性）。

## 组装顺序（与 SKILL.md 一致）

1 研究问题与设计 → 2 每个测量一段（检验/统计量/df/p/效应量+CI/结论）→ 3 假设及其后果 →
4 多重比较与校正层级 → 5 统计显著 vs 实际意义 + 剩余不确定性 → 6 局限与
`needs_human_review` 逐条 → 7 收尾句（95% CI 是估计的不确定性，不是个体取值范围）。
