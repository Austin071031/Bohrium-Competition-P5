# v1.2.0-窗口语义

| 项 | 值 |
| --- | --- |
| 挑战 ID | `challenge-1e85736f` |
| 赛道 / 题目 | 文献检索 / 最新文献发现与追踪 |
| Attempt ID | 149193（2026-12-07T02:59:33+00:00 创建，北京时间 10:59） |
| 方向 | 在 v1.1.0 的窗口/水位链路上修掉六处在真实案例上会直接判错或自伤的设计；增量与投递彻底分离、按来源取发表日期、关系边并链、撤稿通知回链、窗口来源扩展到 task.md、产物单次原子写且固定四槽 |
| 归因父版本（唯一已出分） | v1.0.0-探针，attempt 137632，终分 68（`harbor_status=scored`、`scoreIsFinal=true`、`state=final`、`harbor_errors=0`） |
| 代码底稿 | v1.1.0-水位链路，attempt 148318，`evaluation_error`，**从未被评测**（见下节） |
| 一条运行命令 | `python3 /skills/weekly-skill/scripts/run.py` |
| 复核命令 | `python3 /skills/weekly-skill/scripts/run.py --verify` |
| frontmatter name | `latest-literature-tracking`（不变） |
| 领取 GitHub 附加分 | 否（仓库保持私有，不写 `GITHUB_URL.txt`，不改可见性） |
| 提交身份 | `--model deepseek-v4.1-flash-1017 --harness dsh` |
| 状态 | evaluation_error（`resultsJson.harbor_status=evaluation_error`、`non_scored_subtype=evaluation_error`、`scoringState.state=failed`、`scoreIsFinal=false`、`status=pending_review`；外层 `score: 0` 不计为 0 分） |
| 得分 | evaluation_error（未形成分数） |
| 查询命令 | `playground status --attempt-id 149193 --json` |

## 0. 第二次（148318）为什么没有分数

把 148318 的平台字段照实摆出来，不用「包被判不合格」解释：

| 字段 | 值 |
| --- | --- |
| `execLog` 首段 | `STANDALONE_INGRESS … "canonical_path": "/app/submission", "copied": true, "files": 16` |
| 失败行 | `Standalone evaluation failed: JudgeUnavailable` |
| verifier | `return_code=1`、`timed_out=False` |
| `resultsJson` | `harbor_status=evaluation_error`、`harbor_reward=null`、`harbor_score=null`、`harbor_errors=0` |
| `scoringState` | `state=failed`、`scoreIsFinal=false` |
| `execStatus` | `failed`；`status=pending_review`；外层 `score: 0`（不计为 0 分） |

读法：包**已经被接收并复制到位**（`copied: true`、`files: 16`），预检、解包、入站都没被拒；
`harbor_errors=0` 说明 Harbor 侧没有报出与包内容相关的错误。失败发生在下一步——判官没有
启动（`JudgeUnavailable`）。这是评测服务不可用，不是 Skill 被判不合格，也不是文件数或
格式问题。因此 148318 在归因表里仍记为「还没碰过」，不是「涨分」，也不是「碰过但没涨」。

同期旁证（同账号 12-06 晚记录，不改结论）：16:42 的 148315 与 17:03 的 148318 两条都停在
同一句 `JudgeUnavailable`、`harbor_errors` 均为 0；17:19 的 148320 正常出分 52.3333。故障
窗内随机命中，不是账号或本题配置整体失效。148316（`outputs/ 文件总数 54 超过上限 50`，
未进入沙箱评测·不扣次数）与 141155（`unsupported Skill resource: *.pyc`）是预检失败，与
`JudgeUnavailable` 不同类，不混谈。

## 1. 本份六处改动（对应评分点）

| # | v1.1.0 缺陷 | 本份改法 | 落点 |
| --- | --- | --- | --- |
| C1 | 投递登记命中的身份从 `alerts` 消失，增量依赖旧状态；重复运行会交出空清单 | 增量与投递分离：`increments`/`alerts` 只由输入决定，状态只改 `delivery_log[].action` | `increments`、`alerts`、`delivery_log` |
| C2 | 通用 `parse_date` 把 Crossref `created` 当发表日期 | 按来源分档取发布日期，产出 `date_used`/`date_field`/`date_source`，入库日仅降级并标 `date_degraded` | `window_slot`、`counts` |
| C3 | 身份只靠共键，预印本与正式版 DOI 不同就断链 | 并查集四条边（DOI/arXiv/关系/标题+首作者+年），灰区不合并进 `review_queue` | `chains[]`、`merged_duplicates` |
| C4 | 只认布尔 `retracted`，撤稿通知被当新文献推 | 识别通知型记录并回链；首到即撤稿进 `excluded`（reason 区分），已见撤稿发 `retraction_notice`，更正独立成 `correction_notice` | `increments.excluded[]`、`alerts[]` |
| C5 | 窗口只在 `case.json` 有 `window` 时生效 | 解析顺序 case.json → task.md 正文 → 状态水位 → unknown，来源写 `window.source`，未知时降级 `status=partial` | `window`、`uncertainty` |
| C6 | 先写 partial 再原地升级、深嵌套、未禁 `NaN` | 单次原子写（临时文件 + `os.replace`）、`allow_nan=False`、顶层 `追踪摘要`、每条候选固定四槽、`--verify` 独立复算 | 全文件 |

