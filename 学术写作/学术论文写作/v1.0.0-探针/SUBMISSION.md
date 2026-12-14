# v1.0.0-探针

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `challenge-308a6fdc` |
| Attempt ID | `138086` |
| 状态 | scored（已出分，`scoreIsFinal: true`，`state: final`） |
| 得分 | 55.6667 / 100 |
| 方向 | 探针/骨架 |
| 评分点 | 实际效果 40（任务完成度 15、结果正确性 15、结果完整性 5、结果可核验性 5）；使用增益 25（质量增益 15、效率增益 5、增益可验证性 5）；创新增益 15（新增能力 5、方法改进 5、创新证据 5）；可靠体验 10（调用与易用性 3、运行稳定性 4、异常处理 3）；生态贡献 10（文档完整性 3、资源可复用性 4、分享推广价值 3）。GitHub 公开链接附加分 5 分不领。 |
| 父版本 | 无 |
| 本地检查（夹具运行前，py_compile） | 0 |
| 本地检查（夹具运行后退出码） | 0 |

夹具：`/workspace/bohr-p5-kaohuang/work/challenge-308a6fdc/fixture/`（`/input/case.json`、`task.md`、无预抽取文本旁路的 `figure_caption.pdf`）。主产物 `/app/output/result.json` 与可编辑稿件 `manuscript.md` 已写出，含 `case_id` 与 `output_contract`，`status=partial`。
- 提交时间（北京时间 / Asia/Hong_Kong）：2026-12-03 00:38
- 状态：scored（已出分）。`scoreIsFinal: true`，`scoringState.state: final`，`resultsJson.harbor_status: scored`，`outcome: partial`
- 得分：55.6667 / 100（平台 `score: 55.6667`，`harbor_reward: 0.55666667`，`scoreMax: 100`）
- 出分时间（北京时间 / Asia/Hong_Kong）：2026-12-03 09:20
- 查询时间（北京时间 / Asia/Hong_Kong）：2026-12-14 19:16
- 查询命令：`playground status --attempt-id 138086 --json`
- 提交标识：`harness: cursor-agent`，`modelTag: grok-bot`，`detail: Submitted by @paper2arm/playground-cli 0.1.59.`，`countsTowardQuota: false`
- 评语：Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.
- 未领 GitHub 公开链接附加分 5 分（仓库保持私有；本次返回无 `github_reason: not_found` 字段，该 5 分按未领计 0）

<!-- platform-verbatim attempt=138086 -->
```json
{
  "status": "scored",
  "outcome": "partial",
  "score": 55.6667,
  "execStatus": "completed",
  "harness": "cursor-agent",
  "modelTag": "grok-bot",
  "detail": "Submitted by @paper2arm/playground-cli 0.1.59.",
  "createdAt": "2026-12-02T16:38:40+00:00",
  "updatedAt": "2026-12-03T01:20:15+00:00",
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.55666667,
    "harbor_score": 55.666667000000004,
    "harbor_status": "scored",
    "score_percent": 55.666667,
    "scored_by": "playground-worker/harbor-lbg"
  },
  "scoringDetails": {
    "gradable": true,
    "harbor_reward": 0.55666667,
    "playground_score": 55.666667,
    "source": "harbor_worker",
    "summary": "Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.",
    "total_score": 55.666667,
    "trace_factor": 1
  },
  "scoringState": {
    "actionNeeded": false,
    "displayScore": 55.6667,
    "overrideInEffect": false,
    "provisionalScore": null,
    "scoreIsFinal": true,
    "scoreMax": 100,
    "state": "final",
    "zeroReason": null
  },
  "execLog": null
}
```

