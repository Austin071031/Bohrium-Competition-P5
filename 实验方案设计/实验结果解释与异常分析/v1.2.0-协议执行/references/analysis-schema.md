# 分析账结构

`analysis.json` 是 Agent 根据实际输入填写的科学判断与声明式复算配置。示例仅说明结构，不能复制为正式答案。

## 顶层字段

| 字段 | 要求 |
|---|---|
| `case_id` | 与 `case.json` 完全一致 |
| `requested_status` | `complete` 或 `partial`；脚本只会保持或降级 |
| `deliverable` | 含原 `output_contract` 每个字段的同名键；结果投影到顶层 |
| `coverage` | 全量对象的期望数、已解释数、口径、依据与未解决项 |
| `sources` | 实际使用的输入路径及用途；路径必须存在，哈希见输入盘点 |
| `uncertainty` | 具体残余限制，不写泛化免责 |
| `change_records` | 版本、变更和原因 |
| `design` | `hypotheses`、`variables`、`controls`、`parameters`、`resources`、`time_cost`、`risks`、`confirmation_items` |
| `observations` | 来源值绑定的原子读数或带推导说明的派生值 |
| `baselines` | 异常规则的候选比较集合 |
| `anomaly_rules` | 可复算的留一法稳健异常规则 |
| `trend_checks` | 有序观察与预期连续差值 |
| `paired_checks` | 同划分/同条件下的成对观察差值 |
| `protocol_runs` | 可选；显式计算协议的配置、manifest、预测/分数路径及完整性要求 |
| `cause_candidates` | 排序后的可证伪候选 |
| `verification_steps` | 第二个人可执行的复核动作 |
| `followup_experiments` | 与原因候选链接的判别实验或计算复跑 |

`output_contract` 支持对象、字符串数组、含 `name` 的对象数组，或仅含 `fields` 的包装对象。`case_id` 是保留字段，不应在合同内重复声明。`complete` 必须至少有一项覆盖对账及一项趋势或配对复算；仅把合同字段填成非空文本不等于完成。存在解析失败输入时不得请求 `complete`。

`deliverable` 中的原因、复核、后续实验及设计字段必须是相应已审计记录的一致投影：可以省略细节，但不能增加未审计对象、改变数值/状态或替换结论；列表长度和顺序保持一致。

## 覆盖对账

```json
{
  "id": "split_estimator_cells",
  "expected": 10,
  "accounted": 10,
  "unit": "split×estimator combinations",
  "basis": "任务给定的 5 个 split 与 2 个 estimator 的笛卡尔积；每个组合恰有一个派生分数观察。",
  "unresolved": []
}
```

`expected` 和 `accounted` 为非负整数，二者必须一致；`unit` 和 `basis` 必填。解析失败、排除和未映射对象不能只从分母删除，应在 `basis` 和 `unresolved` 说明；`complete` 不允许未解决项。数量必须来自实际任务和输入，不得用本题披露的 197、5×2 或 12 代替读取。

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

`status` 为 `measured`、`missing`、`saturated`、`above_range` 或 `below_range`。只有有限数值的 `measured` 进入基线、趋势和配对计算；其他状态保留报告限值或空值并明确排除原因。

非派生的 `measured` 观察，`value` 必须与至少一个数值锚点的实际读取值一致。仅让锚点自身的 `expected` 通过而给观察写另一个数会被拒绝。派生观察使用：

```json
{
  "id": "split1_estimatorA_accuracy",
  "metric": "accuracy",
  "unit": "fraction",
  "value": 0.9,
  "status": "measured",
  "derived": true,
  "derivation": "按 task.md 的 split1 测试索引与实际预测计算：正确数/测试样本数；运行记录见 change_records。",
  "evidence": [
    {"kind": "text_line", "path": "task.md", "line": 18, "match": "contains", "expected": "split1"}
  ]
}
```

派生值仍须真实计算，不能用 `derived` 绕过来源或捏造运行。锚点类型：

- `csv_cell`：`row` 是含表头的物理行号，从 1 开始；`column` 是表头或从 1 开始的列号。
- `xlsx_cell`：`sheet` 与 A1 `cell`；读取缓存值，不计算公式。
- `json_pointer`：RFC 6901 指针，如 `/events/0/value`。
- `text_line`：从 1 开始的输入文本行号。
- `work_text_line`：`path` 填原输入/PDF 相对路径，`extracted_path` 填 `/app/work` 内的提取文本，`line` 为从 1 开始的行号；路径逃逸会被拒绝。
- `work_csv_cell`：`path` 填原输入相对路径，`extracted_path` 填 `/app/work` 内实际生成的 CSV，`row` 为排除表头后的数据行号，`column` 为列名。用于绑定协议执行器生成的派生分数；篡改单元格后核对失败。
- `file`：核对文件存在及 SHA-256，可将哈希作为 `expected`。
- `pdf_page`、`mat_value`、`agent_read`：仅在 Agent 实际阅读后使用，必须有 `agent_checked: true` 和具体 `note`；脚本标为 `agent_checked`，不冒充机械文本匹配。

