# v1.0.0-探针

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `challenge-f35e4ca5` |
| Attempt ID | `137547` |
| 方向 | 探针/骨架 |
| 评分点 | 实际效果 40（任务完成度 15、结果正确性 15、结果完整性 5、结果可核验性 5）；使用增益 25（质量增益 15、效率增益 5、增益可验证性 5）；创新增益 15（新增能力 5、方法改进 5、创新证据 5）；可靠体验 10（调用与易用性 3、运行稳定性 4、异常处理 3）；生态贡献 10（文档完整性 3、资源可复用性 4、分享推广价值 3）。GitHub 公开链接附加分 5 分不领。 |
| 父版本 | 无 |
| 本地检查（夹具运行前，py_compile） | 0 |
| 本地检查（夹具运行后退出码） | 0 |
| 状态 | evaluation_error |
| 得分 | 无（未计分） |
| 查询时间（北京时间） | 2026-12-24 09:12 |

夹具：`/workspace/bohr-p5-kaohuang/work/challenge-f35e4ca5/fixture/`（`/input/case.json`、`task.md`、原图 `figure1.png`、原表 `table1.csv`）。主产物 `/app/output/result.json` 已写出，含 `case_id` 与 `output_contract`，`status=partial`。

- 提交时间（北京时间 / Asia/Hong_Kong）：2026-12-02 23:21
- 状态：evaluation_error（评测失败，未出分；外层 score 为 0 且 scoreIsFinal 为 false，不计为 0 分）
- 得分：无（harbor_status=evaluation_error，non_scored_subtype=evaluation_error）
- 查询命令：`playground status --attempt-id 137547 --json`
- 查询时间（北京时间 / Asia/Hong_Kong）：2026-12-03 11:05
- 失败原因（平台原文摘要）：`Standalone evaluation failed: JudgeUnavailable`（`[harbor] verifier return_code=1`，未超时）

<!-- platform-verbatim attempt=137547 -->
评语（原文）：无（平台未对该 attempt 给出评语）
harbor_status：evaluation_error；non_scored_subtype：evaluation_error；scoringState.state：failed；scoreIsFinal：false；scoreMax：100
execLog：
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": true, "credential_values_omitted": [redacted]], "source_path": "[internal-path]", "submission_sha256": "f06e9b6025289b91dcae3e63452652eb4a12982db98b326c2a240684069e70f6", "files": 3}
Standalone evaluation failed: JudgeUnavailable

[verifier test-stderr]
[harbor] verifier return_code=1
[harbor] verifier timed_out=False
<!-- /platform-verbatim attempt=137547 -->
