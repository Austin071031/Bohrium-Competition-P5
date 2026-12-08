# v1.5.0-源形对齐

| 项 | 值 |
| --- | --- |
| 挑战 ID | `challenge-1e85736f` |
| 赛道 / 题目 | 文献检索 / 最新文献发现与追踪 |
| 评分父本（本题最高终分） | v1.4.0-证据闭环，attempt **150324**，终分 **68.6667** |
| 代码底稿 | v1.4.0-证据闭环（7 文件整份复制后只增不改） |
| 一条命令 | `python3 /skills/weekly-skill/scripts/run.py` |
| 复核 | `python3 /skills/weekly-skill/scripts/run.py --verify` |
| 提交身份 | `--model deepseek-v4.1-flash-1017 --harness dsh` |
| 领取 GitHub 附加分 | 否（仓库私有，不写 `GITHUB_URL.txt`；该 5 分记 0） |
| Attempt ID | 150550（2026-12-08T07:38:28+00:00 创建，北京时间 15:38） |
| 状态 | 已出分（`status=scored`、`resultsJson.harbor_status=scored`、`scoringState.state=final`、`scoreIsFinal=true`、`harbor_errors=0`）；**首轮为 `JudgeUnavailable`，平台重跑后出分** |
| 得分 | **70.3333**（`harbor_reward=0.70333333`、`displayScore=70.3333`） |
| 查询命令 | `playground status --attempt-id 150550 --json` |

## 0. 题面原文摘录（`GET /api/challenges/challenge-1e85736f` 的 `content`）

评分维度（满分 100，各分项只计一次）：实际效果 40（任务完成度 15；结果正确性 15；
结果完整性 5；结果可核验性 5）；使用增益 25（质量增益 15；效率增益 5；增益可验证性
5）；创新增益 15（新增能力 5；方法改进 5；创新证据 5）；可靠体验 10（调用与易用性
3；运行稳定性 4；异常处理 3）；生态贡献 10（文档完整性 3；资源可复用性 4；分享推广
价值 3）；GitHub 公开作品链接 +5（本题不领取）。

输出契约：`检索结果`、`证据记录`、`状态说明`，另需 `case_id` 与 `output_contract`
全部字段。Harbor 路径：`/app/submission/SKILL.md` 安装为 `/skills/weekly-skill`；
输入 `/input/case.json` + `task.md`；产物写 `/app/output`。预算：64 次模型请求 /
900 秒 / 单响应 16384 token。资源上限：≤50 个 UTF-8 文本文件、单文件 500KB、合计
2MB、无符号链接。

题面末尾原文：

> Organizer-authorized source repair: 9 actual scientific documents with actual
> Crossref/EuropePMC/publisher responses, real retained reference graph, concrete
> query/reference/iteration/quality workflows and explicitly organizer-local
> incremental import states. Public rubric unchanged. No live remote coverage,
> global novelty/latest-publication or fabricated full-text/citation/status claim.

## 1. 好任务

科研人员持续跟踪一个领域时，「新」并不干净：同文多源重复、预印本与正式版并存、
数据库入库滞后、撤稿与更正混入。本作品把「订阅配置→窗口→与上次快照比对→新增
清单→按规则提醒」做成一条可执行链路，并且真正解析题面给的四种输入形态。

## 2. 好作品

- 7 个 UTF-8 文本文件、单入口 `scripts/run.py`、**仅标准库**、零网络、零模型调用。
- 判定沿用 v1.4.0；本版新增 publisher HTML/XML/JSON-LD 解析、EuropePMC 别名归一、
  参考图（只作佐证）、组织方本地导入状态（三个时间轴分开）、`scope` 禁区字段。
- 15 条见证各配机器谓词与变异反例；审计器 `tools/audit.py` 留在仓库、不进包。
- 任一阶段失败仍写出父版本形状 `result.json`（`status=partial`），退出码 0。

## 3. 好效果（15 个分项的见证）

