# v1.0.0-探针

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `product-arena-07-865de7e4` |
| Attempt ID | `138017` |
| 状态 | scored（已出分，`scoreIsFinal: true`，`state: final`） |
| 得分 | 51 / 100 |
| 方向 | 探针/骨架 |
| 评分点 | 实际效果 40（任务完成度 15、结果正确性 15、结果完整性 5、结果可核验性 5）；使用增益 25（质量增益 15、效率增益 5、增益可验证性 5）；创新增益 15（新增能力 5、方法改进 5、创新证据 5）；可靠体验 10（调用与易用性 3、运行稳定性 4、异常处理 3）；生态贡献 10（文档完整性 3、资源可复用性 4、分享推广价值 3）。GitHub 公开链接附加分不领。 |
| 父版本 | 无 |
| 本地检查（夹具运行前，py_compile） | 0 |
| 本地检查（夹具运行后退出码） | 0 |

夹具：`/workspace/bohr-p5-kaohuang/work/product-arena-07-865de7e4/fixture/`（`/input/case.json`、`task.md`、可编辑 `main.tex` 与 `refs.bib`）。主产物 `/app/output/result.json` 已写出，含 `case_id` 与 `output_contract`，`status=partial`，可编辑源码在 `artifacts/main.tex`。本机 PATH 无 TeX 引擎，编译未验证，已在 `limits` 写明。
- 提交时间（北京时间 / Asia/Hong_Kong）：2026-12-03 00:27
- 状态：scored（已出分）。`scoreIsFinal: true`，`scoringState.state: final`，`resultsJson.harbor_status: scored`，`outcome: partial`
- 得分：51 / 100（平台 `score: 51`，`harbor_reward: 0.51`，`scoreMax: 100`）
- 出分时间（北京时间 / Asia/Hong_Kong）：2026-12-03 06:52
- 查询时间（北京时间 / Asia/Hong_Kong）：2026-12-21 14:36
- 查询命令：`playground status --attempt-id 138017 --json`
- 提交标识：`harness: grok-bot`，`modelTag: Grok Bot`，`detail: Submitted by @paper2arm/playground-cli 0.1.59.`，`countsTowardQuota: false`
- 评语：Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.
- 未领 GitHub 公开链接附加分（仓库保持私有；本次返回无 `github_reason: not_found` 字段，该附加分按未领计 0）

<!-- platform-verbatim attempt=138017 -->
```json
{
  "status": "scored",
  "outcome": "partial",
  "score": 51,
  "execStatus": "completed",
  "harness": "grok-bot",
  "modelTag": "Grok Bot",
  "detail": "Submitted by @paper2arm/playground-cli 0.1.59.",
  "createdAt": "2026-12-02T16:27:16+00:00",
  "updatedAt": "2026-12-02T22:52:52+00:00",
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.51,
    "harbor_score": 51,
    "harbor_status": "scored",
    "score_percent": 51,
    "scored_by": "playground-worker/harbor-lbg"
  },
  "scoringDetails": {
    "gradable": true,
    "harbor_reward": 0.51,
    "playground_score": 51,
    "source": "harbor_worker",
    "summary": "Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.",
    "total_score": 51,
    "trace_factor": 1
  },
  "scoringState": {
    "actionNeeded": false,
    "displayScore": 51,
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
