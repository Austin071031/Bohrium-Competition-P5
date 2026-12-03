# v1.0.0-探针

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `product-arena-01-5a9928c1` |
| Attempt ID | `137595` |
| 方向 | 探针/骨架 |
| 评分点 | 实际效果 40（任务完成度 15、结果正确性 15、结果完整性 5、结果可核验性 5）；使用增益 25（质量增益 15、效率增益 5、增益可验证性 5）；创新增益 15（新增能力 5、方法改进 5、创新证据 5）；可靠体验 10（调用与易用性 3、运行稳定性 4、异常处理 3）；生态贡献 10（文档完整性 3、资源可复用性 4、分享推广价值 3）。GitHub 公开链接附加分 5 分不领。 |
| 父版本 | 无 |
| 本地检查（夹具运行前，py_compile） | 0 |
| 本地检查（夹具运行后退出码） | 0 |

夹具：`/workspace/bohr-p5-kaohuang/work/product-arena-01-5a9928c1/fixture/`（`/input/case.json`、`task.md`、无预抽取文本旁路的 `paper.pdf`）。主产物 `/app/output/result.json` 已写出，含 `case_id` 与 `output_contract`，`status=partial`。
- 提交时间（北京时间 / Asia/Hong_Kong）：2026-12-02 23:31
- 状态：evaluation_error（评测异常，未出分）
- 得分：无（`harbor_status = evaluation_error`、`non_scored_subtype = evaluation_error`、`scoreIsFinal = false`，外层 `score = 0` 不作 0 分成绩，本轮不计入已出分次数）
- 最近查询（北京时间）：2026-12-03 11:15
- 查询命令：`playground status --attempt-id 137595 --json`

## 平台原文（attempt 137595）

<!-- platform-verbatim attempt=137595 -->

`scoringDetails` 为空，无评分摘要；`execLog` 原文如下。

```
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": true, "credential_values_omitted": [redacted]], "source_path": "[internal-path]", "submission_sha256": "1deece14c32102fb55fc93c3eebb396b2d05312ace881cf8b321d3fc8bf36d05", "files": 3}
Standalone evaluation failed: RuntimeError

[verifier test-stderr]
[harbor] verifier return_code=1
[harbor] verifier timed_out=False
```
