# 统计分析与结果解读 Skill（v1.0.0-初版）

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

## 相对手工完成，使用者少做的一步

把「缺失、异常、重复、假设检验选择、效应量与置信区间口径」逐项判一遍并写清
依据。这份 Skill 之后，使用者不再需要自己决定该用哪个检验、效应量口径对不对、
要不要做多重比较校正——这些判断由脚本按固定规则完成并留痕，研究者只需复核
结论与单位。
