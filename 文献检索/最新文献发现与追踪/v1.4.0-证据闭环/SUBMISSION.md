# v1.4.0-证据闭环

| 项 | 值 |
| --- | --- |
| 挑战 ID | `challenge-1e85736f` |
| 赛道 / 题目 | 文献检索 / 最新文献发现与追踪 |
| 代码底稿 | v1.3.0-复交加固（attempt 150085，`JudgeUnavailable`，未评测） |
| 评分父本（唯一已出分） | v1.0.0-探针，attempt 137632，终分 **68** |
| 一条命令 | `python3 /skills/weekly-skill/scripts/run.py` |
| 复核 | `python3 /skills/weekly-skill/scripts/run.py --verify` |
| 提交身份 | `--model deepseek-v4.1-flash-1017 --harness dsh` |
| 领取 GitHub 附加分 | 否（仓库私有，不写 `GITHUB_URL.txt`；该 5 分记 0） |
| Attempt ID | 150324（2026-12-08T02:10:30+00:00 创建，北京时间 10:10） |
| 状态 | 已出分（`status=scored`、`resultsJson.harbor_status=scored`、`scoringState.scoreIsFinal=true`、`state=final`、`harbor_errors=0`） |
| 得分 | **68.6667**（`harbor_reward=0.68666667`、`displayScore=68.6667`） |
| 查询命令 | `playground status --attempt-id 150324 --json` |

## 0. 题面原文摘录（`GET /api/challenges/challenge-1e85736f` 的 `content`）

评分维度（满分 100，各分项只计一次）：

| 维度 | 分值 | 分项 |
| --- | --- | --- |
| 实际效果 | 40 | 任务完成度 15；结果正确性 15；结果完整性 5；结果可核验性 5 |
| 使用增益 | 25 | 质量增益 15；效率增益 5；增益可验证性 5 |
| 创新增益 | 15 | 新增能力 5；方法改进 5；创新证据 5 |
| 可靠体验 | 10 | 调用与易用性 3；运行稳定性 4；异常处理 3 |
| 生态贡献 | 10 | 文档完整性 3；资源可复用性 4；分享推广价值 3 |
| 附加 | +5 | GitHub 公开作品链接（本题不领取） |

输出契约（判分对象）：`检索结果`、`证据记录`、`状态说明`，另需 `case_id` 与
`case.json` 的 `output_contract` 全部字段。Harbor 路径：`/app/submission/SKILL.md`
安装为 `/skills/weekly-skill`；输入 `/input/case.json` + `task.md`；产物写
`/app/output`。预算：64 次模型请求 / 900 秒 / 单响应 16384 token。资源上限：≤50 个
UTF-8 文本文件、单文件 500KB、合计 2MB、无符号链接。题面另写明「文字自述不能替代
实际运行证据」「平台提供/生成任何所需的比较」。

## 1. 好任务

科研人员持续跟踪一个领域时，「新」并不干净：同文多源重复、预印本与正式版并存、
数据库入库滞后、撤稿与更正混入。本作品把「订阅配置→窗口→与上次快照比对→新增
清单→按规则提醒」做成一条可执行链路，并为每次判定留可回放依据。

## 2. 好作品

- 7 个 UTF-8 文本文件、单入口 `scripts/run.py`、纯标准库、零网络、零模型调用。
- 判定沿用 v1.3.0：并查集身份图（DOI/arXiv/关系/标题+首作者+年）、来源日期分档、
  版本链、撤稿通知回链、增量与投递分离。
- 本版只加「可被看见的见证」：`provenance`、`version_chain`、`continuity`、
  `queries[]`、`baseline_gaps[]`、`date_policy`、`exceptions[]`、`alerts[].rule_id`
  与 `suppressed_by`、`identity.edges[]`，以及 `/app/output/evidence/` 六个文件
  （run_manifest / window_ledger / identity_graph / changes / delivery_log / replay）。
- 任一阶段失败仍写出父版本形状 `result.json`（`status=partial`），退出码 0。

## 3. 好效果（见证字段，均为本次运行算出的值）

| 评分分项 | 见证 |
| --- | --- |
| 任务完成度 15 | `window` + `counts` + `alerts` + `证据记录.queries[]`，恒等式成立 |
| 结果正确性 15 | `increments.new[].provenance` 六字段各带 `source_file/source_field/raw_value`；同身份在 `new` 只出现一次 |
| 结果完整性 5 | `window.coverage` + `window.continuity{prev_end,gap_seconds,status}` |
| 结果可核验性 5 | `evidence/run_manifest.json`（输入/代码 sha256、计数、耗时）+ `replay.md` + `--verify` |
| 质量增益 15 | `method.baseline_gaps[]` 六类整数计数 |
| 效率增益 5 | `runtime_ms`、`http_requests=0`、`model_requests=0`、`items_needing_manual_review` |
| 增益可验证性 5 | `run_manifest.runs[]` 三次运行同哈希 + 幂等投递 |
| 新增能力 5 | `identity.edges[]`、`chains[]`、`alerts[].rule_id/suppressed_by` |
| 方法改进 5 | `method.date_policy` + `method.boundary.differences[]` |
| 创新证据 5 | README `capability_matrix` 七行，计数来自 `worked_example` |
| 调用与易用性 3 | SKILL.md frontmatter + README 快速开始 3 步 |
| 运行稳定性 4 | 三窗口/多来源夹具 + 重复运行逐字节一致 |
| 异常处理 3 | `状态说明.exceptions[]` 六类，单类不导致整体失败 |
| 文档完整性 3 | README 七节 + CHANGELOG + 依赖「仅标准库 / Python ≥3.9」 |
| 资源可复用性 4 | `resources/subscription.template.json` + `resources/rules.md` + README schema |
| 分享推广价值 3 | README `worked_example` 四组数字，来自 `run_manifest.json` |