其他锚点的 `expected` 可省略，此时只验证定位可解析；数值结论应提供 `expected`。`match: contains` 仅用于文本包含，默认精确匹配。数值比较采用 $10^{-12}$ 的相对/绝对容差；趋势、配对差和报告异常值采用 $10^{-9}$ 容差。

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

`baselines` 中同 id 的 `observation_ids` 定义候选基线。基线及目标 ID 必须唯一且已声明，基线与目标必须共享同一指标和单位。非 `measured` 基线成员不参与数值计算。默认 `leave_one_out=true`；对每个目标先剔除自身，再计算其余可用测量值的中位数 $\tilde{x}$ 与 MAD：

$$
z_r = \frac{0.6744897501960817(x-\tilde{x})}{\operatorname{MAD}}, \qquad
\operatorname{MAD}=\operatorname{median}(|x_i-\tilde{x}|)
$$

$|z_r|\geq$ 阈值时标记异常。可用基线少于 `min_n` 时不判定；MAD=0 时必须显式给出 `zero_mad_absolute_threshold`，此时仅按 $|\Delta|>$ 该绝对阈值判定，否则记录 `zero_mad_indeterminate`。零 MAD 分支的报告和声明阈值使用该绝对阈值，而非稳健 z 阈值。规则只用于声明式筛查，不自动选择阈值或证明原因。

`deliverable.anomalies` 中与规则关联的每条声明必须含 `observation_id`、`rule_id`、`deviation`、`threshold`，有非零 MAD 时还含 `robust_z`。脚本拒绝漏报和未复算声明。其他领域特异性异常可不用 `rule_id`，但必须有已声明 `observation_id`、`method`、`threshold` 和 `interpretation`。

完整检查且无异常时，允许空数组，或使用唯一 `none_detected` 记录：

```json
{"id":"NONE_DETECTED","status":"none_detected","method":"实际筛查规则与阈值","scope":"全部已覆盖对象及限制"}
```

该记录不能与任何其他异常或复算异常并存，且至少有一条确定的定量筛查判定；基线不足、零 MAD 未给绝对阈值或其他不可判定记录存在时，不能声明 `none_detected`。

## 趋势与同划分配对复算

`trend_checks` 的 `observation_ids` 至少两项，`expected_deltas` 长度少一项，对应有序相邻差值。`deliverable.trends` 中相同 `id` 的声明必须含相同 `deltas`。缺读数、饱和值或非有限值不能作为定量趋势端点。

单组内差值不等于处理效应；涉及对照时分别声明各组趋势和组间可比差值。拐点、平台期和拟合参数若不能由相邻差值表达，须给出实际算法、区间、参数和不确定性，不得用未复算的机制检查冒充通过。

Iris 等多划分计算实验使用 `paired_checks`，每个差值对应相同 split/seed 下的两个估计器：

```json
{
  "pair_id": "split1_A_minus_B",
  "claim_id": "paired_A_minus_B",
  "left_observation_id": "split1_A_accuracy",
  "right_observation_id": "split1_B_accuracy",
  "expected_delta": 0.03333333333333333,
  "scale": 1.0
}
```

复算定义为 $\Delta=\text{left}-\text{right}\times\text{scale}$。同一 `claim_id` 的差值按 `paired_checks` 顺序组成 `deliverable.trends` 中该趋势的 `deltas`。成对观察必须同指标、同单位，不能是同一观察或重复声明的同一观察对；只要声明了 `entity`、`batch`、`channel`、`split` 或 `seed`，两侧就必须同时声明且相等。`scale` 默认 1，仅在明确换算时使用。5 个 split×2 个估计器应有 10 个组合观察和 5 个同划分配对，而不是把 10 个分数混入同一基线。

Iris 执行器的 fragment 还声明一个 `protocol_runs` 记录：`id/kind/config_path/manifest_path/predictions_path/scores_path`。相应观察与配对用 `protocol_run_id` 关联。审计器核对当前配置、原数据、预测和分数哈希，并要求 10 个唯一 split×estimator 观察及 5 个唯一 split 配对；coverage 的自报数字不能替代实际记录。verify 在独立工作目录重跑该协议并比较 predictions/scores。

## 原因、复核与后续实验

每个原因候选包含：

- `rank` 为正整数且唯一；`status` 为 `supported`、`weakened`、`not_tested` 或 `excluded`。
- `causal_scope` 为 `hypothesis`、`association` 或 `established`。`established` 仅在具有实际直接干预证据并设置 `direct_intervention_evidence: true` 时可用。
- `supporting_evidence` / `excluding_evidence`：每项含 `note`，并用 `observation_id` 或额外来源锚点定位。
- `falsification_test`：能改变该候选可信度的具体观察或操作。
- `verification_step_ids`：至少链接一个实际复核步骤。

复核步骤必须有 `action`、`target`、`expected_disambiguation` 和 `cause_ids`，并与原因的 `verification_step_ids` 双向一致。仅写“检查数据质量”会被拒绝。后续实验必须有变更、对照、重复单位、重复数、读数、判定规则、时间成本、风险及原因链接；重复数少于 3 时需具体理由。计算实验的后续动作应是协议核对、独立划分/种子或复跑，不虚构湿实验。建议的重复数不是统计功效保证，正式实验应按任务约束和效应/方差依据论证。
