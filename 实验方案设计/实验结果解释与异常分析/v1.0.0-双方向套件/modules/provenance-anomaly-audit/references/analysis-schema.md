# 分析账结构

`analysis.json` 是 Agent 根据实际输入填写的科学判断与声明式复算配置。示例仅说明结构，不能复制为正式答案。

## 顶层字段

| 字段 | 要求 |
|---|---|
| `case_id` | 与 `case.json` 完全一致 |
| `requested_status` | `complete` 或 `partial`；脚本只会保持或降级 |
| `deliverable` | 含原 `output_contract` 每个字段的同名键；结果投影到顶层 |
| `sources` | 实际使用的文件及用途；哈希见输入盘点 |
| `uncertainty` | 具体残余限制，不写泛化免责 |
| `change_records` | 版本、变更和原因 |
| `design` | `hypotheses`、`variables`、`controls`、`parameters`、`resources`、`time_cost`、`risks`、`confirmation_items` |
| `observations` | 带来源锚点的原子读数或明确派生值 |
| `baselines` | 异常规则的观察集合 |
| `anomaly_rules` | 可复算的留一法稳健异常规则 |
| `trend_checks` | 有序观察与预期连续差值 |
| `cause_candidates` | 排序后的可证伪候选 |
| `verification_steps` | 第二个人可执行的复核动作 |
| `followup_experiments` | 与原因候选链接的判别实验 |

`output_contract` 支持对象、字符串数组、含 `name` 的对象数组，或仅含 `fields` 的包装对象。`case_id` 是保留字段，不应在合同内重复声明。

## 观察与来源锚点

```json
{
  "id": "sampleA_t60",
  "entity": "sampleA",
  "batch": "B1",
  "channel": "ch2",
  "time": 60,
  "metric": "response",
  "unit": "mV",
  "value": 12.4,
  "status": "measured",
  "evidence": [
    {"kind": "csv_cell", "path": "measurements.csv", "row": 8, "column": "response_mV", "expected": 12.4}
  ]
}
```

`status` 为 `measured`、`missing`、`saturated`、`above_range` 或 `below_range`。只有有限数值的 `measured` 进入基线和趋势计算；其他状态保留报告限值或空值并明确排除原因。

锚点类型：

- `csv_cell`：`row` 是含表头的物理行号，从 1 开始；`column` 是表头或从 1 开始的列号。
- `xlsx_cell`：`sheet` 与 A1 `cell`；读取缓存值，不计算公式。
- `json_pointer`：RFC 6901 指针，如 `/events/0/value`。
- `text_line`：从 1 开始的文本行号。
- `file`：核对文件存在及 SHA-256，可将哈希作为 `expected`。
- `pdf_page`、`mat_value`、`agent_read`：仅在 Agent 实际阅读后使用，必须有 `agent_checked: true` 和具体 `note`；脚本将其标为 `agent_checked`，不冒充机械文本匹配。

其他锚点的 `expected` 可省略，此时只验证定位可解析；数值结论应提供 `expected`。`match: contains` 仅用于文本包含，默认精确匹配。数值比较采用 $10^{-12}$ 的相对/绝对容差；趋势和报告异常值采用 $10^{-9}$ 容差。

## 基线与异常规则

```json
{
  "id": "R60",
  "baseline_id": "B60",
  "observation_ids": ["A60", "B60", "C60", "D60"],
  "method": "robust_z",
  "leave_one_out": true,
  "min_n": 3,
  "threshold": 3.5
}
```

`baselines` 中同 id 的 `observation_ids` 定义候选基线。对每个目标，若 `leave_one_out=true`，先剔除目标自身，再计算其余有限定量值的中位数 $\tilde{x}$ 与 MAD：

$$
z_r = \frac{0.6744897501960817(x-\tilde{x})}{\operatorname{MAD}}, \qquad
\operatorname{MAD}=\operatorname{median}(|x_i-\tilde{x}|)
$$

$|z_r|\geq$ 阈值时标记异常。可用基线少于 `min_n` 时不判定；MAD=0 时必须显式给出 `zero_mad_absolute_threshold`，此时仅按 $|\Delta|>$ 该阈值判定，否则记录 `zero_mad_indeterminate`。这些规则是声明式筛查，不自动选择阈值，也不证明原因。

`deliverable.anomalies` 中与规则关联的每条声明必须含 `observation_id`、`rule_id`、`deviation`、`threshold`，有非零 MAD 时还含 `robust_z`。脚本同时拒绝漏报和规则未复算的声明。其他领域特异性异常可不用 `rule_id`，但必须另写方法、阈值和证据。

## 趋势复算

`trend_checks` 的 `observation_ids` 至少两项，`expected_deltas` 长度少一项，对应有序相邻差值。`deliverable.trends` 中相同 `id` 的声明必须含相同 `deltas`。缺读数、饱和值或非有限值不能作为定量趋势端点；应另写不可判定区间。

单组内差值不等于处理效应；涉及对照时分别声明各组趋势和组间可比比率/差值。拐点、平台期和拟合参数若不能由相邻差值表达，须在依据中给出实际算法、区间、参数和不确定性，不得用本脚本未复算的机制检查冒充通过。

## 原因、复核与后续实验

每个原因候选包含：

- `rank` 为正整数且唯一；`status` 为 `supported`、`weakened`、`not_tested` 或 `excluded`。
- `causal_scope` 为 `hypothesis`、`association` 或 `established`。`established` 仅在具有实际直接干预证据并设置 `direct_intervention_evidence: true` 时可用。
- `supporting_evidence` / `excluding_evidence`：每项含 `note`，并用 `observation_id` 或额外来源锚点定位。
- `falsification_test`：能改变该候选可信度的具体观察或操作。
- `verification_step_ids`：至少链接一个实际复核步骤。

复核步骤必须有 `action`、`target`、`expected_disambiguation` 和 `cause_ids`。仅写“检查数据质量”会被拒绝。后续实验必须有变更、对照、重复单位、重复数、读数、判定规则、时间成本、风险及原因链接；重复数少于 3 时需具体理由。建议的重复数不是统计功效保证，正式实验应按任务约束和效应/方差依据论证。
