# SUBMISSION — v2.0.0-增益补齐

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `challenge-308a6fdc` |
| Attempt ID | `162493`（已出分）；`162395`（evaluation_error，不计 0 分） |
| 状态 | 162493：scored（`scoreIsFinal: true`，`state: final`，`harbor_status: scored`）；162395：evaluation_error（`status: pending_review`，`harbor_status` 与 `non_scored_subtype` 均为 evaluation_error，`scoreIsFinal: false`，`state: failed`） |
| 得分 | 162493：58.6667 / 100；162395：—（外层 score 0，不计 0 分） |
| 方向 | 增益补齐：证据与校验 |
| 父版本 | `v1.0.0-探针`（attempt 138086，55.6667 / 100） |
| 提交时间（北京时间） | 2026-12-14 20:32 |
| 出分时间（北京时间，162493） | 2026-12-15 05:33 |
| 查询时间（北京时间） | 2026-12-18 10:21 |
| 查询命令 | `playground status --attempt-id 162493 --json`；`playground status --attempt-id 162395 --json` |
| 评语（162493） | Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution. |
| 提交命令 | `playground submit --challenge-id challenge-308a6fdc --bundle work\pkg2\final.zip --raw-messages work\armcheck\raw_messages.jsonl --model deepseek-v4.1-flash-1017 --harness playground-cli` |
| 提交标识 | `harness: playground-cli`，`modelTag: deepseek-v4.1-flash-1017`，`detail: Submitted by @paper2arm/playground-cli 0.1.61.` |
| 包 | `bundle_sha256: 7833a8aea88cd616f258f0351e16400246f4034505b3c81ab43fb04470af7a4d`，30 文件，55962 字节 |

## 第一轮提交（162395）暴露的问题与修复

第一轮 Skill 臂在真实案例上的审计报告**过度报警**，两处都是假阳性。这两处不改，报告就会把「13 条引用问题」这类噪声摆到评审面前，反而显得不可信。

| 误报 | 原因 | 修复 |
| --- | --- | --- |
| 「未追溯数值」`2009` | 把 `(Cortez et al., 2009)` 里的年份当成结果数值 | 扫数字前先剥掉引用片段 |
| 12 条 `numeric_claim_without_citation` | Methods/Results 里作者自己的实测数字被要求挂引用 | 只在 Introduction/Discussion/Conclusion 要求引用 |

同一份真实输入，修前修后：

| 指标 | 修前 | 修后 |
| --- | --- | --- |
| `numeric_claims` | 14 | 11 |
| `numeric_untraced` | 1（`2009`，假阳性） | 0 |
| `citation_issues` | 13（12 条噪声 + 1 条真孤儿） | 1（只剩真孤儿 `Nebot2015`） |

关键是**修噪声没有削弱检出能力**：基线稿件仍被判 `passed=false`，退出码 1，且精确点出 `0.112` 与 `0.253` 两个错误值。`selfcheck.py` 增两条回归断言锁住这两点（现共 13 项全 PASS）。

## 本版相对父版本改了什么

父版本 55.6667 的短板在「结果可核验性」和「增益可验证性」两处：稿件写出来了，但没法机器判定对错。本版把三类可判定缺陷固化成一条命令，并新增 `--verify` 审计模式。

| 改动 | 对应评分点 |
| --- | --- |
| `--verify` 审计 Agent 已有稿件，不替换它，返回 `passed` 与退出码 | 使用增益·增益可验证性、可靠体验·调用与易用性 |
| 从原材料 CSV 重算均值 / 标准差 / Pearson r / r² / 1−r²，逐个比对成稿里的数值 | 实际效果·结果正确性 |
| 引用解析到 BibTeX 条目并核作者、年份、期刊、DOI；报 dangling / orphan | 实际效果·可核验性 |
| 8 章逐章检查，缺则点名，不补造 | 实际效果·结果完整性 |
| 抽取式补齐章节：逐句原样复用并留 `file:line`，无支撑才 `[MISSING]` | 实际效果·任务完成度 |
| CSV 分隔符嗅探（UCI 用 `;`）、`pH` 不误判缩写、表格行不进正文 | 结果正确性 |

## 真实数据 A/B

同条件（同 `case.json` / `task.md` / `materials/`）两臂对照，详见 `examples/ab-report.md`。

| 检查项 | 基线 Agent | 加载本 Skill |
| --- | --- | --- |
| 必需章节 | 8/8 | 8/8 |
| 数值可追溯 | **否**，2 处四舍五入错误（`r² 0.112` 应为 `0.1116`；`sulphates` SD `0.253` 应为 `0.252`） | **是**，全部通过 |
| 引用解析 | 通过 | 通过，3/3 到真实 DOI |
| 结构化证据 | 无 | `result.json` + 4 份报告 + `verify_report.json` |
| 机器可判定结论 | 无 | `passed=true/false`，退出码 0/1 |