## 4. 本地回归

- `PASS 202/202`（本地合成夹具）：G1 + F1–F15 + N1–N6 + 回退注入 + 六证据文件 +
  三次运行确定性 + 幂等 + 预算 + 包自检。
- 只增不改：G1/F3/F4/F10/F12/F15 六组剥离新增字段后与 v1.3.0 逐键一致。
- 预算：单案例 < 60 秒、`http_requests=0`、`model_requests=0`、仅标准库、无子进程。

## 5. 提交记录

- 提交命令：`playground submit --challenge-id challenge-1e85736f --outputs <本目录 7 文件暂存> --raw-messages native_trace.jsonl --model deepseek-v4.1-flash-1017 --harness dsh --bundle-out /tmp/v140.zip`
- 形态：7 个 UTF-8 文本文件、`outputs/` 根一个 `SKILL.md`、无 `.pyc`/二进制/符号链接/`.jsonl`。
- attempt：**150324**（2026-12-08T02:10:30+00:00 创建，北京时间 10:10）
- 包：`/tmp/v140.zip`，`bundle_sha256=eb7de21fb5897547b17435037e1fb5b9ec75a23cab3d9f0c3774d0ccbe9eed7f`，
  2,883,072 字节；技能载荷 7 个 UTF-8 文本文件、149,387 字节，`outputs/` 恰好 7 个文件。
- 轨迹：`native_trace.jsonl`（本次构建会话真实 conversation-record 导出，332 条，
  `playground trace validate` → `valid=true`，令牌脱敏）。
- 配额（平台返回，照原样）：`policy=contest-rounds-v5-20261203-bohr-dec-5`、`limit=5`、
  `used=2`、`refused=false`。
- 提交身份核对：`attempt.modelTag=deepseek-v4.1-flash-1017`、`attempt.harness=dsh`、
  `rawMessagesAvailable=true`、`countsTowardQuota=false`。
- 2026-12-08 10:22 北京时间单次 status：`status=submitted`、
  `scoringState.state=evaluating`（判官在跑，未失败）、`resultsJson=null`。
- 终态与 `execLog` 原文：见下方平台标记块。

<!-- platform-verbatim attempt=150324 -->
`playground status --attempt-id 150324 --json`，两次只读查询（北京时间）：

**第 1 次，2026-12-08 10:22（提交后 12 分钟）**
```
status: submitted
execStatus: null
score: 0
resultsJson: null
scoringState: {"state": "evaluating", "workerStatus": "evaluating", "scoreIsFinal": false, "scoreMax": 100}
modelTag: deepseek-v4.1-flash-1017
harness: dsh
createdAt: 2026-12-08T02:10:30+00:00
updatedAt: 2026-12-08T02:10:29+00:00
execLog: null
```

**第 2 次，2026-12-08 10:35（提交后 24 分钟）**
```
status: submitted
execStatus: null
score: 0
resultsJson: null
scoringState: {"state": "evaluating", "workerStatus": "evaluating", "scoreIsFinal": false, "scoreMax": 100}
modelTag: deepseek-v4.1-flash-1017
harness: dsh
createdAt: 2026-12-08T02:10:30+00:00
updatedAt: 2026-12-08T02:10:29+00:00
execLog: null
```

**终态，2026-12-08 14:57（北京时间）**
```
status: scored
score: 68.6667
execStatus: completed
resultsJson: {"harbor_status": "scored", "harbor_score": 68.666667, "harbor_reward": 0.68666667, "harbor_errors": 0, "non_scored_subtype": null, "scored_by": "playground-worker/harbor-lbg"}
scoringState: {"displayScore": 68.6667, "scoreIsFinal": true, "state": "final", "scoreMax": 100, "overrideInEffect": false}
scoringDetails.summary: Received and graded in full. Solid — refine for a more complete and rigorous solution.
execLog: null
updatedAt: 2026-12-08T03:05:17+00:00
```

<!-- /platform-verbatim attempt=150324 -->

## 6. 状态判读

提交后的两次 12 分钟窗口内 `scoringState.state=evaluating`、`resultsJson=null`、`execLog=null`：
判官已接单并在跑，**没有出现 `JudgeUnavailable`**，也没有命中 §0 的三句预检签名。
因此 §8.3 的 `--attempt-id` 同包重传**不适用**（它只用于 `harbor_status=evaluation_error`
且 `execLog` 含 `JudgeUnavailable` 的情形）；同时也不新建第 2 次 attempt——在途评测中并发
提交只会制造两条未终分记录。本会话提交数 = 1，未改包、未删 attempt、未打 `/score`。

**终态（2026-12-08 14:57 北京时间单次 `status` 读取）**：`status=scored`、`score=68.6667`、
`resultsJson.harbor_status=scored`、`harbor_reward=0.68666667`、`harbor_errors=0`、
`scoringState.state=final`、`scoreIsFinal=true`、`execLog=null`、`execStatus=completed`、
`updatedAt=2026-12-08T03:05:17+00:00`（北京时间 11:05）。终分 **68.6667**，比评分父本
v1.0.0-探针的 68 高 **0.6667**，是本题目前最高终分。评语与提交前的在途快照见上方平台标记块。
