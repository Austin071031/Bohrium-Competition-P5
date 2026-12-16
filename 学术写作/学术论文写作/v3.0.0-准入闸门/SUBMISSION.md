# 来源准入闸门

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `challenge-308a6fdc` |
| Attempt ID | `163863` |
| 状态 | evaluation_error（`status: pending_review`，`resultsJson.harbor_status: evaluation_error`，`non_scored_subtype: evaluation_error`，`scoreIsFinal: false`，`state: failed`） |
| 得分 | —（evaluation_error，未出分；外层 score 0 不计 0 分） |
| 提交时间（北京时间） | 2026-12-15 14:06 |
| 状态更新时间（北京时间） | 2026-12-16 00:30 |
| 查询时间（北京时间） | 2026-12-16 09:48 |
| 查询命令 | `playground status --attempt-id 163863 --json` |

提交时间 2026-12-15 14:06，状态更新时间 2026-12-16 00:30（均为北京时间）。`163863` 的 execLog 为 `[Harbor Verifier Failure]` / `Standalone evaluation failed: JudgeUnavailable`，不含「未进入沙箱评测」「未收到提交包」「已被后续提交取代」等字样。评语为空。

<!-- platform-verbatim attempt=163863 -->
```
评语：（无）
execLog:
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["/app/submission", "[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": false, "credential_values_omitted": [redacted]], "submission_sha256": "c3e172d5ff22c5565d4db9946401b2717650e95a5387c8c0171033f5b2af5b69", "files": 13}
Standalone evaluation failed: JudgeUnavailable

[verifier test-stderr]
[harbor] verifier return_code=1
[harbor] verifier timed_out=False
```

## 好任务

学术写作里，基础 Agent 会在初稿里补上材料没有的数字和因果。这道题要的是一份还能改的章节稿，同时每个数字和引用都能回到给定材料。本题只做准入：没通过的句子不进正文。

## 好作品

`scripts/admit.py` 读取 `/input/case.json`、`task.md` 和材料。表的单元格原样抄写，不计算均值或相关。同一记录的两个数值写成 `[CONFLICT]`，不选边。初稿里的新数字、材料外的因果句、本地题录对不上的引用记为 hold，不写入正文。缺章节写 `[MISSING]`。`/app/output/result.json` 带 `case_id` 和 `output_contract` 的全部字段，未完成时 `status` 为 `partial`。

## 好效果

合成示例（不是正式案例）里，初稿写了 180 mAh/g 和 “caused”。跑完后的 `manuscript.md` 不含这两处；`results.csv` 的 151 与 149 同时出现在冲突行里。对照是同一份合成初稿，不是平台白板。
