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

## 6. 判读约定（v1.2.0 判读入环）

评测 Agent 在 `prepare` 与 `finalize` 之间的唯一交付物是
`/app/work/judge/judgments.jsonl`，每行一条记录。约定如下，脚本逐条强制。

### 6.1 三值状态定义

| state | 何时可用 | 是否需要引文 |
| --- | --- | --- |
| `match` | **摘要**里有支持该判据的正面陈述 | 必须有逐字引文 |
| `mismatch` | **摘要**里有相反证据（人群/对象/设计/干预与判据互斥） | 必须有逐字引文 |
| `unknown` | 摘要没说到、说不清、或只有标题证据 | 必须为 `null` |

三条纪律（写进 `BATCHES.md`，是判读质量的全部约束）：

1. **缺证据必 unknown**。摘要没说的不做推断；"可能是 RCT"不是 `match`。
2. **mismatch 需要正面反证**。"没找到"是 `unknown`，不是 `mismatch`。
3. **引文逐字**。从给出的原文复制粘贴，不改写、不翻译、不拼接；拿不准就 `unknown`。

### 6.2 六槽画像取值枚举

| 槽 | 取值 | 说明 |
| --- | --- | --- |
| `population` | 短名词短语或 `unknown` | 摘要里的人群/对象 |
| `design` | `rct/cohort/case_control/cross_sectional/case_report/review/in_vitro/animal/computational/other/unknown` | 研究设计 |
| `intervention` | 短名词短语或 `unknown` | 干预/方法 |
| `outcome` | 短名词短语或 `unknown` | 结局 |
| `year` | 四位整数 | **取记录元数据，不由模型覆盖** |
| `species` | `human/animal/cell/material/unknown` | 物种/材料 |

每个槽写作 `{"value": ..., "quote": ...}`；只给 value 不给 quote 的槽被忽略
（保留关键词值），不会被当作已验证证据。

### 6.3 引文闸门

- 校验 = 标题或摘要原文的空白归一化子串。
- 只命中标题 → 该条降 `unknown` + `title_only`（标题永不构成 match）。
- 都不命中 → 降 `unknown`、记 `quote_rejected` 与原因、引文不进产物。
- 判据缺项 → `unknown`；未知判据 id → 忽略并记录。
- 计数写进 `证据记录.quote_verification` 与 `证据记录.judgment_coverage`。

### 6.4 回退纪律

判读缺失或格式损坏的记录**逐条**回退到 §1–§4 的关键词网格，`judgment_source`
写 `script_fallback`，`状态说明.judgment_fallbacks` 逐条给出原因。回退是
文档化的第一路径，不是"未完成"：`not_completed` 不因回退而增加，`status`
语义与 v1.1.0 一致。`judgment_source` 必须与事实一致，不允许把回退写成 model。

### 6.5 边界案例（判读路径）

| 情形 | 处理 |
| --- | --- |
| 摘要为空 | 全部判据 `unknown`（缺证据必 unknown），记录进 `missing_metadata`，E_pending |
| 标题命中、摘要无 | `unknown` + `title_only`；required 未全命中 → 不进 A 层 |
| 模型给出的判据 id 不在判据表 | 忽略该条并记 `unknown_criterion_ignored:<id>`，不新增判据 |
| 模型给出未知 design 取值 | 忽略该槽，保留关键词画像值 |
| 模型引文是改写句 | 闸门拒掉 → `unknown`，计 `quotes_rejected`，其余判读保留 |
| 判读文件有坏行 | 记 `uncertainty`（`judgment_parse`），坏行对应的记录回退，不中断 |
| 判读行是空的（未填模板） | 记 `judgment_empty` 并回退；空行永远不会被当成"判读了但全 unknown" |
| 同一 `doc_id` 出现两次 | 记 `judgment_duplicate`，按文件名排序先出现的生效，不中断 |
| 判读写在 `judgments.template.jsonl` 里 | 同样被读取；未填的行仍按空行处理 |

## 7. 补全约定与弃权码（v1.4.0）

v1.4.0 在 §1–§6 的三值网格之上加一层**单调补全**：只把 `unknown` 补成有证据的
判定，绝不推翻已定判定。补全来源有两类，产物用 `completion_source` 区分：

| 来源 | `rule_id` 形态 | 触发条件 |
| --- | --- | --- |
| 网格（legacy） | `legacy.<abstract|title>.<facet>` | 确定性匹配，v1.1.0 原样 |
| 语义族 | `pop.age_range` / `design.synonym` / `exclusion.negation` | 命中族规则且 span 逐字可验 |
| Agent 判读 | `model.<facet>` | `--with-judgments` 且引文过闸门 |

### 7.1 三条纪律（对补全同样生效）

1. **缺证据必 unknown**：族规则没命中、span 取不到，就保持 unknown。
2. **mismatch 需正面反证**：只有否定语、设计互斥（原始研究 vs review/in vitro/
   animal）才给 mismatch；「没找到」仍是 unknown。
3. **引文逐字**：`span` 必须是标题/摘要的空白归一化子串；校验不过则该条不补全
   （`no_verbatim_span`）。

### 7.2 单调性

`legacy_state` 记录该判据在网格里的原状态。若原状态已是 `match`/`mismatch`，
补全不得改它；模型判读试图改写时，该意图写进 `completion.monotonic_conflicts[]`
并保留原判定。审计第 2 格独立重放这条规则。

### 7.3 弃权码表

补全弃权时写 `completion.abstentions[] = {criterion_id, code}`，码表见
`METHOD.md §13.4`：`age_range_spans_threshold`、`design_ambiguous`、
`negation_scope_unclear`、`no_verbatim_span`、`criterion_wording_unmapped`、
`legacy_decided`、`version_only`、`exclude_criterion_negation`。
未登记的码视为缺陷（审计第 9 格 FAIL）。

### 7.4 边界案例（补全路径）

| 情形 | 处理 |
| --- | --- |
| 判据是 `adults with hypertension` | 含临床内容，年龄族弃权（`criterion_wording_unmapped`） |
| 摘要只写 `review` 一词 | 设计歧义，弃权（`design_ambiguous`） |
| 摘要写 `children aged 6-12`、判据要 adults | mismatch（跨组，带逐字 span） |
| 摘要写 `aged 17-25`（跨 18 边界） | 弃权（`age_range_spans_threshold`） |
| 排除型判据遇 `were excluded` | 弃权（`exclude_criterion_negation`） |
| 判读引文是改写句 | 闸门拒 → 该判据保持 unknown，转由确定性族补全或留空 |
| 判读想推翻已定 match | 忽略并记 `monotonic_conflicts`，判定不变 |
| 没有 `judgments.json` | 正常 deterministic 模式，不是降级，产物不出现 fallback 字样 |
