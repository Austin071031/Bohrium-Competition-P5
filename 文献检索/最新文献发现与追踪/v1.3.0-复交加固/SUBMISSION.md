# v1.3.0-复交加固

| 项 | 值 |
| --- | --- |
| 挑战 ID | `challenge-1e85736f` |
| 赛道 / 题目 | 文献检索 / 最新文献发现与追踪 |
| Attempt ID | 150085（本会话第 1 次，2026-12-07T14:06:48+00:00 创建，北京时间 22:06） |
| 方向 | 机制冻结 + 三处只读落点 + 形态收敛到已验证出分过的那一类 + 判官掉线按一等公民处理 |
| 归因父版本（唯一已出分） | v1.0.0-探针，attempt 137632，终分 68（`harbor_status=scored`、`scoreIsFinal=true`、`state=final`、`harbor_errors=0`） |
| 代码底稿 | v1.2.0-窗口语义，attempt 149193，`evaluation_error`，**从未被评测** |
| 一条运行命令 | `python3 /skills/weekly-skill/scripts/run.py` |
| 复核命令 | `python3 /skills/weekly-skill/scripts/run.py --verify` |
| frontmatter name | `latest-literature-tracking`（不变） |
| 领取 GitHub 附加分 | 否（仓库保持私有，不写 `GITHUB_URL.txt`，不改可见性） |
| 提交身份 | `--model deepseek-v4.1-flash-1017 --harness dsh` |
| 状态 | evaluation_error（2026-12-08 `playground status` 终态：`harbor_status=evaluation_error`、`state=failed`、`scoreIsFinal=false`，未形成分数） |
| 得分 | 未形成分数（外层 `score` 为 0 且 `scoreIsFinal=false`，按字段规则不记 0 分） |
| 查询命令 | `playground status --attempt-id 150085 --json` |

## 0. 为什么 149193 没有分数（照抄字段，不下结论）

| 字段 | 值 |
| --- | --- |
| `execLog` 首段 | `STANDALONE_INGRESS … "canonical_path": "/app/submission", "copied": true, "files": 7` |
| 失败行 | `Standalone evaluation failed: JudgeUnavailable` |
| verifier | `return_code=1`、`timed_out=False` |
| `resultsJson` | `harbor_status=evaluation_error`、`harbor_reward=null`、`harbor_score=null`、`harbor_errors=0` |
| `scoringState` | `state=failed`、`scoreIsFinal=false` |

包已被接收并复制到位（`copied: true`、`files: 7`），预检未报错；失败在判官启动
一步。与 148318（`files: 16`）同一句失败。本版因此把「判官掉线」按一等公民处理：
一次产物 + 一次同包重提 + 止损，不改包去猜。

## 1. 形态限定（收敛到 137632 那一类）

| 做 | 不做 |
| --- | --- |
| `outputs/` 根恰好一个 `SKILL.md`，frontmatter 有效 | 多个 `SKILL.md`、放进子目录 |
| 一条命令 `python3 /skills/weekly-skill/scripts/run.py` | 多入口、需要先 `cd`、需要装依赖 |
| 技能载荷 **7 个 UTF-8 文本文件**、126,814 字节（≤220KB） | 解包后 50 个文件以上、单文件 >500KB |
| 轨迹只通过 `--raw-messages <trace>` 传 | 包里再塞 `traces/`、`native_trace/`、`session_trace.jsonl` |
| zip 里**只有 `outputs/` 那 7 个文件** | `arm_manifest.json`、`results/`、`logs/`、`src/reproduce.py`、`Dockerfile`、`requirements.txt`、`characterization.json`、`execution/run.log` |
| 固定 `--bundle <zip> --raw-messages <trace>` | 同一会话里临时换 `--outputs`/`--bundle` |

固定提交命令（**实交时 `--bundle` 被 CLI 拒绝，见下**）：

```bash
playground submit --challenge-id challenge-1e85736f \
  --outputs <只含 7 个技能文件的暂存目录> \
  --raw-messages native_trace.jsonl \
  --model deepseek-v4.1-flash-1017 --harness dsh
```

**`--bundle` 不可用的证据（本会话实测，未建提交、未消耗额度）**：按 §3 把 zip 做成
「只有 `outputs/` 那 7 个文件」后执行

```bash
playground submit --challenge-id challenge-1e85736f --bundle lit-v1.3.0-arm.zip --raw-messages native_trace.jsonl …
```

CLI 0.1.61 直接拒收、**什么都没有提交（没有建提交、没有上传）**：

