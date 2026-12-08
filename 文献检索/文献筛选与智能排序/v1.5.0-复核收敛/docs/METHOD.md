# 方法（METHOD.md）

本文档描述本版本的方法，与 `scripts/` 各模块一一对应。所有阈值都是代码
常量，评审可在 `result.json` 与源码中复算。

## 1. 文献画像六槽（`scripts/profile.py`）

每条记录先抽六个槽，再谈判据比对：

| 槽 | 输出 | 抽取 |
| --- | --- | --- |
| population | `text/terms/evidence/locator` | 摘要优先，标题兜底 |
| design | `value: rct/cohort/case_control/cross_sectional/case_report/review/in_vitro/animal/computational/other/unknown` | 摘要优先（带否定意识），标题兜底 |
| intervention | `terms[]`（≤8） | 药物/治疗/方法模式 + 命名短语 |
| outcome | `terms[]`（≤6） | outcome 词表 |
| year | 四位整数或 null | 正则提取，不猜 |
| species | human/animal/cell/material/unknown | 摘要优先 |

`profile_completeness = 填满槽数 / 6`。六槽全空（只有标题）→ 待定、不进
core set。

## 2. 三值匹配（`scripts/match.py`）

每条判据 × 每条记录 = 一个状态：

- `match`：判据短语/同义词在摘要（或画像对应槽）出现，±5 词内无否定。
- `mismatch`：(a) 命中词附近否定（not/no/without/非/不/无…）；(b) 画像槽
  与判据互斥（判据要 adults，画像 pediatric；判据要随机对照，画像
  review/横断面/病例报告等）。
- `unknown`：摘要与标题都无可判定证据，或关键字段缺失。
  **标题命中、摘要没有，记 unknown + `title_only`，绝不记 match。**

短语匹配是有界启发式：多词短语允许词间至多 2 个插入词（"randomized trials"
匹配 "randomized controlled trial"），单/复数变体自动展开；中文用二元字组。
每条 match/mismatch 写原文引文与定位（`<文件>#<JSON指针>.<字段>#chars=a-b`），
写入后立即校验 `quote` 是所指向字段的子串；失败记 `quote_verified=false`
并把该判据降为 unknown。

**标题陷阱（title_trap）**：required 的 population/object/study_type 判据
标题命中，而同一 facet 摘要给出 mismatch 或 unknown → `title_trap=true`，
附摘要反证引文；此类记录不进 A 层。

## 3. 分层（`scripts/tier.py`）

判定顺序与规则见 `CODEBOOK.md` §1。核心原则：**硬排除只认 E 类判据；三值
网格决定分层；分数只做层内排序。**

## 4. 层内分数（`scripts/rank.py`）

```
score = 100 × (0.45·coverage + 0.25·evidence + 0.15·design + 0.10·recency + 0.05·metadata)
```

- `coverage`：required 判据加权命中，match=1 / unknown=0.35 / mismatch=0；
  权重 population 3、object 3、intervention 3、study_type 2、outcome 2、
  time 1、context 1；按存在的 required 判据归一。
- `evidence`：`min(1, strong/3)×0.7 + 0.3×[有任意已验证引文]`。
- `design`：RCT 1.0、cohort 0.85、case_control 0.70、cross_sectional 0.60、
  case report 0.45、review 0.35（要原始研究的问题；要证据综合时 review 0.9）、
  other 0.50、unknown 0.40。
- `recency`：给了时间范围时按年份线性归一（无年份=0）；没给时 0.5。
- `metadata`：doi 格式有效 / year / venue / authors 四项各 0.25。

分数保留两位小数；`score_parts` 逐项写入，评审可复算。

## 5. k 与 core set

- `k`：案例字段 `k/top_k/expected_top_k/core_size`；没有则
  `k = min(10, 非排除条目数)`。
- 排序键：先层（A>B>C>E>D），再分数降序；D 层 `rank=null`。
- core set 取排序后前 k 条；第 k 与第 k+1 同（层，分）时全部纳入，
  `k_effective` 增长、`cut_splits_tie=true`。

## 6. 平局（`tie_group`）

同（层，分）依次比较：① 已验证强引文条数降序；② design 分降序；③ 年份新者
优先；④ `doc_id` 字典序。每组同分写 `tie_group`（成员、切分位置、最终顺序），
保证第二个人复算得到同一顺序。

## 7. 版本族（`scripts/dedup.py`）

| 关系 | 判定 | 处理 |
| --- | --- | --- |
| duplicate | DOI 相同，或 标题键+第一作者+年份 全同 | 合并，canonical 取元数据更全者 |
| preprint_published | 标题相似度≥0.92 + 作者重叠≥1 + 一方为预印本服务器 + 年份差≤2 | 合并为一个 study，canonical 取正式版 |
| companion | 作者重叠≥2 + 共享干预词 + 年份差≤3 + 标题相似度≥0.55 | 不合并，互相链 `companion_of` |
| variant | 标题相似度≥0.85 + 同作者 + 同 venue + 年份差≤1 | 合并，canonical 取信息更全者 |

合并只影响计数（`unique_studies = records_total − Σ merged_count`）与排序
权重；所有成员都保留在 `candidates[]`。

## 8. 稳定性审计（`scripts/stability.py`）

对每个非排除条目重算四变体下的分层与 core 归属：

| 变体 | 改动 |
| --- | --- |
| V1 | 权重 coverage 0.55 / evidence 0.20 / design 0.15 / recency 0.05 / metadata 0.05（再归一） |
| V2 | 人群/对象/研究类型三类判据只用标题证据（摘要证据禁用） |
| V3 | recency 权重置 0（其余再归一） |
| V4 | unknown 记 0（严格模式） |

