# CHANGELOG

## v1.3.0-分组描述

父版本 v1.1.0-增益补齐（attempt 140123，65 分）。v1.2.0-使用与创新（attempt
140739，57.3333）整份丢弃，其四件改动（多重回归主结果、按效应量换图、按句绑定
单位、按行数选 SQLite 表，以及家族 Holm/`p_value_raw`/成对删除）均未并入。

本版只追加一块：`analysis.descriptive_by_group`。组间任务（`two_group`/
`multi_group` 且有 `group_col`）在现有检验写完之后，对每个组水平 × 每个
`measure_cols` 调用现成的 `stat_engine.describe()`，写入
`descriptive_by_group[组水平][测量列]`，组水平用字符串。回归、相关、纯描述任务
不写这个键。`analysis_report.md` 在原有段落之后追加各组的 `n_valid`、`mean`、
`ci95_mean`，并追加一句「The 95% CI is the uncertainty of the estimate, not the
range of individual observations.」。原有段落一字未改。

- 只改 `scripts/reproduce.py`；`scripts/stat_engine.py` 与 v1.1.0 逐字节相同。
- 不新增检验、不改检验矩阵、不改 α、不改缺失/异常/重复策略。
- 守成（examples，两版退出码均 0）：`analysis.tests.biomarker` 的
  `test`=Mann-Whitney U、`p_value`=0.004329、`rank_biserial_r`=1.0，
  `conclusion.verdict`=`significant_difference`，`data_dictionary.age.unit`=
  μg/mL，图文件名 `biomarker_by_group_boxplot.png`，全部与 v1.1.0 逐值相同。
- 失败夹具（v1.1.0 无 `descriptive_by_group` → 本版有且均值等于该组有限值算术
  平均）：examples 通过。
- 预测守成夹具（dev-only）：只有 `x`、`y` 的预测任务，无 `descriptive_by_group`，
  `r_squared`/斜率/p 与 v1.1.0 相同。
- Wine 形状夹具（dev-only）：整数 `class` 1/2/3 + 4 个数值列，每列 `test` 与
  v1.1.0 相同，`descriptive_by_group` 有 3 个组水平。

## v1.1.0-增益补齐

父版本 v1.0.0-初版（attempt 139097，59 分）。本版只并入四条针对主产物 `result.json`
的检查，每条都在父版本上复现了失败、在新版本上变通过，守成夹具双方退出码均为 0。

1. **整数编码分组列识别**（推断统计）：低基数的整数列（如 Wine 的 `class`=1/2/3）不再
   被当数值列，而按连续小整数编码识别为分类/分组因子；名字含 group/class/species/
   label/category 等信号时也判为分组。父版本在 Wine 案例上退回描述统计（无任何检验），
   本版跑出 one-way ANOVA + 效应量 + 事后比较。
2. **预测/回归目标列识别**（推断统计）：`predict/预测/regression/回归` 信号下，目标列
   由 case.json 显式字段、列名语义（strength/target/outcome/…）或最后一个数值列的
   约定位置确定，并对每个预测变量跑简单线性回归（斜率/截距/标准误/R²/95% CI/p）。
   父版本在 Concrete 案例上因列名与任务用词不一致退回描述统计，本版跑出 8 条回归 +
   8 条相关。
3. **`output_contract` 统计字段填计算值**（结果完整性）：契约字段先按「计算值名」匹配
   （p_value、effect_size、cohens_d、ci95、r_squared、conclusion 等），匹配到就填
   实际值；匹配不到才退回产物路径映射。父版本对 `primary_p_value` 等统计字段一律填
   `null`，本版填实测值。
4. **结构化结论字段**（结果解释）：`result.json` 新增 `conclusion`，把主检验的 p 值、
   效应量与 95% 区间绑定到一个明确 verdict（显著差异/显著关联/不显著），区分统计显著
   与实际意义（small/medium/large），并列出假设不成立、异常值保留、字段单位待确认等
   caveats 与 needs_human_review。父版本结论只散落在 `analysis_report.md` 自由文本里。

本版不改动 stat_engine.py 的统计计算，不引入新依赖，不新增 FILL/占位符。