## 2. 本地验收

- `python3 -m py_compile scripts/run.py` 通过；本地夹具 52/52 全过，`PASS 52/52`。
- 夹具覆盖 G1（与父版本 v1.0.0 对照桶集合一致）+ F1–F15 + 回退注入+，每组的退出码与
  `run.py --verify` 结论：

| 夹具 | 退出码 | `--verify` | 关键断言 |
| --- | --- | --- | --- |
| G1 守成 | 0 | PASS | `new/updates/already_seen` 集合与父版本 v1.0.0 一致；`case_id` 保留 |
| F1 首到撤稿通知 | 0 | PASS | 通知进 `excluded`（`notice_on_arrival`），`new_find` 不含它，`counts.excluded=1` |
| F2 已见撤稿 | 0 | PASS | 恰好一条 `retraction_notice`，链末端 `retracted`，新发现不含该条 |
| F3 关系并链 | 0 | PASS | 身份数 1，一条 `CHAIN-VENUE`，链留双方 `file:line`，无 `new_find` |
| F4 延迟补回 | 0 | PASS | `backfill=1`、kind `backfill`，不进 `new` |
| F5 重复运行 A | 0/0 | PASS | 第二次 `increments`/`alerts` 逐字节一致，`delivery_log` 全 `already_delivered`，`repeat_of_run` 非空 |
| F6 重复运行 B | 0 | PASS | 删掉 work 后第三次 `increments`/`alerts` 与第一次逐字节一致 |
| F7 窗口来自 task.md | 0 | PASS | `window.source=task.md`、`start/end` 正确、`rule="[start, end)"` |
| F8 空窗口 | 0 | PASS | `empty_window=true`、`alerts=[]`、状态诚实 |
| F9 灰区 | 0 | PASS | 不合并（身份数 2）、`IDENTITY-REVIEW` 进 `review_queue`、两条都在 |
| F10 日期字段陷阱 | 0 | PASS | `published-print` 判 `inside`；对照（只有 `created`）判 `before` |
| F11 EuropePMC 入库日 | 0 | PASS | 用 `firstPublicationDate` 判 `backfill`，不判 `new` |
| F12 快照内同文两条 | 0 | PASS | 合并为 1 身份、`merged_duplicates≥1`、`already_seen`、无提醒 |
| F13 窗口未知 | 0 | PASS | `window.source=unknown`、仍做差分、`uncertainty` 有条目、`status=partial` |
| F14 严格 JSON | 0 | PASS | `result.json` 可 `json.loads`，无 `NaN`/`Infinity` |
| F15 结构漂移 | 0 | PASS | `degraded_sources` 有漂移文件，其余记录照常判定 |
| 回退注入 | 0 | — | 注入 `raise` 后仍写出父版本形状 `result.json`、`status=partial`、退出码 0 |

## 3. 包自检

- 技能载荷（`outputs/` 下）恰好 **7 个 UTF-8 文本文件**、合计 **112,357 字节**（≤220KB）；
  `scripts/run.py` 88,679 字节（≤130KB）；`SKILL.md` 正文 60 行（≤60）。
- 7 文件：`SKILL.md`、`README.md`、`CHANGELOG.md`、`scripts/run.py`、
  `resources/dedup_rules.md`、`resources/source_fields.md`、`examples/minimal-example.md`。
- 无 `__pycache__`、`*.pyc`、二进制、符号链接、`results/`、`logs/`、`GITHUB_URL.txt`、
  `session_trace.jsonl`、`SUBMISSION.md`（`SUBMISSION.md` 只留在仓库里）。
- `result.json` 由 `json.dump(..., ensure_ascii=False, allow_nan=False)` 单次原子写出；
  零 HTTP、零模型调用、零子进程，仅标准库。
- 轨迹：本构建会话的真实 conversation-record 导出（DSH 原生会话文件转换，
  system/user/assistant/tool 逐条，令牌脱敏、超长正文截断带 `body_truncated` 标记），
  `playground trace validate` 返回 `valid=true`；`--raw-messages` 与包内轨迹一致。

## 4. 平台健康检查（提交前，只读）

- 时间：2026-12-07 约 10:40–10:58 北京时间（02:40–02:58 UTC）。
- 本账号最近 2 小时内：`149112`（02:37 UTC，`pending_review`/`scoring_state=failed`，
  实为**预检格式失败**「未进入沙箱评测 · 格式不匹配（不扣次数）」）；
  `149102`（02:34 UTC，`submitted`/`evaluating`，尚无结果）。0 条 `evaluation_error`，
  0 条本窗内 `scored`。
- 判定：不满足「≥2 条 `evaluation_error` + 0 条 scored」的故障窗条件；`149102` 已进入
  `evaluating` 说明判分服务在跑。**提交时未观测到 JudgeUnavailable 故障窗**。这是记录，
  不是分数承诺：出分与否取决于判官能否启动。
