# CHANGELOG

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
