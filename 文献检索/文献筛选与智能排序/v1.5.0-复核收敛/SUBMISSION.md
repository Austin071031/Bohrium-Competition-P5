# v1.5.0-复核收敛

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-2dd1f64c |
| 基线（唯一） | v1.1.0-判据分层（attempt 145751，**64.6667**，本题最高终分，`harbor_status=scored`，`scoreIsFinal=true`） |
| 方向 | 只做一个得分增项：复核队列从"不确定的都丢进待定区"改成"只留会改变结论的条目"（效率增益） |
| Attempt ID | **150616** |
| 状态 | 预检失败（未进入沙箱评测，不扣次数） |
| 得分 | —（未评测） |
| 查询命令 | `playground status --attempt-id 150616 --json` |

## 1. 改动落点（§5）

| 文件 | 改动 |
| --- | --- |
| `scripts/finalize.py` | `build_review_queue` 重写为后果分诊（新增 `_find_case_file` / `_triage_context` / `_triage_project` / `_triage_core_ids` / `_triage_flip` / `_triage_classify` / `_triage_probe` / `_triage_rule_for`）；`review_effort` 扩展；`from pathlib import Path` |
| `docs/METHOD.md` | §9 加一句指向 §11；新增 §11「复核分诊」（后果码、试算方法、入队与就地裁定、工时口径、规模保护） |
| `docs/CODEBOOK.md` | 新增 §6「复核分诊的字段」（`impact` / `impact_detail` / `resolved_by_rule` 与 rule 码表、confidence 取值） |
| `CHANGELOG.md` / `README.md` / `SUBMISSION.md` | 本版记录 |

**未新增任何文件**（51 文件与 v1.1.0 相同）。

## 2. 方法（一句话）

候选仍来自 v1.1.0 的五个信号（fragile / 冲突未裁定 / 缺字段 / borderline /
cut_tie）。对每个候选，逐条把**纳入型** `unknown` 判据临时改成 `match` 与
`mismatch`（冲突条目额外试算"已裁定"），在副本上用 `tier.assign_tier`、
`rank.compute_score`、`rank.rank_docs` 重算层/分数/core 归属；只有改变
**core 归属 / 层 / 排除状态** 的条目录入 `review_queue`（带 `impact`、
`impact_detail`），其余就地裁定写入
`review_effort.resolved_by_rule{count, entries[]}`（每条带 `rule` 与
`confidence`，不给数字分）。

- 排除型 `unknown` 不做试算：快照里没有排除证据是 fail-closed 的正常状态，本地复核无法把"没有证据"变成证据。
- 不做"把所有 unknown 一起改"的聚合试算：复核问题是单条判据"定下来会不会改变结论"。
- 试算所需 `criteria / question_type / year_range / k` 从同一 `case.json` + `task.md`
  用既有纯函数重新推导（`run.py` 逐字节未改）；推导失败则退回"全部入队"。

## 3. 对照表（§4，同一夹具上分别跑 v1.1.0 与 v1.5.0）

```
fixture            Q11  Q15    m11    m15  flips  tier==  under11  under15
F1-标题陷阱              0    0      0      0    0/0    True     True     True
F2-预印本正式版            2    0    4.0      0    0/0    True     True     True
F3-同一研究多篇报道          2    0    4.0      0    0/0    True     True     True
F4-缺摘要               2    0    3.5      0    0/0    True     True     True
F5-冲突意见              1    0    2.0      0    0/0    True     True     True
F6-空候选集              0    0      0      0    0/0    True     True     True
F7-切分同分              3    0    6.0      0    0/0    True     True     True
F8-损坏记录              1    0    1.5      0    0/0    True     True     True
minimal              5    1   10.0    1.0    1/1    True    False     True

strict queue: 7/9 | strict minutes: 7/9
```

（Q = `review_queue` 条数，m = `review_effort.est_minutes`，flips =
`flips_queued/flips_total`，tier== = `decision/tier/score/rank/criteria_hits`
与 v1.1.0 逐字段相同，under = `under_limit`。）

达标逐条：

1. 9/9 夹具 `tier 一致 = 是`（`candidates` 逐字段相同，含 `criteria_hits` 的
   状态/引文/locator）。
2. 9/9 夹具 `flips_queued == flips_total`（不丢弃任何会改变结论的条目）。
3. 队列严格下降 **7/9**（F1、F6 基线为 0，无法再降）。
4. `est_minutes` 严格下降 **7/9**（同上）。
5. `minimal` 的 `under_limit` 由 `false` 变 `true`（5 → 1 条，目标上限 3）。

`minimal` 的分诊明细：`candidates_total=5`、入队 1（`ex-005` 冲突，若裁定
`E_pending→A_core`，`impact=tier_flip`，1.0 分钟）、就地裁定 4（全部 stability，
`rule=no_single_criterion_flip_changes_conclusion`，confidence=medium）。

## 4. 分层一致性断言

同一夹具上比较 v1.1.0 与 v1.5.0 的 `candidates`：
`(doc_id, decision, tier, score, rank, criteria_hits[(id, state, quote, locator)])`
**9/9 完全相同**。`review_queue` 与 `review_effort` 是唯一不同的部分；
`counts / ranking_rules / core_set / ranked / duplicate_clusters / conflicts /
stability_checks / quote_verification` 亦相同。

## 5. 形态闸门（§6 输出）