| 分项 | 见证 | 审计谓词 | 变异反例 |
| --- | --- | --- | --- |
| 完成度 15 | 五段计数 + 恒等式 | A1 | 删 `counts` → 红 |
| 正确性 15 | `new[].provenance` 六字段，同身份只 1 条 | A2 | 置空 `raw_value` → 红 |
| 完整性 5 | `window.coverage` + `continuity` | A3 | 删 `coverage` → 红 |
| 可核验性 5 | `run_manifest` + `replay.md` + `--verify` | A4 | 删 `code_sha256` → 红 |
| 质量增益 15 | `method.baseline_gaps[]` 六类整数 | B1 | 置空数组 → 红 |
| 效率增益 5 | `http/model=0`、`runtime_ms`、人工核对条数 | B2 | `http_requests=1` → 红 |
| 增益可验证性 5 | `run_manifest.runs[]` 三次同哈希 | B3 | 改一条哈希 → 红 |
| 新增能力 5 | 四类边 + `alerts[].rule_id/suppressed_by` | C1 | 删 `edges` → 红 |
| 方法改进 5 | `method.date_policy` + `differences[]` | C2 | 删 `date_policy` → 红 |
| 创新证据 5 | README 能力矩阵七行，计数对得上 | C3 | 改一个计数 → 红 |
| 调用与易用性 3 | frontmatter + 快速开始 | D1 | 删 `name` → 红 |
| 运行稳定性 4 | 三形状 × 三次 + 幂等投递 | D2 | 改一次投递动作 → 红 |
| 异常处理 3 | `exceptions[]` 六类，退出码 0 | D3 | 删一类 → 红 |
| 文档完整性 3 | README 七节 + 依赖行 | E1 | 删一节 → 红 |
| 资源可复用性 4 | 模板 + 规则四条键 + schema | E2 | 模板非法 JSON → 红 |
| 分享推广价值 3 | `worked_example` 四组数字 | E3 | 改一个数字 → 红 |

## 4. 自验证报告（实测）

```
演练 1/1   见证 15/15   变异 15/15   负样本 6/6   契约 3/3   重复 9/9   两轮一致 是
```

详见仓库内 `audit_report.json` 与 `tools/audit.py`。

## 5. 回归

- `PASS 247/247`（≥240，本地合成夹具）：G1 + F1–F15 + N1–N6 + S1–S4 + R1–R3 +
  M1 + I1–I2 + 负样本 6 条 + 变异 15 条 + 契约 3 形 + 包自检。
- 只增不改：G1/F3/F4/F10/F12/F15 六组剥离新增键后与 v1.4.0 逐键一致。

## 6. 提交记录

- 形态：7 个 UTF-8 文本文件、`outputs/` 根一个 `SKILL.md`、无 `.pyc`/二进制/符号
  链接/包内 `.jsonl`。
- 提交命令：`playground submit --challenge-id challenge-1e85736f --outputs <7 文件暂存> --raw-messages native_trace.jsonl --model deepseek-v4.1-flash-1017 --harness dsh --bundle-out /tmp/v150.zip`
- attempt：**150550**（2026-12-08T07:38:28+00:00 创建，北京时间 15:38）
- 包：`/tmp/v150.zip`，`bundle_sha256=d21949a419b497e910f465b74b87804f0ccc7ed92c671a1811c807be5b329a19`，
  4,301,238 字节；技能载荷 7 个 UTF-8 文本文件、175,542 字节，`outputs/` 恰好 7 个文件。
- 轨迹：`native_trace.jsonl`（本次构建会话真实 conversation-record 导出，553 条，
  `playground trace validate` → `valid=true`，令牌脱敏）。
- 配额（平台返回，照原样）：`policy=contest-rounds-v5-20261203-bohr-dec-5`、`limit=5`、
  `used=3`、`refused=false`。
- 提交身份核对：`attempt.modelTag=deepseek-v4.1-flash-1017`、`attempt.harness=dsh`、
  `rawMessagesAvailable=true`、`countsTowardQuota=false`。
- 健康检查（提交前只读）：2026-12-08 15:40 北京时间；本题最近一条 `scored` 为
  **150324，68.6667**（2026-12-08 10:10 北京时间提交 / 11:05 出分）；本账号本题无在途
  attempt。
