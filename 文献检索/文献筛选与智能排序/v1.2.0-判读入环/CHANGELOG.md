# CHANGELOG

## v1.2.0-判读入环（本次）

- **判读入环**：新增 `scripts/judge_io.py` 与 `run.py prepare|finalize` 两阶段协议。
  `prepare` 落一份完整回退产物并生成判读输入包（`records.jsonl` /
  `judgments.template.jsonl` / `BATCHES.md`，每批 ≤8 条、按关键词初排、附完整
  标题摘要与输出契约）；评测 Agent 只写 `judge/judgments.jsonl`；`finalize`
  读判读、过闸门、确定性组装。无子命令 = 两段连跑（全回退）。
- **引文闸门（fail-closed）**：`match.hits_from_judgment` 把判读映射成与关键词
  网格同构的 `criteria_hits`。`match`/`mismatch` 必须带**摘要**逐字引文；只命中
  标题记 `unknown + title_only`；改写或原文不存在的引文被拒、该条降 `unknown`、
  记 `quote_rejected` 与原因，引文不进产物。闸门拒掉的条目不可能参与分层。
- **逐条回退**：判读缺失/损坏的记录逐条回退到 v1.1.0 关键词网格，
  `judgment_source=script_fallback`；`状态说明.judgment_fallbacks` 逐条给原因。
  回退不写进 `not_completed`，`status` 语义与 v1.1.0 一致。9 个夹具逐字段比对
  证明回退产物与 v1.1.0 等价（除新增字段）。
- **新增字段**：`candidates[].judgment_source` / `evidence_flags`、
  `证据记录.judgment_coverage`、`summary.judgments_model/judgments_fallback/
  quotes_rejected/judge_records/judge_batches`、`contrast.b2_model`、
  `状态说明.judgment_fallbacks`。其余字段、键名、恒等式、枚举值与 v1.1.0 一致。
- **对照升级**：`contrast` 从 B0/B1 两列扩成 B0（父版词面）/ B1（确定性关键词
  网格）/ B2（判读入环）；`b2_model` 只统计被判读记录上 B2 与 B1 的判定差异。
- **夹具**：新增 `examples/judge/` 两份预写判读（标 EXAMPLE）——F9 幻觉引文
  （闸门拒掉改写句，`quotes_rejected=1`，其余判读保留）、F10 模型纠标题陷阱
  （语义判读推翻标题误命中，`b2_model` 记到一次 pending→keep 翻转）。
  `selftest.py` 从 PASS 8/8 扩到 **PASS 10/10**，并对全部夹具断言两跑字节一致、
  recheck PASS、回退标记。
- **未改动**：`tier.py` / `rank.py` / `dedup.py` / `conflict.py` / `stability.py` /
  `recheck.py` / `profile.py` / `criteria.py` / `normalize.py` / `parse_input.py`
  逐字节保留；下游只换判据状态来源，分层、打分、去重、稳定性、复核一行未改。
  `conflict.py` 的 `CONFLICT_SEQ` 由 `run.py` 每阶段重置，保证"两段连跑"与
  "两次单独调用"编号一致。

## v1.1.0-判据分层

- **判据分层**：把 v1.0.0-探针的"标题加权词面重叠"排序器替换为三值判据网格
  （match/mismatch/unknown）。每条判据对每条候选输出原文引文与定位，标题命中
  而无摘要佐证记 `unknown + title_only`，`title_trap` 记录不能进核心证据层。
- **结构化画像**：population/design/intervention/outcome/year/species 六槽，
  摘要优先、标题兜底，每槽带证据句。
- **硬闸门五层**：核心证据 A_core / 方法参考 B_method / 背景资料 C_context /
  待定 E_pending / 排除 D_excluded；硬排除只认 E 类判据，范围不符降层不排除。
- **可解释排序**：分层优先 + 可分解分数（coverage/evidence/design/recency/
  metadata）+ k + 平局与切分规则，全部可复算。
- **版本族合并**：duplicate / preprint_published / variant / companion 四种
  关系分开处理，合并只影响计数，不丢条目。
- **冲突裁定**：输入意见分歧按证据裁定或升级人工，写 `conflicts[]`。
- **稳定性审计**：V1–V4 四组扰动重算分层与 core 归属，fragile 进复核队列。
- **独立复核**：`recheck.py` 只读 result.json + 输入还原分数、分层、引文与
  计数；`selftest.py` 对 8 个失效模式夹具断言并校验两跑字节一致。
- **本地对照**：`contrast.py` 同批输入跑父版 B0 与全流程 B1，输出可复算差异
  计数（本地自建，非平台白板）。

## v1.0.0-探针

- 新增最小可运行骨架 `literature-screen-rank`：一条 `python3 scripts/run.py`
  完成输入分类、标识符机械修复与重复簇归并、全记录筛选排序、交付核验和契约
  预填，并在 `/app/output/result.json` 落盘。
- 筛选只依据本地候选和题面研究问题的词面重叠；摘要缺失与输入中的意见冲突
  记为待定，不编造人工复核，也不发起在线检索。
- 附带标明为示例的 `examples/minimal` 夹具，不是正式案例答案。