- 本题 attempt 列表（`--challenge-id challenge-1e85736f`）只有 137632（68）与 148318
  （evaluation_error）两条，无第 3 个被接收 attempt、无在途提交。

## 5. 提交记录

- 归因父版本：137632，终分 68。
- 代码底稿：148318，未评测（`JudgeUnavailable`）。
- 提交命令：`playground submit --challenge-id challenge-1e85736f --bundle lit-v1.2.0-arm.zip --raw-messages native_trace.jsonl --model deepseek-v4.1-flash-1017 --harness dsh`（本会话只执行这一次，未重跑、未打 `/score`、未轮询）。
- 包：`lit-v1.2.0-arm.zip`，sha256 `ba0c6c8cb4b77055c5d54262dc3bc12a2692b2b04d7eabab5bb5a82128268dea`，469,749 字节、17 个文件（技能载荷 7 个、112,357 字节）。
- 轨迹：`native_trace.jsonl`（本构建会话真实 conversation-record 导出，`playground trace validate` `valid=true`），sha256 `fd9fcff8c66c39979d337df4435c676d5aaeb900fe2ab8a372d4f05be57b2ce8`；`rawMessagesPath=traces/149193/raw_messages.jsonl`，`rawMessagesAvailable=true`。
- 身份核对：提交响应 `attempt.modelTag=deepseek-v4.1-flash-1017`、`attempt.harness=dsh`、`model_source=declared`、`harness_source=declared`、`countsTowardQuota=false`。
- 额度（平台返回，照原样记下，不自行推算）：`policy=contest-rounds-v5-20261203-bohr-dec-5`、`limit=5`、`used=2`、`refused=false`。
- 仓库 commit：`9cd9916`（v1.2.0 首次推送）；本次 attempt 写回为第二次推送。
- `playground submit` 返回的提示：`--bundle 的格式可能不被平台接受,提交后请用 playground status 确认`。已用单次 `playground status --attempt-id 149193 --json` 核对，attempt 已创建、身份字段正确。

### 单次 status 快照（`playground status --attempt-id 149193 --json`，2026-12-07 约 11:00 北京时间）

- `status=submitted`、`execStatus=null`、`score=0`（排队中，不计为 0 分）
- `resultsJson=null`、`harbor_status` 尚未产生
- `scoringState={"state":"queued","workerStatus":"queued","scoreIsFinal":false,"scoreMax":100}`
- `modelTag=deepseek-v4.1-flash-1017`、`harness=dsh`、`rawMessagesAvailable=true`
- `createdAt=2026-12-07T02:59:33+00:00`、`updatedAt=2026-12-07T02:59:33+00:00`

按 §11.5：不重跑 submit、不打 `/score`、不轮询；排队中的 `score: 0` 不是成绩。

### 终态（`playground status --attempt-id 149193 --json`，2026-12-07 21:16 北京时间查询）

- `status=pending_review`、`execStatus=failed`、外层 `score: 0`（不计为 0 分）
- `resultsJson.harbor_status=evaluation_error`、`non_scored_subtype=evaluation_error`、`harbor_reward=null`、`harbor_errors=0`
- `scoringState.state=failed`、`scoreIsFinal=false`、`displayScore=null`
- `modelTag=deepseek-v4.1-flash-1017`、`harness=dsh`、`countsTowardQuota=false`
- `createdAt=2026-12-07T02:59:33+00:00`（10:59 北京时间）、`updatedAt=2026-12-07T03:29:59+00:00`（11:30 北京时间）

包已被接收并复制到位（`copied: true`、`files: 7`），预检未报错；失败在评测阶段，与 148318 同一句 `Standalone evaluation failed: JudgeUnavailable`，`return_code=1`、`timed_out=False`。本版六处改动因此仍未获得任何评测结果，归因表里继续记为「还没碰过」。

<!-- platform-verbatim attempt=149193 -->
status: pending_review
score: 0（外层；不计为 0 分）
resultsJson.harbor_status: evaluation_error
resultsJson.non_scored_subtype: evaluation_error
resultsJson.harbor_reward: null
resultsJson.harbor_errors: 0
scoringState.state: failed
scoringState.scoreIsFinal: false
scoringDetails: null
modelTag: deepseek-v4.1-flash-1017
harness: dsh
countsTowardQuota: false
createdAt: 2026-12-07T02:59:33+00:00（2026-12-07 10:59 北京时间）
updatedAt: 2026-12-07T03:29:59+00:00（2026-12-07 11:30 北京时间）
execLog:
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": true, "credential_values_omitted": [redacted]}, "source_path": "[internal-path]", "submission_sha256": "dfdd59382e818ee20f6c44ac6a166709ed35dd45d4b61572d1313899d3ceffab", "files": 7}
Standalone evaluation failed: JudgeUnavailable

[verifier test-stderr]
[harbor] verifier return_code=1
[harbor] verifier timed_out=False
<!-- /platform-verbatim attempt=149193 -->

