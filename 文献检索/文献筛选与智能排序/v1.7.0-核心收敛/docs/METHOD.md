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

短英文词（≤6 字符，如 `rat`、`adult`）按词边界匹配，`ratio`/`adults with`
不会误命中 `rat`/`adult`；domain 判定先看标题的 design 标记（`Systematic
Review and Meta-Analysis` 压过摘要里的 `randomized trials`），再退回摘要。

## 2. 三值匹配（`scripts/match.py`）

每条判据 × 每条记录 = 一个状态：

- `match`：判据短语/同义词在摘要（或画像对应槽）出现，±5 词内无否定。
- `mismatch`：(a) 命中词前 24 字符内否定（not/no/without/非/不/无…，带词
  边界与短窗口，背景句里的 `absence` 不会否掉后文的 `randomly assigned`）；
  (b) 画像槽与判据互斥（判据要 adults，画像 pediatric；判据要随机对照，画像
  review/横断面/病例报告等）；(c) 数值阈值互斥：判据写 `EF <= 40%`、摘要写
  `more than 40%` 时记 mismatch 并附该句引文（`<=`/`<`/`>=`/`>` 与 `40% or
  less`/`40% or more` 六种写法归一后比较）。

纳入型判据只按 `inclusion` / 研究问题本身生成，`retrieval_scope` 只用于生成
检索式，不额外造 required 判据，避免把检索范围当成入选标准。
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
- core set 取排序后**前 k 条中层为 A_core/B_method 的条目**。`E_pending`
  保留 `rank`、留在 `ranked` 与复核队列，但不占核心槽——核心集是用户真正会
  读的优先列表，不是「非排除条目清单」。规则写入 `ranking_rules.core_rule`。
- `k_effective = len(core_set)`；第 k 与第 k+1 同（层，分）时全部纳入，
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
| companion | 作者重叠≥2 + 共享干预词 + 年份差≤3 + 标题相似度≥0.55；或共享试验注册号（NCT/ISRCTN/EUCTR）；或标题带主试验缩写（如 `EMPEROR-Reduced`）且自述为二次分析 | 不合并，互相链 `companion_of` |
| variant | 标题相似度≥0.85 + 同作者 + 同 venue + 年份差≤1 | 合并，canonical 取信息更全者 |

合并只影响计数与排序权重；所有成员都保留在 `candidates[]`。

`unique_studies` 是**研究单元**数，不是去重条数：
`records_total − Σ merged_count(duplicate/preprint_published/variant) −
Σ (members−1)(basis 含 `linked_report` 的 companion 簇)`。同一试验的二次分析
报告与主报告算一个研究；仅作者/主题相近但结论单位不同的 companion 簇仍算
多个研究。

## 8. 稳定性审计（`scripts/stability.py`）

对每个非排除条目重算四变体下的排序与 core 归属。四变体都只改**权重或
unknown 取值**，不改证据本身：

| 变体 | 改动 |
| --- | --- |
| V1 | 权重 coverage 0.55 / evidence 0.20 / design 0.15 / recency 0.05 / metadata 0.05（再归一） |
| V2 | evidence 权重减半，余量并入 coverage（再归一） |
| V3 | recency 权重置 0（其余再归一） |
| V4 | unknown 记 0（严格模式） |

> 早前 V2 是"禁用摘要证据"，结果 16 条里 14 条翻转。那不是稳健性，而是
> "删掉证据会怎样"——任何有摘要的记录都必然翻，审计失去选择性。删掉的
> 证据也无法由人工审回（原文就在那里），所以这类翻转既不可行动也不可信。
> 现在 V2 是真正的证据权重扰动：同一批引文、同一份判据，只换权重。

分层由带引文的判据决定，权重变动不改分层，因此翻转只记 core 进出：
`flips[]` 写变体、原位置、新位置与原因。fragile 进复核队列
（`reason_code=stability`）。`stability_checks` 汇总 checked/fragile/by_doc。

复核队列另有闭合约束：每个 `E_pending` 条目都必须在队列里有一条可指认的
条目，或有一条写明"本地证据无法改变结论"的裁定记录。没有任何判据命中的
待定项（`unknown_criterion`）不计敏感性——单条翻转救不回来——直接入队，
由人工判断主题与设计。

## 9. 复核队列（`scripts/finalize.py`）

入队条件（满足其一）：fragile；冲突未裁定；required 判据 unknown 且缺
摘要/年份/类型；得分距下一层最高分 ≤3（borderline）；core 切分处同分
（cut_tie）。每条给 `open_at`（打开位置）与 `check`（打开看什么）。
目标 `items ≤ max(3, 0.15×records_total)`；超了在 `not_completed` 说明并
提示检查判据/阈值。

## 10. 本地对照（`scripts/contrast.py`）

同批输入两种策略：B0 父版（标题词面重叠×2 + 摘要重叠×1，阈值 0.6/0.3，
仅精确键去重）vs B1 本版全流程。只放可复算计数（title_traps、decision
flips、topk jaccard、duplicates、evidence_coverage、review_items），
明确标注"本地自建对照，不是平台白板"，不做百分比提升声明。

`criterion_anchoring` 是其中唯一逐判据计数的块：`decidable_hits` 数所有
非 unknown 的判据命中，`quoted_and_located` 数其中同时带已验证引文与定位
的条数。B0 的判据判定来自词重叠，没有任何引文，所以 `b0_rate=0.0` 是
结构性的，不是在同一批数据上跑出来的低分。这个比率说明"结论能被第三方
逐条复核"的比例，与 recall/precision 正交——两臂可能选中同一批文献，但
只有一臂的每条结论都能指回原文。