> V2 的操作化说明：若把"摘要证据禁用"理解为对所有 facet 生效，任何由摘要
> 支撑的记录都会无条件翻转，审计失去选择性。题目点名的失效模式是"标题
> 关键词靠前/研究对象与方法不匹配"，因此 V2 只对筛选关键三类
> （population/object/study_type）禁用摘要证据——这恰好量化"换一批候选后
> 分层是否还成立"里最脆弱的环节。

任一变体导致层变化或 core 进出 → `stability=fragile`，写 `flips[]`
（变体、原层、新层、原因）；fragile 全部进复核队列（`reason_code=stability`）。
`stability_checks` 汇总 checked/fragile/by_doc。

## 9. 复核队列（`scripts/finalize.py`）

入队条件（满足其一）：fragile；冲突未裁定；required 判据 unknown 且缺
摘要/年份/类型；得分距下一层最高分 ≤3（borderline）；core 切分处同分
（cut_tie）。每条给 `open_at`（打开位置）与 `check`（打开看什么）。
目标 `items ≤ max(3, 0.15×records_total)`；超了在 `not_completed` 说明并
提示检查判据/阈值。v1.5.0 在入队前加了一层后果分诊（见 §11）：信号先进候选
集合，只有敏感性试算证明"裁定会改变结论"的条目才真正入队。

## 10. 本地对照（`scripts/contrast.py`）

同批输入两种策略：B0 父版（标题词面重叠×2 + 摘要重叠×1，阈值 0.6/0.3，
仅精确键去重）vs B1 本版全流程。只放可复算计数（title_traps、decision
flips、topk jaccard、duplicates、evidence_coverage、review_items），
明确标注"本地自建对照，不是平台白板"，不做百分比提升声明。

---

## 11. 复核分诊（v1.5.0，`finalize.build_review_queue`）

目标：让复核队列只保留**会改变结论**的条目，把"证据完整、裁定也不改变结论"的
条目就地裁定并留痕，而不是一律丢进待定区。

### 11.1 候选与后果码

先按 v1.1.0 的五个信号收集候选（fragile / 冲突未裁定 / 缺字段 / borderline /
cut_tie），再对每个候选做敏感性试算，得出后果码：

| 后果码 | 判据 |
| --- | --- |
| `core_flip` | 该记录进入或退出 core 集合（按 `k` 与平局规则重排后） |
| `tier_flip` | 该记录的层或 keep/pending 判定发生变化（D 层进出单列为 `exclusion_flip`） |
| `exclusion_flip` | 该记录由 `D_excluded` 变为非排除，或反之 |
| `none` | 以上都不变 → 不入队，就地裁定 |

### 11.2 试算方法（在副本上重跑既有纯函数）

对候选记录的每个**纳入型** `unknown` 判据，各做一次单判据试算：

1. 复制 `record_result`，把该判据置为 `match`（再置为 `mismatch`），清空引文；
   用 `match._title_traps_from_hits` 重算标题陷阱；
2. 用 `tier.assign_tier` 重算层，用 `rank.compute_score` 重算分数；
3. 用 `rank.rank_docs` 在整批副本上重排，比较 core 归属；
4. 冲突条目额外试算"冲突已裁定"（`unresolved_conflict=False`）。

不使用"把所有 unknown 一起改成 match/mismatch"的聚合试算：复核问题是**单条**
"这条判据定下来会不会改变结论"，聚合只是上界，不是可执行的复核动作。

排除型 `unknown` 不做试算：快照里没有排除证据是 fail-closed 的正常状态
（"没有东西排除它"），本地复核无法把"没有证据"变成证据。

试算用的 `criteria / question_type / year_range / k` 从同一 `case.json` + `task.md`
用 `criteria.extract_criteria`、`criteria.question_wants_synthesis`、
`rank.choose_k` 重新推导（`run.py` 未改动，不向它传新参数）。推导失败时退回
"全部入队"，绝不因为内部错误丢条目。

### 11.3 入队与就地裁定

- 后果码非 `none`：入队，沿用 `doc_id / reason_code / open_at / check /
  if_confirmed / est_minutes`，并新增 `impact`（后果码）与 `impact_detail`
  （一句话写清"若……则……"）。
- 后果码 `none`：写入 `review_effort.resolved_by_rule.entries[]`，含
  `doc_id / reason_code / rule / confidence`；不给数字分。

排序：`impact` 权重（`core_flip` → `tier_flip` → `exclusion_flip`）→
`est_minutes` 升序 → `doc_id`。

### 11.4 工时口径

| 条目 | 分钟 | 依据 |
| --- | --- | --- |
| `core_flip` | 1.5 | 需比对完整判据证据，涉及 k 切分 |
| `tier_flip` | 1.0 | 只需确认边界判据 |
| `exclusion_flip` | 1.0 | 只需确认排除依据 |
| 就地裁定 | 0 | 已有规则，无需人工 |

`review_effort` 在原字段（`items / est_minutes / pct_of_records / target_limit /
under_limit`）之外新增：`candidates_total`（分诊前候选数）、`impact_breakdown`、
`resolved_by_rule{count, entries}`、`flips_queued`、`flips_total`（两者相等：
不丢弃任何会改变结论的条目）、`queue_share`、`method`
（`exact_sensitivity` / `heuristic_large_input`）。

### 11.5 规模保护

`records_total > 200` 时不做全量试算，改用位置启发式（`rank` 在 `k±1` 内、
`D_excluded`、或 `A_core`），并在 `method` 注明 `heuristic_large_input`。