- 首轮（2026-12-08 16:46 北京时间单次 `status`）：`status=pending_review`、`execStatus=failed`、
  `score=0`、`harbor_status=evaluation_error`、`non_scored_subtype=evaluation_error`、
  `state=failed`、`scoreIsFinal=false`、`execLog` 为 `STANDALONE_INGRESS … "copied": true …
  "files": 7` 后接 `Standalone evaluation failed: JudgeUnavailable`、`return_code=1`、
  `timed_out=False`。包已通过入站，失败在判官启动。
- **重跑后出分**（2026-12-08 17:00 北京时间单次 `status`）：`status=scored`、`score=70.3333`、
  `harbor_status=scored`、`harbor_reward=0.70333333`、`harbor_errors=0`、`scoringState.state=final`、
  `scoreIsFinal=true`、`updatedAt=2026-12-08T08:59:17+00:00`（北京时间 16:59）。
  同一 attempt 的 `resultsJson` 里仍留着首轮的 `non_scored_subtype="evaluation_error"` 与
  `score_is_final=false`，是平台侧「失败后再判」留下的混合字段；按四字段规则
  （`status` / `harbor_status` / `scoreIsFinal` / `state`）判为**已出分 70.3333**。
  终分高于 v1.4.0 的 68.6667，成为本题新的最高终分。

<!-- platform-verbatim attempt=150550 -->
**12 分钟，北京时间 2026-12-08 15:50**
```
status: submitted
resultsJson: null
scoringState: {"actionNeeded": false, "displayScore": null, "overrideInEffect": false, "provisionalScore": null, "scoreIsFinal": false, "scoreMax": 100, "state": "evaluating", "workerStatus": "evaluating", "zeroEvidence": {}, "zeroReason": null}
execLog: None
```

**30 分钟，北京时间 2026-12-08 16:08**
```
status: submitted
resultsJson: null
scoringState: {"actionNeeded": false, "displayScore": null, "overrideInEffect": false, "provisionalScore": null, "scoreIsFinal": false, "scoreMax": 100, "state": "evaluating", "workerStatus": "evaluating", "zeroEvidence": {}, "zeroReason": null}
execLog: None
```

**终态，北京时间 2026-12-08 16:46（提交后约 68 分钟）**
```
status: pending_review
execStatus: failed
score: 0
resultsJson: {"harbor_status": "evaluation_error", "harbor_reward": null, "harbor_score": null, "harbor_errors": 0, "non_scored_subtype": "evaluation_error", "scored_by": "playground-worker/harbor-lbg"}
scoringState: {"displayScore": null, "scoreIsFinal": false, "state": "failed", "scoreMax": 100, "overrideInEffect": false}
execLog:
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": true, "credential_values_omitted": [redacted]], "source_path": "[internal-path]", "submission_sha256": "357743ab9c75b52194d35834cbbbdfeece0c9b2eeb3dc2dedaf9afff5e387d80", "files": 7}
Standalone evaluation failed: JudgeUnavailable

[verifier test-stderr]
[harbor] verifier return_code=1
[harbor] verifier timed_out=False
updatedAt: 2026-12-08T08:17:55+00:00
```


**重跑后的终态，北京时间 2026-12-08 17:00**
```
status: scored
score: 70.3333
execStatus: completed
outcome: partial
resultsJson: {"harbor_status": "scored", "harbor_score": 70.333333, "harbor_reward": 0.70333333, "harbor_errors": 0, "non_scored_subtype": "evaluation_error", "score_is_final": false, "scored_by": "playground-worker/harbor-lbg"}
scoringState: {"displayScore": 70.3333, "scoreIsFinal": true, "state": "final", "scoreMax": 100, "overrideInEffect": false}
updatedAt: 2026-12-08T08:59:17+00:00
```
（`execLog` 仍为上一段的首轮失败原文；`non_scored_subtype` 与 `score_is_final` 是首轮残留字段，与
`status` / `scoringState` 不一致，以四字段规则判为已出分。）

<!-- /platform-verbatim attempt=150550 -->
