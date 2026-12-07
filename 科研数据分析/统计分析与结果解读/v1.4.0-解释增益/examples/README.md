# 最小调用示例：输入、调用、期望输出（示例，不冒充正式案例结果）

> **本目录是一组示例（example），不是题目的正式案例，也不是平台白板或正式答案。**
> 下面的每个数字都可以用一条命令在随包 `examples/` 上复算出来；它们是本 Skill 在
> 这组示例输入上的**实际输出**，用于说明接口、口径与可核验性。平台正式案例的输入、
> 结果与对照由平台提供，与本示例无关。

## 输入

- `case.json`：示例输入契约（`case_id=example-two-group`、`output_contract` 四个字段、
  内嵌 `data`：`subject_id / group / biomarker / age` 共 14 行，含缺失、异常与重复行）。
- `task.md`：示例任务说明（两组比较 + 描述统计 + 假设检验 + 效应量与区间 + 解读）。

## 调用（一条命令）

```bash
python3 scripts/reproduce.py --input examples --work /tmp/work --output /tmp/output
```

预期：进程退出码 **0**，标准输出一行
`{"status": "complete", "case_id": "example-two-group", "task_type": "two_group", ...}`，
并在 `/tmp/output` 写出 `result.json`、`cleaned_data.csv`、`cleaning_report.json`、
`stats_results.json`、`analysis_report.md`、`figures/biomarker_by_group_boxplot.png`、
`run.log`、`change_records.jsonl`。

## 期望输出（示例金标准，逐项核对）

所有人按上面命令复算，都应得到下表的同一组数字。左列是 `result.json`（或
`stats_results.json`，路径相同）中的字段路径。

### 契约与结论

| 字段路径 | 期望值 |
| --- | --- |
| `case_id` | `example-two-group` |
| `status` | `complete` |
| `cleaned_table` | `cleaned_data.csv` |
| `statistical_results` | `stats_results.json` |
| `figures` | `["figures/biomarker_by_group_boxplot.png"]` |
| `analysis_report` | `analysis_report.md` |
| `conclusion.verdict` | `significant_difference` |
| `conclusion.primary_measure` | `biomarker` |
| `conclusion.primary_test` | `Mann-Whitney U` |
| `conclusion.p_value` | `0.004329` |
| `conclusion.effect_size` | `{"name": "rank_biserial_r", "value": 1.0, "label": "large"}` |
| `conclusion.ci95` | `null`（Mann-Whitney 分支不给该效应量的 CI；不得补造区间） |
| `conclusion.practical_significance` | `large` |
| `data_dictionary.age.unit` | `μg/mL` |

### 主检验（biomarker，Mann-Whitney U）

| 字段路径 | 期望值 |
| --- | --- |
| `analysis.tests.biomarker.test` | `Mann-Whitney U` |
| `analysis.tests.biomarker.statistic`（U） | `0.0` |
| `analysis.tests.biomarker.p_value` | `0.004329` |
| `analysis.tests.biomarker.df` | `null` |
| `analysis.tests.biomarker.effect_size.rank_biserial_r` | `1.0` |
| `analysis.tests.biomarker.effect_size.cohens_d_reference.d` | `-0.873129` |
| `analysis.tests.biomarker.effect_size.cohens_d_reference.hedges_g` | `-0.798289` |
| `analysis.tests.biomarker.effect_size.cohens_d_reference.ci95` | `{"low": -2.114784, "high": 0.368527}` |
| `analysis.tests.biomarker.n_a` / `.n_b` | `6`（control） / `5`（treatment） |
| `analysis.tests.biomarker.normality.a.p_value` | `0.989731`（`normal=true`） |
| `analysis.tests.biomarker.normality.b.p_value` | `0.000222`（`normal=false`） |
| `analysis.tests.biomarker.homogeneity.p_value` | `0.289653` |
| `analysis.tests.biomarker.significant` | `true` |

### 次检验（age，Student t）

| 字段路径 | 期望值 |
| --- | --- |
| `analysis.tests.age.test` | `Student t-test (equal variance)` |
| `analysis.tests.age.statistic` | `6.017733` |
| `analysis.tests.age.df` | `10.0` |
| `analysis.tests.age.p_value` | `0.000129` |
| `analysis.tests.age.effect_size.d` / `.hedges_g` | `3.47434` / `3.207083` |
| `analysis.tests.age.effect_size.ci95` | `{"low": 1.681938, "high": 5.266742}` |
| `analysis.tests.age.significant` | `true` |

### 清洗与描述统计

| 字段路径 | 期望值 |
| --- | --- |
| `analysis.plan.task_type` / `.group_col` / `.measure_cols` | `two_group` / `group` / `["biomarker", "age"]` |
| `analysis.descriptive.biomarker.n_total` / `.n_missing` / `.n_valid` | `12` / `1` / `11` |
| `analysis.descriptive.biomarker.mean` / `.median` / `.q1` / `.q3` | `16.727273` / `8.6` / `8.15` / `12.6` |
| `analysis.descriptive.biomarker.ci95_mean` | `{"low": 1.44483, "high": 32.009715, "note": null}` |
| `analysis.descriptive.age.n_valid` / `.mean` | `12` / `48.583333` |
| `cleaning.missing.biomarker.count` / `.proportion` | `1` / `0.0714` |
| `cleaning.duplicates.duplicate_rows` / `.unique_after_dedup` | `4` / `12` |
| `cleaning.outliers.biomarker.count` / `.bounds` | `1` / `[1.475, 19.275]` |
| 图文件名 | `biomarker_by_group_boxplot.png` |

## 逐项核对清单

1. `python3 scripts/reproduce.py --input examples --work /tmp/work --output /tmp/output`
   退出码为 0，`/tmp/output/result.json` 存在。
2. `result.json.status == "complete"`，四个 `output_contract` 字段都已填。
3. `analysis.tests.biomarker.test == "Mann-Whitney U"`、`p_value == 0.004329`、
   `effect_size.rank_biserial_r == 1.0`；`conclusion.verdict == "significant_difference"`。
4. `analysis.tests.age.test == "Student t-test (equal variance)"`、`p_value == 0.000129`。
5. `data_dictionary.age.unit == "μg/mL"`；`figures == ["figures/biomarker_by_group_boxplot.png"]`。
6. `cleaning.duplicates.duplicate_rows == 4`、`cleaning.missing.biomarker.count == 1`、
   `cleaning.outliers.biomarker.count == 1`（异常值被标记并**保留**，未被删除）。
7. 用 `diff` 比较两次运行：`result.json`、`stats_results.json`、`analysis_report.md`
   逐字节相同（除时间戳字段外无差异；`change_records` 的 `time` 字段会变，属预期）。

## 说明与已知局限

- 这组示例是**演示用**输入，标为 example；它不参与平台正式评分，也不代表正式案例
  的答案或得分。
- `data_dictionary.age.unit = "μg/mL"` 是 v1.1.0 起冻结的既有行为（单位识别按文档
  作用域回退，不是按列绑定），本版不修改计算层；任务实际没给 `age` 单位时，按
  `SKILL.md` 的口径应先核对 `task.md`。此局限连同其它局限见包根 `README.md`
  「已知局限」。
