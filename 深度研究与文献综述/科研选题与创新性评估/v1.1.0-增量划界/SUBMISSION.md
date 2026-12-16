# SUBMISSION - Novelty boundary dossier

- 挑战：`challenge-041f89c5` 科研选题与创新性评估（深度研究与文献综述）
- 技能名：`novelty-boundary-dossier`（下游增量划界方向）
- 版本：1.0.0
- GitHub：https://github.com/Austin071031/Bohrium-Competition-P5/tree/main/深度研究与文献综述/科研选题与创新性评估/v1.1.0-增量划界

## 好任务

"这个创新点没人做过"是关于别人工作的断言，却往往是全文最没有依据的一句。真实失败形式有三种：把方法上的旧方案当新方法；把应用场景迁移说成理论创新；把"检索不到"直接写成"尚无人研究"。

这道题要求创新点与最近的工作逐条划清边界。难的不是列出文献，而是给出**判据**：这条创新陈述，到底被哪篇工作覆盖了，覆盖在哪个维度上，还剩多少没被覆盖。

## 好作品

`novelty-boundary-dossier` 只做一件事：把"新在哪"变成可算的边界。

1. **五维画像**：设想的任务/方法/数据/评价/结论，与每篇已有工作逐一画像。没写的维度是 `unknown`，不用别的维度反推——反推就是造比较。
2. **逐维 delta**：每个维度判 `same` / `differs` / `unknown`，`delta_score` 是 differs 的维度数。无法直接比较的工作标 `not_directly_comparable`，并写明是哪个维度缺失导致不能比。
3. **增量分型**：每条创新陈述归为方法/数据/场景/结论增量，并记录是 case 声明的还是从措辞推断的（`type_origin`）。
4. **覆盖判定**：看已有工作是否已经在声称的维度上出现过这条陈述的**区别性术语**。≥75% 为 `covered_by`，≥25% 为 `partially_covered`，都不沾为 `not_covered`，维度缺失为 `unverifiable`。这一层专门抓"措辞是新的、组件是旧的"。
5. **给决策**：`go` / `revise` / `no_go` / `undetermined` 由覆盖状态直接算出。任一条被覆盖即 `revise` 并点名要撤或要收窄的条目；`go` 需要无覆盖且最近工作至少差 2 个维度。

输入输出：读 `/input/case.json`（`idea` / `contributions` / `prior_works`，字段名有别名容错）与 `/input/task.md`；写 `/app/output/result.json`，另出 `comparison_matrix.csv` 与 `dossier.md`。

适用条件：有设想 + 有对照工作集。不适用：判可行性、判数据/算力/时间窗——那是 `topic-premise-audit` 的事。

## 好效果

本机合成示例端到端跑通（示例工作与条目均为虚构，非平台案例）：

```
python3 scripts/run.py --input examples/synthetic --work /tmp/w --output /tmp/o
DONE: /tmp/o/result.json  decision=revise  works=4  contributions=5
```

| 指标 | 值 |
| --- | --- |
| 对照工作 | 4 |
| 创新陈述 | 5 |
| 完全覆盖 | 0 |
| 部分覆盖 | 4 |
| 未覆盖 | 1 |
| 最近工作 | W3（delta 5） |

示例里最关键的一条是 C5："首次把 patch 方法用于临床生命体征"。矩阵显示 W4 已经在该场景上做 patch 编码，因此这条场景创新只能是 `partially_covered`，决策落在 `revise` 而非 `go`，并点名 W4。基础 Agent 通常会照抄"首次应用"这句而不提 W4。

自检：`python3 scripts/selftest.py` → `selftest PASS 29/29`，用五个夹具分别把决策逼到 `revise` / `no_go` / `go` / `undetermined` / 字符串工作降级，另加确定性复跑。

诚实边界：本机示例为合成示例；`uncertainty.scope` 在输出里写明"新颖性仅相对于本 case 提供的工作集，未做检索，不主张全局新颖"。未据此写任何平台分数。

## 平台运行契约