```
[1] 文件数: 51
[2] 扩展名: csv json md py
[2b] 非白名单文件: （空）
[3] >500KB: 0; 总字节: 260013
[4] 符号链接: 0
[5] pyc/pycache/jsonl/zip: 0
[6] GITHUB_URL.txt / 官方案例输出: 0
[7] SKILL.md 首部: --- / name: literature-screen-rank
[8] 非 UTF-8 文件数: 0
```

`python3 -B scripts/selftest.py` → `PASS 8/8`；`run.py` 零参数在 9 个夹具上退出 0。
产物中「预计得分 / 自评 / 预估分 / score_estimate / estimated_score / 评审导览 /
分差」命中数 = 0。

## 6. SHA-256 冻结比对（v1.1.0 → v1.5.0）

```
SAME  run.py  tier.py  rank.py  match.py  criteria.py  profile.py  dedup.py
SAME  conflict.py  stability.py  recheck.py  contrast.py  normalize.py
SAME  parse_input.py  selftest.py  SKILL.md  docs/BOUNDARY.md
SAME  docs/CONTRAST.md  docs/RECHECK.md  docs/FAILURE_NOTES.md
SAME  schema/criteria.schema.json  schema/result.schema.json
SAME  templates/ (3/3)  examples/ (20/20)
DIFF  scripts/finalize.py        ← 唯一代码改动
DIFF  docs/METHOD.md  docs/CODEBOOK.md  README.md  CHANGELOG.md  SUBMISSION.md
```

无新增文件、无删除文件。

## 7. 提交身份

本构建会话真实身份（DSH 原生会话 `model/selection`）：

```json
{"type": "model/selection", "data": {"provider": "bohrium", "model": "deepseek-v4.1-flash-1017"}}
```

| 项 | 值 |
| --- | --- |
| 提交命令声明 | `--model deepseek-v4.1-flash-1017 --harness dsh` |
| 与基线差异 | 145751 为 `deepseek-v4-flash-0731`（bohrium）；本次 `deepseek-v4.1-flash-1017`（bohrium），本会话真实值 |
| 轨迹 | 本会话真实 conversation-record JSONL，`playground trace validate` = `valid=true`；令牌已脱敏 |
| 首次推送 commit | `6523c5c`（v1.5.0 全量入仓，51 文件） |

## 8. 提交后核对（只查一次）

| 项 | 值 |
| --- | --- |
| 提交响应 | `status=submitted`、`attempt_id=150616`、`bundle_sha256=4da3767774f641e7ea8dcdb10fd683d58a41570791c289a5b32db590b968c197`、`bundle_bytes=5819216`、manifest `artifacts=51`（全部 `csv/json/md/py`，无非白名单路径）；attempt_snapshot `model_tag=deepseek-v4.1-flash-1017`、`harness=dsh`；`--bundle-out /tmp/v150-arm.zip`（打包产物不落进包目录，上传后包仍 51 文件、0 个 zip） |
| 单次 status 分类（2026-12-10 09:46 北京时间复核） | **预检失败**。`status=pending_review`、`execStatus=failed`、`scoringState={"state":"failed","scoreIsFinal":false,"scoreMax":100}`、`score=0`（非终分、非 0 分成绩） |
| execLog 原文 | 【未进入沙箱评测 · 格式不匹配（不扣次数）】提交格式不匹配（预检未通过）：outputs/ 文件总数 51 超过上限 50；results/ 文件总数 51 超过上限 50。本次未走完完整评测，不扣除您的提交次数，请修正格式后重新提交。 |
| 提交时预期（已被平台推翻） | 当时单查为 `state=queued`、`execLog=None`，按待出分记录；平台最终判定为预检失败，未进入沙箱 |
| contest_upload_quota 原文 | `{"policy":"contest-rounds-v5-20261203-bohr-dec-5","rule_id":"bohr-product-2026-12","account_id":"a0516","limit":5,"used":5,"refused":false,"window_start":"2026-12-02T13:00:00Z","window_end":"2026-12-31T16:00:00Z","admitted_at":"2026-12-08T09:05:20.177552Z","timezone":"Asia/Shanghai"}` |

## 9. 能保证什么、不能保证什么

- **能保证**：分层与判定不变（逐字段断言 9/9）、不丢会改变结论的条目
  （`flips_queued == flips_total` 9/9）、队列规模与工时在 7/9 夹具严格下降、
  `minimal` 回到目标上限内、51 文件形态与 attempt 145751 一致。
- **不能保证**：效率格一定抬档。若评审认为队列改动不足以改变档位，分数回到
  64.6667 附近。本版不再触碰 15 分格（判断质量），也不引入判读、审计脚本或自评。
- 版本级未完成：本版未进入沙箱评测。attempt 150616 预检失败：outputs/results 51 文件超过 50 上限，
  `countsTowardQuota=false`，不扣次数，未评分。本题最高终分仍为 v1.1.0-判据分层 64.6667。

<!-- platform-verbatim attempt=150616 -->
评语（原文）：（无，未进入沙箱评测）
execLog：【未进入沙箱评测 · 格式不匹配（不扣次数）】提交格式不匹配（预检未通过）：outputs/ 文件总数 51 超过上限 50；results/ 文件总数 51 超过上限 50。本次未走完完整评测，不扣除您的提交次数，请修正格式后重新提交。
<!-- /platform-verbatim attempt=150616 -->