```
error: --bundle …\lit-v1.3.0-arm.zip 不符合平台的提交格式,什么都没有提交(没有建提交、没有上传)。
请不带 --bundle,用 --outputs 与 --trace 让 playground submit 按默认方式打包后再交。
```

读 `@paper2arm/playground-cli` 的 `workerBundleGaps()` 可知这是评分 Worker 的入站硬要求：
`arm_manifest.json`、`traces/trace.jsonl`、至少一个 `outputs/` 文件，缺一就 HTTP 400。
因此「zip 里只有 7 个文件」与 `--bundle` 在 0.1.61 上互斥。为不改判定、不改技能载荷，
本版改用 CLI 自己推荐的默认打包（`--outputs` + `--raw-messages`）：
**入站包里 `outputs/` 仍然恰好是那 7 个文件**（`outputs count = 7`），
`arm_manifest.json` / `traces/` / `results/` / `src/reproduce.py` / `Dockerfile` /
`requirements.txt` / `characterization.json` 全部由 CLI 在 `outputs/` 之外生成，不是
本版技能载荷的一部分。与 149193（`--bundle`、17 文件）相比，本次入站形态由 CLI
默认打包产生，`copied: true` 时 Worker 记录的 `files` 仍应等于 `outputs/` 的文件数。

## 2. 三处只读落点（只加字段，不加判定分支）

| # | 落点 | 内容 | 来源（已有计算） |
| --- | --- | --- | --- |
| 1 | `检索结果.window.coverage` | `{"sources_seen", "sources_missing", "records", "identities"}` | `sources_seen` = 实际解析到的 `source_kinds`；`sources_missing` = `case.json` 声明的来源 − 实际解析到的（没声明写 `[]`）；`records` = `追踪摘要.candidates_scanned`；`identities` = `counts.current_identities` |
| 2 | `increments.new[].novelty_basis` | 三行固定句式 `window` / `snapshot` / `identity` | 复述本条的 `window_slot`（`date_used` 取自 `date_field`，`date_source`）、`prior_slot.matched=false` 与被检索过的快照侧身份键数量、`key_rule` 与并成一条身份的本地记录数 |
| 3 | `证据记录.method.boundary.differences` | 三个对照对象各一条计数事实 `{"object", "difference", "count"}` | `already_seen`、`excluded`、`merged_duplicates` |

对应评分点：① 对应「来源覆盖是否充分」；② 让判读者不必翻深嵌套就能回答
「为什么它是新的」；③ 给出相对现有订阅提醒服务的**边界与价值**的计数事实。
三者都是复述，不写优劣、不写分数，`class` / `rule_id` / `alert_kind` 一律不变。

`coverage` 只挂在 `检索结果.window`；`run_record.window` 与运行 id 仍用不含
`coverage` 的原窗口对象，因此 `run_id` 与 v1.2.0 完全一致。

## 3. 机制冻结的核对方式

`run.py` 由 v1.2.0 `scripts/run.py` 逐字复制后只做加法。与 v1.2.0 的 diff 中
**被删除的行只有 5 行**：

1. 模块 docstring 的版本行；
2. `build_candidate` 的签名；
3. 它的调用点；
4. `assemble` 里的 `"window": window`（改为 `window_public`）；
5. `emergency_payload` 里 boundary 的一行。

并查集身份图、`resolve_window`、`extract_date` 的来源分档、`classify_identity`
的判定顺序、`ALERT_KINDS`、投递登记、`--verify` 的重算全部逐字节保留。
把三处新增字段剥离后，G1 / F3 / F4 / F10 / F12 / F15 六组的产物与 v1.2.0
在同一夹具上**逐键一致**。

## 4. 回归结果

v1.2.0 的 52 条断言脚本是会话本地的，未随仓库保留，已丢失；本版按 v1.2.0
`SUBMISSION.md` 记录的同一批夹具（G1 + F1–F15 + 回退注入）**重建**了断言脚本，
并按 §4 增加三处新增字段的断言，共 **107 条**，全部通过：

```
PASS 107/107
```

