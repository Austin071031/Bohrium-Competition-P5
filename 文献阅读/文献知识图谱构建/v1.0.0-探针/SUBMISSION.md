# v1.0.0-探针

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `product-arena-10-760d1a0b` |
| Attempt ID | `137619` |
| 方向 | 探针/骨架 |
| 评分点 | 实际效果 40（任务完成度 15、结果正确性 15、结果完整性 5、结果可核验性 5）；使用增益 25（质量增益 15、效率增益 5、增益可验证性 5）；创新增益 15（新增能力 5、方法改进 5、创新证据 5）；可靠体验 10（调用与易用性 3、运行稳定性 4、异常处理 3）；生态贡献 10（文档完整性 3、资源可复用性 4、分享推广价值 3）。GitHub 公开链接附加分 5 分不领。 |
| 父版本 | 无 |
| 本地检查（夹具运行前，py_compile） | 0 |
| 本地检查（夹具运行后退出码） | 0 |
| 状态 | evaluation_error |
| 得分 | evaluation_error |
| 查询命令 | `playground status --attempt-id 137619 --json` |
| 查询时间（北京时间） | 2026-12-24 10:57 |

夹具：`/workspace/bohr-p5-kaohuang/work/product-arena-10-760d1a0b/fixture/`（`/input/case.json`、`task.md`、两篇自拟材料、`corpus-manifest.json`、`material.json`、`secondary-publisher.xml`）。主产物 `/app/output/result.json` 已写出，含 `case_id` 与 `output_contract`，`status=partial`。

- 提交时间（北京时间 / Asia/Shanghai）：2026-12-02 23:35:03
- 状态：evaluation_error（`resultsJson.harbor_status` 与 `non_scored_subtype` 均为 `evaluation_error`；外层 `score = 0` 且 `scoreIsFinal = false`，不作 0 分处理）
- 查询命令：`playground status --attempt-id 137619 --json`

<!-- platform-verbatim attempt=137619 -->
评语（原文）：Harbor verifier terminated without a scored result; normalized subtype=evaluation_error
execLog：
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": true, "credential_values_omitted": [redacted]], "source_path": "[internal-path]", "submission_sha256": "8812a97eae246e091d9679faf5fd7b3b235fdf2d87dcfe5bc2d7ba3adc178573", "files": 3}
Standalone evaluation failed: JudgeUnavailable

[verifier test-stderr]
[harbor] verifier return_code=1
[harbor] verifier timed_out=False
harbor_status：evaluation_error｜non_scored_subtype：evaluation_error｜scoreIsFinal：false｜state：failed
<!-- /platform-verbatim attempt=137619 -->
