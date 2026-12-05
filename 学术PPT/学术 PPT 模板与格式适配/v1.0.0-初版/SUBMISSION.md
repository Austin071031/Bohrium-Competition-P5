# v1.0.0-初版 提交记录

| 字段 | 值 |
| --- | --- |
| Attempt ID | 138687 |
| 挑战 ID | ppt-710fbc72 |
| 方向 | 74063 原样 |
| 父版本 | 74063 |
| 源提交 | be36a0197097e7f8e313f7edb0154d11be8acaad |
| 本地 selftest 退出码 | 0 |
| 状态 | evaluation_error |
| 得分 | evaluation_error |
| 查询命令 | `playground status --attempt-id 138687 --json`（2026-12-05 15:23 北京时间查询一次） |

解决的科研问题是把论文和指定模板套成可编辑、可核对的学术汇报。怎么运行是 SKILL.md 里的那条 run 命令：`python3 "$ROOT/scripts/adapt_deck.py" run --input /input --work /app/work --output /app/output`。输入是 /input/case.json、task.md 和案例材料。输出是 /app/output 的 deck.pptx、result.json、evidence_map.json 和备注。相对手工完成，少做的一步是按模板母版逐页套版并给每页主张留下 file:line。

## 平台回读

- resultsJson.harbor_status：`evaluation_error`；non_scored_subtype：`evaluation_error`；scoringState.scoreIsFinal：false；scoringState.state：failed。外层 score 为 0 但不是 0 分成绩，记 evaluation_error。
- zeroReason：无（null）；scoringDetails：无（null）。
- execLog 显示 Harbor verifier return_code=125：`lbg exec poll failed permanently … sandbox exec failed: ConnectTimedout`，属沙箱执行层连接超时，未进入有效评测。

<!-- platform-verbatim attempt=138687 -->
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": true, "credential_values_omitted": [redacted]], "source_path": "[internal-path]", "submission_sha256": "65d6193504ac0ab9ff8ff1a2e31cad8319a0fef71410ec61b8cdb9c0ee4f9055", "files": 10}

[verifier test-stderr]
[harbor] verifier return_code=125
[harbor] verifier timed_out=False
[harbor] exec stderr:
lbg exec poll failed permanently: lbg exec returned no exit code; treating the command as failed, not as success (`sandbox exec` failed: <html>
<head><title>ConnectTimedout</title></head>
<body>
<center><h1>ConnectTimedout</h1></center>
</body>
</html>: This error is likely due to exceeding 'timeout' — the total time a long running request (like process or directory watch) can be active — or 'request_timeout'. You can modify these by passing 'timeout' or 'request_timeout' when making the request. Use '0' to disable the timeout.)
