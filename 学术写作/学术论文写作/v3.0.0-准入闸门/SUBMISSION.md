# 来源准入闸门

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `challenge-308a6fdc` |
| Attempt ID | `165919`（已出分）；`163863`（evaluation_error，不计 0 分） |
| 状态 | 165919：scored（`status: scored`，`harbor_status: scored`，`scoreIsFinal: true`，`state: final`）；163863：evaluation_error（`status: pending_review`，`harbor_status` 与 `non_scored_subtype` 均为 evaluation_error，`scoreIsFinal: false`，`state: failed`） |
| 得分 | 165919：65 / 100；163863：—（外层 score 0，不计 0 分） |
| 提交时间（北京时间） | 165919：2026-12-16 10:36；163863：2026-12-15 14:06 |
| 状态更新时间（北京时间） | 165919：2026-12-17 04:25；163863：2026-12-16 00:30 |
| 查询时间（北京时间） | 2026-12-18 10:21 |
| 查询命令 | `playground status --attempt-id 165919 --json`；`playground status --attempt-id 163863 --json` |
| 评语（165919） | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 评语（163863） | （无） |

`163863` 的 execLog 为 `Standalone evaluation failed: JudgeUnavailable`，不含「未进入沙箱评测」「未收到提交包」「已被后续提交取代」。`165919` 的 execLog 为空。两号都是本版本 12 月月赛提交；此前版本目录被技能说明覆盖后丢掉 Attempt 表，本次按原绑定写回。

<!-- platform-verbatim attempt=165919 -->
```
评语：Received and graded in full. Solid — refine for a more complete and rigorous solution.
execLog：（空）
```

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

`scripts/admit.py`（`scripts/run.py` 同参数转发）读取 `/input/case.json`、`task.md` 和材料。标题逐行识别：Markdown `#` 标题、纯文本章节行和 DOCX 标题样式都起章，标题后不空行也不会吞掉正文。表的单元格原样抄写，不计算均值或相关；多份列不同的 CSV 各自成表；同一记录的两个数值写成 `[CONFLICT]`，不选边。初稿里的新数字、材料外的因果句、本地题录对不上的引用（含括号多引用、`Name et al. (Year)`、`\cite{key}`）记为 hold，不写入正文。比例（`8:1:1`）、摩尔浓度（`1.0 M`）和 `Table 1` 之类标签不按裸数字处理。缺章节写 `[MISSING]`。`/app/output/result.json` 带 `case_id` 和 `output_contract` 的全部字段，未完成时 `status` 为 `partial`；`case.json`/`task.md` 读不到时仍写 partial 结果，不崩。

## 好效果

合成示例（不是正式案例）里，初稿写了 180 mAh/g 和 “caused”。跑完后的 `manuscript.md` 不含这两处；`results.csv` 的 151 与 149 同时出现在冲突行里。`python3 scripts/selftest.py` 覆盖合成示例和标题无空行、比例/摩尔浓度、多引用漏检、多 CSV、纯文本标题回归。对照是同一份合成初稿，不是平台白板。
