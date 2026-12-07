# v1.1.0-水位链路

| 项 | 值 |
| --- | --- |
| 挑战 ID | `challenge-1e85736f` |
| Attempt ID | 148318 |
| 方向 | 把一次性快照差分扩成可执行的追踪链路：水位状态、窗口引擎、版本链、提醒合并抑制、独立回放 |
| 父版本（唯一） | v1.0.0-探针（attempt 137632，终分 68，`harbor_status=scored`、`scoreIsFinal=true`、`state=final`、`harbor_errors=0`、`modelTag=grok-bot`、`harness=cursor-agent`） |
| 本版新增机制 | ① 持久追踪状态（水位 + 身份注册表 + 投递登记 + 运行历史）② 窗口引擎（`[start, end)`、UTC 归一、跨窗连续性与缝隙/重叠、延迟入库补回）③ 显式版本链（`CHAIN-NEW/VENUE/VERSION/RETRACT/CORRECT/EXCLUDE`）④ 提醒合并与跨运行抑制（`suppressed_duplicate_delivery`）⑤ 幂等重跑与独立回放（`recheck.py`）⑥ 降级与灰区仲裁（`degraded_sources`、`review_queue`）⑦ 方法边界（`证据记录.method.boundary`） |
| 回退保证 | `tracking.py` 抛错时 `run.py` 仍写出父版本形状的完整 `result.json`，`status` 保持 `partial`，退出码 0，并在 `状态说明` 记 `tracking_failed` |
| 一条运行命令 | `python3 /skills/weekly-skill/scripts/run.py`（不变） |
| frontmatter name | `latest-literature-tracking`（不变） |
| 夹具 | G1 + F1–F9 + 缺 `case.json` + 回退路径，`selftest.py` 全过 `PASS 92/92`；每组另过 `recheck.py` |
| 领取 GitHub 附加分 | 否（仓库保持私有，不写 `GITHUB_URL.txt`） |
| 状态 | evaluation_error（`resultsJson.harbor_status=evaluation_error`，`scoringState.state=failed`，`scoreIsFinal=false`，`status=pending_review`；外层 `score: 0` 不记为 0 分） |
| 得分 | evaluation_error |
| 查询命令 | `playground status --attempt-id 148318 --json` |

## 说明

底稿 = `v1.0.0-探针` 整份复制，父版本目录只读。`run.py` 的分类、抽取、归一化、`merge_identity`、`in_window`、契约字段名与别名逻辑、退出码 0 原样保留；新增能力全部落在 `scripts/tracking.py`、`scripts/recheck.py`、`scripts/selftest.py` 与 `resources/`。不发起 HTTP，不新增模型请求，不联网，不使用预制答案，未写死任何官方案例的文献 id、标题、判定结果或提醒清单。

只交 1 份。本账号本题第 2 次上传，交完剩余 3 次。

## 本版改变的六件事（对应题面六个方向）

1. **增量查询 / 水位**：`/app/work/tracker_state.json` 记 `watermark.last_window_end` 与 `per_source` 摘要；无状态时用输入材料确定性重建。
2. **去重归一**：去重键版本 `v2:doi>arxiv>title+first-author-surname` 写进 `run_record.dedup_key_version`；灰区对不合并、进 `review_queue`。
3. **时间窗**：`window_rule = "[start, end)"` 写进产物；恰好等于 `end` 的条目归入下一窗（`WINDOW-AFTER`）；date-only 按 UTC 全天，year/month 粒度记 `DATE-PRECISION`。
4. **提醒**：六类 kind 分组计数；同窗合并 + 跨运行投递登记抑制；撤稿更正独立成类，不混入新发现。
5. **失败重试 / 幂等**：同输入重跑 `increments` 逐字节一致、`alerts` 为空、全部进 `suppressed_duplicate_delivery`；降级来源照常判定并继续跑。
6. **版本记录**：`run_record` 含订阅配置、窗口、来源清单（含 SHA-256 前 12 位）、各桶计数、去重键版本、状态版本；`delivery_log` 含投递与抑制记录。

## 本地验收

- `python3 -m py_compile run.py tracking.py recheck.py selftest.py` 全部通过。
- `python3 -B selftest.py` → `PASS 92/92`。
- 夹具退出码与断言（G1 + F1–F9 + 缺 `case.json` + 回退路径）：

