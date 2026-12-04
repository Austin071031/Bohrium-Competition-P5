# 统计分析与结果解读 Skill（v1.3.0-分组描述）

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

## 输入

`/input/case.json`（`case_id`、`output_contract`、内嵌数据或 `data_path`/`db_path`）、
`/input/task.md`（研究问题与单位）、以及 `/input` 下的 CSV/JSON/SQLite 数据文件。

## 输出

`/app/output/result.json`（含 `case_id`、契约全部字段、`status`、`sources`、
`uncertainty`、`change_records`），以及 `cleaned_data.csv`、
`cleaning_report.json`、`stats_results.json`、`analysis_report.md`、
`figures/*.png`、`run.log`、`change_records.jsonl`。

## v1.3.0 相对 v1.1.0 新增

只追加一块：**分组描述统计**。组间任务（`two_group`/`multi_group`）在原有整列
`analysis.descriptive` 之外，新增 `analysis.descriptive_by_group`：按组水平 ×
测量列给出样本量、中心、离散、分位数与均值的 95% 区间（复用同一 `describe()`
口径，缺失按有限值计算、不填补）。`analysis_report.md` 在原有段落之后追加各组的
`n_valid`、`mean`、`ci95_mean`，并注明 95% CI 是估计的不确定性、不是个体取值范围。
检验矩阵、`analysis.tests`、`conclusion`、`data_dictionary` 单位、图文件名与契约
顶层值与 v1.1.0 完全一致；回归与纯描述任务不写这个键。

## v1.1.0 相对 v1.0.0 新增

1. **整数编码分组识别**：低基数整数列（如 `class`=1/2/3）与名字含 group/
   class/species/label/category 的列被识别为分组因子，不再漏跑组间比较。
2. **预测目标识别**：`预测/回归/predict` 信号下自动定位目标列（显式字段 → 列名
   语义 → 末列约定），并对每个预测变量跑简单线性回归。
3. **契约字段填计算值**：`output_contract` 里 p_value、effect_size、ci95、
   r_squared、conclusion 等统计字段直接填实测值，不再一律 `null`。
4. **结构化结论**：`result.json.conclusion` 把 p 值、效应量、置信区间绑定到一个
   明确结论，区分统计显著与实际意义，并列出需要人工确认的环节。

## 相对手工完成，使用者少做的一步

把「缺失、异常、重复、假设检验选择、效应量与置信区间口径、分组列与目标列识别」
逐项判一遍并写清依据。这份 Skill 之后，使用者不再需要自己决定该用哪个检验、
哪一列是分组或目标、效应量口径对不对、要不要做多重比较校正，也不用再把 p 值与
效应量手动改写成结论——这些判断与绑定由脚本按固定规则完成并留痕，研究者只需
复核结论与单位。组间比较时也不用再按组手算样本量、均值和均值的 95% 区间——
`analysis.descriptive_by_group` 与报告末尾的分组描述表已经按组给出，口径与整列
描述统计一致。