- 输入：`/input/case.json`、`/input/task.md`
- 工作区：`/app/work`（写 `profiles.json`）
- 输出：`/app/output/result.json`，含 `case_id` 与全部 `output_contract` 字段
- 降级：无对照工作 / 无创新陈述 / 对照工作全无维度 → `partial` + `undetermined`；异常 → `failed` + traceback 写入 `dossier.md`，仍写出可解析的 `result.json`
- 依赖：Python 3 标准库；不联网、不调用模型、输出确定

## 版本与提交记录

| Attempt ID | 状态 | 得分 | 覆盖维度 | 一句话方向 |
| --- | --- | --- | --- | --- |
| 163412 | evaluation_error（`harbor_status: evaluation_error`、`non_scored_subtype: evaluation_error`，`JudgeUnavailable`；不算已出分，外层 `score: 0` 不是 0 分） | 无 | 实际效果 40 / 使用增益 25 / 创新增益 15 / 可靠体验 10 / 生态贡献 10 | 方向二·下游增量划界：五维比较矩阵（task/method/data/evaluation/conclusion）+ 逐维 delta + 增量四型分型 + 区别性术语覆盖判定 + go/revise/no_go 决策；`uncertainty.scope` 限缩为相对提供工作集；selftest PASS 29/29 |

### 提交记录（北京时间 2026-12-15 10:15 提交，2026-12-15 17:54 更新）

- 查分命令：`playground status --attempt-id 163412 --json`（北京时间 2026-12-16 17:33 查询，只查一次）
- attempt_id：`163412`；attempt_url：https://play.bohrium.com/#challenge/challenge-041f89c5
- 包：`bundle_sha256 88661606b8b603d6116a35ad0b1a30f106af387c611749ea296056a1fcfb3495`，`bytes 41277`
- 提交分支：`main`（题目目录 `v1.1.0-增量划界/`）

<!-- platform-verbatim attempt=163412 -->
`playground status --attempt-id 163412 --json` 原文关键字段（2026-12-16 17:33 北京时间查询）：

```json
"status": "pending_review",
"outcome": null,
"execStatus": "failed",
"score": 0,
"countsTowardQuota": false,
"createdAt": "2026-12-15T02:15:02+00:00",
"updatedAt": "2026-12-15T09:54:57+00:00",
"resultsJson": {"final_score": null, "harbor_errors": 0, "harbor_reward": null,
                "harbor_score": null, "harbor_status": "evaluation_error",
                "non_scored_subtype": "evaluation_error", "score_is_final": false,
                "score_percent": null, "scored_by": "playground-worker/harbor-lbg"},
"scoringState": {"actionNeeded": null, "displayScore": null, "overrideInEffect": false,
                 "provisionalScore": null, "scoreIsFinal": false, "scoreMax": 100,
                 "state": "failed", "zeroReason": null},
"scoringDetails": null
```

execLog 原文：

```
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["/app/submission", "[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": false, "credential_values_omitted": [redacted], "submission_sha256": "afd000b1935401f79621f98757df50ff45519d88c41cebdd997f178738cec351", "files": 13}
Standalone evaluation failed: JudgeUnavailable

[verifier test-stderr]
[harbor] verifier return_code=1
[harbor] verifier timed_out=False
```

<!-- platform-verbatim-end attempt=163412 -->

## 成绩回写（2026-12-16 17:33 北京时间）

| Attempt ID | 状态 | 得分 | 查询命令 |
| --- | --- | --- | --- |
| 163412 | evaluation_error（`JudgeUnavailable`，不算已出分） | 无（外层 `score: 0` 不是 0 分） | `playground status --attempt-id 163412 --json` |

- 分类依据：`resultsJson.harbor_status: evaluation_error` 且 `non_scored_subtype: evaluation_error`；`scoringState.scoreIsFinal: false`、`state: failed`。按分类规则不算已出分，也不记 0 分。
- 失败发生在判官启动阶段（`JudgeUnavailable`），不是包结构被拒；`files: 13` 与包内提交内容一致。不原样重交。
- 本题榜单（`GET /api/leaderboard?challenge_id=challenge-041f89c5`）：rank 17，榜单分 66（由已出分的 163408 计入；仓库最高终分 66，两者一致）。