| 夹具 | 退出码 | `--verify` | 关键断言 |
| --- | --- | --- | --- |
| G1 守成 | 0 | PASS | `new=1 / updates=1 / already_seen=2`；三个桶的 key 集合与 v1.0.0 一致；`case_id` 保留 |
| F1 首到撤稿通知 | 0 | PASS | 通知进 `excluded`（`notice_on_arrival`）、`counts.excluded=1`、不产生提醒 |
| F2 已见撤稿 | 0 | PASS | 恰好一条 `retraction_notice`；链末端 `retracted`；`new` 为空 |
| F3 关系并链 | 0 | PASS | 身份数 1；一条 `venue_update`；链留双方定位；合并边为 `EDGE-RELATION` |
| F4 延迟补回 | 0 | PASS | `backfill=1`、kind `backfill`、不进 `new` |
| F5 重复运行 A | 0/0 | PASS | 第二次 `increments`/`alerts` 逐字节一致；`delivery_log` 全 `already_delivered`；`repeat_of_run` 非空 |
| F6 重复运行 B | 0 | PASS | 删掉 work 后第三次 `increments`/`alerts` 与第一次逐字节一致 |
| F7 窗口来自 task.md | 0 | PASS | `window.source=task.md`、`start/end` 正确、`rule="[start, end)"` |
| F8 空窗口 | 0 | PASS | `empty_window=true`、`alerts=[]`、状态诚实 |
| F9 灰区 | 0 | PASS | 不合并（`merged_duplicates=1`，身份数 3）、`IDENTITY-REVIEW` 进 `review_queue`、两条都在 |
| F10 日期字段陷阱 | 0 | PASS | `published-print` 判 `inside`；只有 `created` 的对照判 `before` 且标 `DATE-DEGRADED`；`coverage.sources_seen` 含 `crossref`、`sources_missing=["publisher"]` |
| F11 EuropePMC 入库日 | 0 | PASS | 用 `firstPublicationDate` 判 `backfill`，不判 `new` |
| F12 快照内同文两条 | 0 | PASS | 合并为 1 身份、`merged_duplicates≥1`、`already_seen`、无提醒 |
| F13 窗口未知 | 0 | PASS | `window.source=unknown`、仍做差分、`WINDOW-UNKNOWN` 进 `uncertainty`、`status=partial` |
| F14 严格 JSON | 0 | PASS | 产物可 `json.loads`，无 `NaN`/`Infinity` |
| F15 结构漂移 | 0 | PASS | `degraded_sources` 记到漂移文件，其余记录照常判定 |
| 回退注入 | 0/0 | — | 注入 `raise` 后仍写出父版本形状 `result.json`、`status=partial`、退出码 0 |

另加：`novelty_basis` 三行键与内容断言、`boundary.differences` 三条对象与整数计数
断言、以及上面六组「剥离三处新增字段后与 v1.2.0 逐键一致」的对照。

## 5. 包自检

- `outputs/SKILL.md` 恰好一份、在 `outputs/` 根上，frontmatter `name=latest-literature-tracking`。
- 技能载荷 **7 个 UTF-8 文本文件**、合计 **126,814 字节**（≤220KB）；`scripts/run.py`
  **96,390 字节**（≤130KB）。
- 7 文件：`SKILL.md`、`README.md`、`CHANGELOG.md`、`scripts/run.py`、
  `resources/dedup_rules.md`、`resources/source_fields.md`、`examples/minimal-example.md`。
- zip 内只有 `outputs/` 这 7 个条目；**不含** `arm_manifest.json`、`traces/`、
  `native_trace/`、`logs/`、`results/`、`src/`、`Dockerfile`、`requirements.txt`、
  `characterization.json`、`execution/`、`SUBMISSION.md`、轨迹副本。
- 无 `__pycache__`、`*.pyc`、二进制、符号链接、BOM。
- `python3 -m py_compile scripts/run.py` 通过；本机运行退出码 0，`result.json` 可被
  `json.loads` 严格解析（无 `NaN`/`Infinity`/尾逗号）；单次原子写、`allow_nan=False`、
  `ensure_ascii=False`、零 HTTP、零模型调用、零子进程、只用标准库、运行 < 20 秒。

## 6. 平台健康检查（提交前，只读）

- 时间：2026-12-07 约 21:55–22:00 北京时间（13:55–14:00 UTC）。
- 本题公开列表（`/api/challenges/challenge-1e85736f/attempts?limit=200`）最近 3 小时
  内没有记录；最近一条本题出分是 **149826**（`scored` **78.0**，10:57:54 UTC，距提交
  约 3h02m），再往前 **149779**（`scored` **75.3333**，09:03:59 UTC）。
- 本账号最近 attempt：**150002**（13:33:15 UTC）状态 `submitted`、`scoringState=evaluating`
  ——判分服务在跑；当日另有 6 条本账号 attempt 正常出分（149793 72.6667、149786 58、
  149756 66.3333、149751 57、149748 57.6667、149386 0）。最近 2 小时内没有本账号
  `scored`，也没有新的 `evaluation_error`。