| 夹具 | 内容 | 退出码 | 关键断言 |
| --- | --- | --- | --- |
| G1 守成 | 标点重复 + 预印本升级 + 新 DOI | 0 | `new=1 / updates=1 / already_seen=2`、`case_id`、`status` 与父版本一致；`recheck` PASS |
| F1 首到撤稿 | 当前导入含快照外撤稿记录 | 0 | 不进 `new_find`；`exclusions` 带 `CHAIN-EXCLUDE`；`recheck` PASS |
| F2 已见撤稿 | 快照有条目、当前 retracted | 0 | 恰好一条 `retraction_notice`；链末端 `retracted`；新发现清单不含它 |
| F3 预印本→正式版 | 快照 arXiv-only、当前带 DOI+期刊 | 0 | 恰好一条 `venue_update`；`chains` 留双方 `file:line`；身份数 1 |
| F4 延迟补回 | 当前含早于窗口、快照没有的条目 | 0 | `counts.backfill=1`；kind `backfill`；不进本窗 `new` |
| F5 幂等重跑 | 同输入连跑两次、状态保留 | 0 / 0 | 第二次 `increments` 逐字节一致；`alerts=[]`；抑制登记数 = 首次投递数 |
| F6 边界与时区 | 条目时间恰为窗口 end、带 +08:00 | 0 | `window_rule="[start, end)"`；该条 `window_flag=after` 且进 `exclusions` |
| F7 空窗口 | 当前材料全部已见 | 0 | `empty_window=true`；`alerts=[]`；状态诚实 |
| F8 灰区仲裁 | 标题相同、第一作者不同 | 0 | 不合并（身份数 3）；`review_queue` 有 `IDENTITY-REVIEW`；两条都在 |
| F9 结构漂移 | 一个当前文件换成改变嵌套形状的 JSON | 0 | `degraded_sources` 有该文件；其余记录照常判定 |
| 缺 case.json | 移除 `case.json` | 0 | 结果文件仍在；`status` 不是 `success` |
| 回退路径 | 删掉 `tracking.py` 后运行 | 0 | `status=partial`；`状态说明.tracking_failed` 存在；增量集合与父版本一致 |

- 计数恒等式 `new + updates + backfill + already_seen + exclusions == current_identities` 在全部夹具上成立，`recheck.py` 独立复算并逐项断言。

## 包自检

- `outputs/SKILL.md` 恰好一份且在 `outputs/` 根上，frontmatter `name=latest-literature-tracking` 有效。
- 技能载荷 16 个 UTF-8 文本文件、181,915 字节（≤200KB）；无 `results/`、`logs/`、`GITHUB_URL.txt`、`session_trace.jsonl`、二进制、符号链接、`__pycache__`、`*.pyc`。
- `native_trace/native_trace.jsonl` 恰好一份，为本次构建会话真实轨迹的 conversation-record 导出（令牌脱敏、超长正文截断带标记），`playground trace validate` valid。
- 轨迹与 ARM 结构文件 `arm_manifest.json`、`traces/trace.jsonl` 按挑战提交约定保留。

## 提交记录

- attempt：**148318**（2026-12-07 01:03 北京时间创建）。
- 提交命令：`playground submit --challenge-id challenge-1e85736f --bundle lit-v1.1.0-arm.zip --raw-messages native_trace.jsonl --model deepseek-v4.1-flash-1017 --harness dsh`。
- 包：`lit-v1.1.0-arm.zip`，sha256 `cac13f377e1fe37c967758f5766347278933a1c03943623b822528b1ba208a94`，25 个文件、解包 1,156,751 字节、zip 297,080 字节；最大单文件 346,458 字节。
- 轨迹：`native_trace/native_trace.jsonl`（本次构建会话真实轨迹的 conversation-record 导出，301 条记录、303,857 字节，令牌脱敏、超长正文截断带标记）；`playground trace validate` `valid=true`。
- dry-run 身份核对：`declared_model=deepseek-v4.1-flash-1017`、`declared_harness=dsh`、`model_source=declared`、`harness_source=declared`。
- 提交响应身份核对：`attempt.modelTag=deepseek-v4.1-flash-1017`、`attempt.harness=dsh`、`rawMessagesAvailable=true`。
- 仓库 commit：`2db69c1`（首次推送）；attempt 写回为第二次推送。
- 只提交 1 次；未跑 `/score`，未轮询。

<!-- platform-verbatim attempt=148318 -->
status: pending_review
score: 0（外层；不计为 0 分）
resultsJson.harbor_status: evaluation_error
resultsJson.harbor_errors: 0
resultsJson.harbor_reward: null
scoringState.state: failed
scoringState.scoreIsFinal: false
non_scored_subtype: null
modelTag: deepseek-v4.1-flash-1017
harness: dsh
createdAt: 2026-12-06T17:03:12+00:00（2026-12-07 01:03 北京时间）
updatedAt: 2026-12-06T18:24:45+00:00（2026-12-07 02:24 北京时间）
execLog:
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": true, "credential_values_omitted": [redacted]], "source_path": "[internal-path]", "submission_sha256": "7723e3d842153cb9cc76a29018946fbad89647e4b0cf63dbc24004e752e0db3d", "files": 16}
Standalone evaluation failed: JudgeUnavailable

[verifier test-stderr]
[harbor] verifier return_code=1
[harbor] verifier timed_out=False
<!-- /platform-verbatim attempt=148318 -->

提交时的排队快照（`submitted` / `queued` / `scoreIsFinal=false` / `resultsJson=null`）已由上方评测记录替换。包已被平台接收并复制到 `/app/submission`（`copied: true`，`files: 16`），预检与打包未被判失败；失败发生在 Harbor verifier 阶段，`Standalone evaluation failed: JudgeUnavailable`，`return_code=1`，`timed_out=False`。平台侧 `submission_sha256` 为 `7723e3d8…`，与本目录提交记录里的 zip `bundle_sha256` `cac13f37…` 不是同一口径（前者按解包载荷计）；两个值照原样记下，不据此推断包内容被动过。按字段规则（`harbor_status` 为 `evaluation_error`）记为 evaluation_error，不算已出分，也不算 0 分；本题最高终分仍取 attempt 137632 的 68。

