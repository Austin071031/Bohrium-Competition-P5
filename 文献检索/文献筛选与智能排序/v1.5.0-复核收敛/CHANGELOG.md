# CHANGELOG

## v1.5.0-复核收敛（本次）

- **基线**：整份复制 v1.1.0-判据分层（attempt 145751，本题最高终分 64.6667）。
- **唯一功能改动**：`finalize.build_review_queue` 增加后果分诊。候选仍来自
  v1.1.0 的五个信号；对每个候选逐条试算纳入型 `unknown` 判据改成
  match/mismatch（冲突条目额外试算"已裁定"），用 `tier.assign_tier` /
  `rank.compute_score` / `rank.rank_docs` 在副本上重算，只有改变 core 归属、
  层或排除状态的条目才入队。
- **就地裁定**：无后果的条目不进队列，写入
  `review_effort.resolved_by_rule{count, entries[]}`，每条带
  `doc_id / reason_code / rule / confidence`（high/medium/low，不给数字分）。
- **队列字段**：新增 `impact`（core_flip/tier_flip/exclusion_flip）与
  `impact_detail`；排序改为后果优先，其次工时，最后 `doc_id`。
- **工时口径**：core_flip 1.5 分钟、tier_flip 1.0、exclusion_flip 1.0、
  就地裁定 0；口径写进 `docs/METHOD.md` §11。
- **`review_effort` 扩展**：`candidates_total / impact_breakdown /
  resolved_by_rule / flips_queued / flips_total / queue_share / method`；
  `flips_queued == flips_total` 为硬约束。
- **规模保护**：`records_total > 200` 时改用位置启发式，`method` 记
  `heuristic_large_input`。
- **未改动**（SHA-256 与 v1.1.0 相等）：`run.py`、`tier.py`、`rank.py`、
  `match.py`、`criteria.py`、`profile.py`、`dedup.py`、`conflict.py`、
  `stability.py`、`recheck.py`、`contrast.py`、`normalize.py`、
  `parse_input.py`、`schema/`、`templates/`、`examples/`。
- **验证**：9 个夹具上 `decision/tier/score/rank/criteria_hits` 与 v1.1.0
  逐字段相同；`flips_queued == flips_total` 9/9；队列规模与预计工时在 7/9
  夹具上严格下降；`minimal` 的 `under_limit` 由 false 变 true；
  `selftest.py` PASS 8/8。


## v1.1.0-判据分层（本次）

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