- 结论：**判官在跑，可以提交**。严格按「本题 3 小时内出分记录」口径，提交时**未观测到**
  该窗口内的出分记录（最近一条距提交 3h02m），此处如实标注。这是记录，不是分数承诺。
- 本题 attempt 列表只有 137632（68）、148318（`evaluation_error`）、149193
  （`evaluation_error`）三条，无第 4 条被接收 attempt、无在途提交。

## 7. 提交记录

- 第 1 次（attempt **150085**，2026-12-07T14:06:48+00:00 创建）：命令
  `playground submit --challenge-id challenge-1e85736f --outputs <7 文件暂存目录> --raw-messages native_trace.jsonl --model deepseek-v4.1-flash-1017 --harness dsh`。
  包由 CLI 默认打包生成，`bundle_sha256=1234965947a2fefb2ebace45f13cbda24de231c154a8d4ebd6395ed89be82bd7`，
  26 个条目，其中 `outputs/` 恰好 7 个文件（技能载荷 126,814 字节）。
- 轨迹：`native_trace.jsonl`（本次构建会话真实 conversation-record 导出，491 条记录、
  506,117 字节，令牌脱敏、超长正文截断带标记），sha256
  `c198119a0e78453f001cb525e6404b42860da8fc7570af9b0b190b1661b7e8f8`；
  `playground trace validate` → `valid=true`。
- 提交响应身份核对：`attempt.modelTag=deepseek-v4.1-flash-1017`、`attempt.harness=dsh`、
  `rawMessagesAvailable=true`、`rawMessagesPath=traces/150085/raw_messages.jsonl`、
  `countsTowardQuota=false`。
- 额度（平台返回，照原样记下，不自行推算）：`policy=contest-rounds-v5-20261203-bohr-dec-5`、
  `limit=5`、`used=2`、`refused=false`。
- 提交时 `scoringState`：`state=queued`、`workerStatus=null`、`scoreIsFinal=false`。
- 单次 `--bundle` 尝试：被 CLI 拒收，**未建提交、未上传、未消耗额度**（原文见 §1）。

## 8. 终态（2026-12-08 09:36 北京时间查询）

第 1 次提交 150085 与 149193 停在同一步：

| 字段 | 值 |
| --- | --- |
| 创建 / 更新 | 2026-12-07T14:06:48+00:00（北京 22:06）/ 2026-12-07T15:38:41+00:00（北京 23:38） |
| `execLog` 首段 | `STANDALONE_INGRESS … "canonical_path": "/app/submission", "copied": true, "files": 7` |
| `submission_sha256`（平台口径） | `9802b5bda04715bd6a830b9f4b63928109c8104fcf07c10fa988e397123b7aa1` |
| 失败行 | `Standalone evaluation failed: JudgeUnavailable` |
| verifier | `return_code=1`、`timed_out=False` |
| `resultsJson` | `harbor_status=evaluation_error`、`non_scored_subtype=evaluation_error`、`harbor_reward=null`、`harbor_errors=0` |
| `scoringState` | `state=failed`、`scoreIsFinal=false`、`displayScore=null` |

入站形态（CLI 默认打包、`outputs/` 7 个文件、`copied: true`）与本版 §1 的设计一致，预检
未报错；失败仍在判官启动一步，与 148318（`files: 16`）、149193（`files: 7`）同一句。
本题平台上的 attempt 共 4 条（137632、148318、149193、150085），本版实际只提交了这一次，
没有同包重提，也没有再改包去撞。本题最高终分仍取 attempt 137632 的 68。

<!-- platform-verbatim attempt=150085 -->
`playground status --attempt-id 150085 --json`（2026-12-08 09:36 北京时间）：

```
status: pending_review
score: 0
execStatus: failed
resultsJson: {"final_score": null, "harbor_errors": 0, "harbor_reward": null, "harbor_score": null, "harbor_status": "evaluation_error", "non_scored_subtype": "evaluation_error", "score_is_final": false, "score_percent": null, "scored_by": "playground-worker/harbor-lbg"}
scoringState: {"scoreIsFinal": false, "state": "failed", "displayScore": null, "overrideInEffect": false}
execLog:
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": true, "credential_values_omitted": [redacted]], "source_path": "[internal-path]", "submission_sha256": "9802b5bda04715bd6a830b9f4b63928109c8104fcf07c10fa988e397123b7aa1", "files": 7}
Standalone evaluation failed: JudgeUnavailable

[verifier test-stderr]
[harbor] verifier return_code=1
[harbor] verifier timed_out=False
```
<!-- /platform-verbatim attempt=150085 -->
