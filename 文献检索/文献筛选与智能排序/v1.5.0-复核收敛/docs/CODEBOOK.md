# 判据手册（CODEBOOK）

本手册定义五层标签的判定条件、边界案例、判据模板与补标规则。与
`scripts/tier.py` 的判定顺序严格一致；字段名与 `result.json` 一致。

## 1. 五层标签

判定顺序从上到下，命中即停：

| 层 | 代码 | 判定条件 | decision | relevance |
| --- | --- | --- | --- | --- |
| 核心证据 | `A_core` | 全部 required 判据 `match`；≥1 条摘要强证据（`strength=strong` 且 `quote_verified`）；无 `title_trap`；无硬排除；画像完整性 > 0 | keep | direct |
| 方法参考 | `B_method` | 干预/方法判据强证据命中，且人群/对象为 mismatch 或 unknown；或 `title_trap` 但摘要证实方法/干预 | keep | indirect |
| 背景资料 | `C_context` | 仅 context/outcome 邻近命中；或 `design=review` 而题目要原始研究 | keep | background |
| 待定 | `E_pending` | 任一 required 判据 `unknown`；或输入冲突未裁定；或 `title_trap` 且人群/对象明确不符；或画像六槽全空 | pending | unknown |
| 排除 | `D_excluded` | 某条 `type=exclude` 判据 `match` 且极性为正；或 `hard=true` 的 scope 人群/对象判据明证不符 | exclude | irrelevant |

关键规则：

- **硬排除只认 E 类判据**（`exclusion_rule` 必须写 E1… 或 `hard:<id>`）。
  范围不符但未写入 exclusion 的，降层不排除，保住召回。
- **排除必须带证据**：`exclusion_rule`、`exclusion_quote`、`exclusion_locator`
  三者齐；写不出证据就不排除。
- **综述 vs 原始研究**：题目要原始研究时 `design=review` 进 C_context；
  题目要证据综合（systematic review / meta-analysis 出现在研究问题或
  study_type 判据）时综述可进 A/B，并在 `reason` 说明问题类型。
- **标题陷阱**：`title_trap` 记录不能进 A 层，最高只能到 B_method。

## 2. 判据模板

```json
{
  "id": "I1",
  "facet": "population|object|intervention|comparison|outcome|time|study_type|context",
  "text": "adults with type 2 diabetes",
  "type": "include|exclude",
  "required": true,
  "hard": false,
  "any_of": ["adults with type 2 diabetes", "T2DM"],
  "source": "case.json#inclusion[0]",
  "verbatim": true,
  "derived": false,
  "confidence": 1.0
}
```

来源优先级与 required 默认值：

1. `annotation_standard/labeling_guide/codebook/screening_rules`：逐条转判据，
   优先级高于 inclusion/exclusion，冲突时以标注标准为准并在 `uncertainty` 记录。
   required=true。
2. `inclusion[]`→I1…、`exclusion[]`→E1…，全部 verbatim。exclusion 每条
   `type=exclude, hard=true`。required=true。
3. `retrieval_scope/pico` 键值对：facet 按键名映射。
   population/object/intervention/study_type 四类 required=true；
   outcome/time/context 三类 required=false（描述性口径，参与分数证据但不作为
   必需门槛；纯年份区间不作判据，只参与 recency 归一）。
4. 研究问题与 task.md：**只在这些行同时含纳入/排除信号词且不是流程指令时**
   推导（`derived=true`，`required=false`，confidence 0.5–0.7）。
5. 没有来源的 facet：不生成判据，`not_stated`，不进 required 集合。

## 3. 边界案例

| 情形 | 处理 |
| --- | --- |
| 只有标题、摘要为空 | 所有判据 unknown（标题命中记 `title_only`，不算 match）；required unknown → E_pending；`missing_metadata` 记 abstract |
| 摘要缺失但标题、年份、DOI 齐全 | 同上，缺什么判什么，不因"缺摘要"一律怎样 |
| 综述 vs 原始研究 | 见 §1 第四条 |
| 预印本/正式版同研究 | 合并为一个 study（preprint_published），canonical 取正式版 |
| 同一研究多篇报道 | 不合并，标 `companion`，互相链 `companion_of` |
| 冲突意见 | 有证据裁定（evidence），仅标签则升级人工（escalated → E_pending） |
| 年份缺失 | 判据层不直接排除；recency=0（给时间窗时）或 0.5（无窗）；`missing_metadata` 记 year |
| 空候选集 | `status=empty`，counts 全 0，退出 0，不编造 |
| 损坏记录（缺 title/DOI） | `record_errors` 一条，其余记录照常筛选 |

## 4. 补标规则

任何人工改判必须：写原文引文（`quote` + `locator`，`quote_verified=true`）、
写入 `change_records`（action=manual_relabel，from/to/reason/locator）、
并更新 `core_set` 与 `counts`。没有引文支撑的改判不生效。

## 5. 复核队列信号

- 排除比例 > 50%：`uncertainty` 记 `high_exclusion_rate`，
  `状态说明.not_completed` 写"排除比例偏高，建议人工抽查 E 类判据"。
- 待定比例 > 40%：记 `high_pending_rate`，检查 required 判据是否过宽。
- 复核队列 > `max(3, 0.15×records_total)`：`not_completed` 提示调整判据/阈值。

## 6. 复核分诊的字段（v1.5.0）

`review_queue[]` 的每个条目沿用 v1.1.0 的
`doc_id / reason_code / open_at / check / if_confirmed / est_minutes`，新增：

| 字段 | 取值 | 含义 |
| --- | --- | --- |
| `impact` | `core_flip` / `tier_flip` / `exclusion_flip` | 该条目被裁定后可能改变的结论类型 |
| `impact_detail` | 字符串 | 一句话："若 <判据=状态/冲突已裁定>：<原层>→<新层>，[进入/退出 core]" |

`review_effort.resolved_by_rule` 是对象 `{count, entries[]}`；每条
`entries[]` 含 `doc_id / reason_code / rule / confidence`：

| `rule` | 含义 |
| --- | --- |
| `no_single_criterion_flip_changes_conclusion` | 任何单条纳入判据的 match/mismatch 都不改变层、判定与 core 归属 |
| `no_local_evidence_can_change_outcome` | 缺摘要/缺标题等：本地快照里没有可补的证据，补查也不改变结论 |
| `score_proximity_only` | borderline 只是分数接近，分层由判据规则决定，未命中判据翻转 |
| `tie_already_resolved` | 切分处同分已由 `k_effective` 扩张全部纳入，无待决问题 |
| `conflict_does_not_change_conclusion` | 输入分歧按任一方裁定都不改变层/判定 |
| `no_conclusion_change` | 其他无后果情形 |
| `heuristic_large_input_no_signal` | 大规模输入的启发式路径未给该条信号 |

`confidence` 只取 `high / medium / low`，不是数字分。
