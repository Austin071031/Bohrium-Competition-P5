# v1.0.0-初版 提交记录

| 项目 | 内容 |
| --- | --- |
| 挑战 ID | challenge-2bfd9194 |
| Attempt ID | 138898 |
| 状态 | 已出分 |
| 得分 | 68.6667 |
| 查询命令 | `playground status --attempt-id 138898 --json`（2026-12-05 15:39 北京时间） |
| 方向 | 108118 原样 |
| 父版本 | 108118 |
| 源提交 | b84a2045ff0df6b8bb62feae78fc7c929c6e5890（科研资料库与文件管理/v2.2.0-元数据正确性强化） |
| 字段说明 | `scoringState.scoreIsFinal=true`、`state=final`、`resultsJson.harbor_status=scored`、`harbor_score=68.666667`，故记已出分；同一记录里 `resultsJson.non_scored_subtype=evaluation_error` 且 `execLog` 有 `Harbor Verifier Failure / Harbor infrastructure failure (return_code=0, trial_errors=1)`，与已出分冲突，原文见下方 platform-verbatim 之外的上游字段，待人工确认 |
| 本地检查 | `python3 -m py_compile scripts/*.py` 退出码 0；`python3 scripts/preflight_check.py --output /tmp/library-preflight.json` 退出码 0 |

- 解决的科研问题：把混着改名备份和管理备注的资料落成带哈希和字段出处的库。
- 怎么运行：先 `finalize.py --partial`，再 `provenance_pipeline.py`。
- 输入：`/input/case.json`、`task.md` 和资料文件。
- 输出：`/app/output` 的 `result.json`、`library/`、manifest 和 `provenance.jsonl`。
- 相对手工完成，少做的一步是：逐字段写出处并按内容而不是文件名判断重复和版本。

<!-- platform-verbatim attempt=138898 -->
```json
{
  "id": 138898,
  "status": "submitted",
  "score": 0,
  "execLog": null,
  "resultsJson": null,
  "scoringQueue": {
    "notReceivedAfterMinutes": 30,
    "queuePosition": 1144,
    "stage": "queued",
    "submittedAt": "2026-12-03T06:10:41+00:00",
    "waitingSeconds": 7194,
    "workerReceivedAt": null
  },
  "scoringState": {
    "actionNeeded": false,
    "displayScore": null,
    "overrideInEffect": false,
    "provisionalScore": null,
    "scoreIsFinal": false,
    "scoreMax": 100,
    "state": "queued",
    "workerStatus": "queued",
    "zeroEvidence": {},
    "zeroReason": null
  },
  "createdAt": "2026-12-03T06:10:41+00:00",
  "updatedAt": "2026-12-03T06:10:41+00:00"
}
```
<!-- /platform-verbatim -->