结论按 ponytail 口径如实写：本版**不声称文笔更好**。基线在语言组织上更成熟；本版赢在同一份稿件交给 `--verify` 能拿到确定的 `passed`，而基线稿件实测带着 2 处算错。

## 本地检查

- `python scripts/selfcheck.py` → 13 项全 PASS，退出码 0（含两条审计误报的回归断言）。
- `python scripts/run.py --verify examples/output.sample/manuscript.md --input examples/input --output <tmp>` → 未追溯数值 0、引用问题仅剩真孤儿，退出码 0。
- 真实葡萄酒案例重跑：`numeric_claims` 14→11、`numeric_untraced` 1→0、`citation_issues` 13→1。
- 基线稿件仍判 `passed=false`、退出码 1、点名 `0.112` 与 `0.253`。
- 包内 30 文件 / 55962 字节，无 `results/`、无占位脚本，`outputs/SKILL.md` 在根。

## 已知残留

已提交的 `162493` 包内 `examples/ab-report.md` 仍是旧版本，其中把基线的 `r² ≈ 0.112` 解释为「`0.1116`（−0.334²）应为正确值」——这个说法本身不准确（`(−0.334)² = 0.1116` 舍入正是 `0.112`）。

**代码与自检不受影响**：包内 `run.py` 已含审计误报修复，`selfcheck.py` 已含 13 项（含两条回归断言）。仓库内的 `ab-report.md` 已按基线复跑校正，解释改为「从已舍入的 `r = −0.334` 平方得 `0.1116`，再舍入成 `0.112`；全精度 `r = −0.333731` 的 `r² = 0.111377` 应报 `0.111`」。

补传失败：`playground submit --attempt-id 162493 --bundle ...` 返回 `HTTP 409 submission_conflict`（该记录已有不同提交包，平台不允许替换）。修正版只能作为新提交占用新配额，本轮（5 次上限）已用 2 次，留作后续迭代。

## 未做与不领

- 不判断引用是否语义支撑论断，只保证可解析、字段完整、DOI 可查。
- 不 OCR 扫描件，不解析图片。
- 不裁决数值冲突，只标记。
- 正文来源定位写在 HTML 注释里，渲染后不可见；基线臂的可见 `[src: file:line]` 在这一项上更强。
- GitHub 公开链接附加分 5 分未领，仓库保持私有。

- 不判断引用是否语义支撑论断，只保证可解析、字段完整、DOI 可查。
- 不 OCR 扫描件，不解析图片。
- 不裁决数值冲突，只标记。
- GitHub 公开链接附加分 5 分未领，仓库保持私有。

<!-- platform-verbatim attempt=162493 (submitted, queued) -->
```json
{
  "id": 162493,
  "status": "submitted",
  "score": 0,
  "execStatus": null,
  "harness": "playground-cli",
  "modelTag": "deepseek-v4.1-flash-1017",
  "detail": "Submitted by @paper2arm/playground-cli 0.1.61.",
  "createdAt": "2026-12-14T12:32:45+00:00",
  "parentAttemptId": null,
  "scoringState": {
    "displayScore": null,
    "scoreIsFinal": false,
    "scoreMax": 100,
    "state": "queued",
    "workerStatus": "queued",
    "zeroReason": null
  },
  "scoringQueue": {
    "notReceivedAfterMinutes": 30,
    "stage": "queued",
    "submittedAt": "2026-12-14T12:32:45+00:00",
    "workerReceivedAt": null
  },
  "resultsJson": null,
  "scoringDetails": null
}
```

前一次提交 `162395` 本次查询为 evaluation_error（`resultsJson.harbor_status` 与 `non_scored_subtype` 均为 evaluation_error，`scoreIsFinal: false`，`state: failed`）。execLog 不含「已被后续提交取代」或 superseded，不计被取代；外层 score 0 不计 0 分。评语为空。

<!-- platform-verbatim attempt=162395 -->
```
评语：（无）
execLog:
[Harbor Verifier Failure]
[verifier test-stdout]
STANDALONE_INGRESS {"kind": "standalone_submission_ingress", "candidate_roots": ["[internal-path]", "[internal-path]", "/app/outputs", "/workspace/outputs"], "valid_roots": ["/app/submission", "[internal-path]", "/app/outputs", "/workspace/outputs"], "canonical_path": "/app/submission", "copied": false, "credential_values_omitted": [redacted]], "submission_sha256": "b80af2722577118daaf1cd8fd27f05b93c1e82b2030e08066e1d0569336d5739", "files": 19}
Standalone evaluation failed: JudgeUnavailable

[verifier test-stderr]
[harbor] verifier return_code=1
[harbor] verifier timed_out=False
```
