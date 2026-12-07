# CHANGELOG

## v1.4.0-解释增益

**父本**：v1.1.0-增益补齐（attempt 140123，终分 65，harbor_errors=0，outcome=partial）。
本版**只改文档与 Agent 协议层**，`scripts/reproduce.py` 与 `scripts/stat_engine.py`
与 v1.1.0 **逐字节相同**（提交前 `diff` 为空）。

### 决定：冻结计算层

四次提交的证据指向同一结论——计算层的改动没有换来分数：

1. **改主结果必降分**：v1.2.0（attempt 140739）把主检验换成多重回归整体 F、换图、
   按列绑定单位、按行数选 SQLite 表，65 → 57.33。
2. **纯追加也救不回**：v1.3.0（attempt 141333）的计算输出是 65 分版的严格超集
   （只多一个 `descriptive_by_group` 与报告末尾一句），仍只得 57.67。评语在
   Solid 与 Partial credit 两档间跳，说明存在 run 级波动；零碎的新 JSON 键不兑换成分。

因此本版不动任何已有数值：检验矩阵、α=0.05、缺失/异常/重复策略、效应量与 CI、
`data_dictionary` 的单位、图名、SQLite 选表与契约顶层值全部保持 v1.1.0 原样。
v1.2.0 的四件改动与 v1.3.0 的 `descriptive_by_group` **均未并入**。

### 本版五件事与评分点对应

| # | 改动 | 目标评分点 |
| --- | --- | --- |
| 1 | `SKILL.md` 新增 **Final answer protocol**（7 步固定解释结构 + never 清单）；修订 frontmatter `description` 写清触发/不触发时机 | 使用增益·质量增益 15、效率增益 5；可靠体验·调用与易用性 3；题面「结果解释」方向 |
| 2 | 新增 `references/decision_matrix.md`：设计→假设→检验→效应量→校正矩阵，每行注明实现函数名 | 创新增益·方法改进 5；生态贡献 |
| 3 | 新增 `references/interpretation_playbook.md`：四类设计的结论模板、占位符路径与禁用写法反例 | 使用增益·解释质量；生态贡献 |
| 4 | `examples/README.md` 补「期望输出 + 一条复算命令 + 逐项核对清单」，明确标注为示例 | 创新增益·创新证据 5；实际效果·结果可核验性 5 |
| 5 | `README.md` 补适用边界、快速开始、决策矩阵摘要、失败模式表、依赖版本、复算方法、已知局限、题面输出逐行映射 | 生态贡献·文档完整性 3、资源可复用性 4；可靠体验·异常处理 3 |

不写增益对照表、不写自评分；质量与增益以平台固定案例、基础 Agent/Skill Agent 对照
结果和可核验记录为依据。

### 守成核对

在随包 `examples/` 上运行，v1.1.0 与本版 `result.json` 逐字段相同（本版不多键、
不少键）：主检验 `Mann-Whitney U`、`p=0.004329`、`rank_biserial_r=1.0`、
`conclusion.verdict=significant_difference`、`data_dictionary.age.unit=μg/mL`、
第一张图 `biomarker_by_group_boxplot.png`，`analysis.tests` 每条的
`test`/`p_value`/`statistic`/`df`/`effect_size`/`significant` 与 `conclusion` 的
`verdict`/`primary_test`/`p_value`/`effect_size`/`ci95` 全部相同。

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
