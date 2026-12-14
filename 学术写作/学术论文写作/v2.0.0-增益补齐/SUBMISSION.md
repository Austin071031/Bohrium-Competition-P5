# SUBMISSION — v2.0.0-增益补齐

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `challenge-308a6fdc` |
| Attempt ID | `162395` |
| 状态 | submitted（已提交，排队评测中；`scoringState.state: queued`） |
| 得分 | 待出分 |
| 方向 | 增益补齐：证据与校验 |
| 父版本 | `v1.0.0-探针`（attempt 138086，55.6667 / 100） |
| 提交时间（北京时间 / Asia/Hong_Kong） | 2026-12-14 20:11 |
| 提交命令 | `playground submit --challenge-id challenge-308a6fdc --bundle work\arm_v2_clean.zip --raw-messages work\armcheck\raw_messages.jsonl --model deepseek-v4.1-flash-1017 --harness playground-cli` |
| 提交标识 | `harness: playground-cli`，`modelTag: deepseek-v4.1-flash-1017`，`detail: Submitted by @paper2arm/playground-cli 0.1.61.`，`parentAttemptId: null` |
| 包 | `bundle_sha256: 14089254094d476c2b130698d57005d7814e8c2332317be5a5fbed91bf4e5786`，`bytes: 56241`，`entries: 30` |
| 配额 | `contest-rounds-v5-20261203-bohr-dec-5`，limit 5，本轮用后 `used: 2` |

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

- `python scripts/selfcheck.py` → 11 项全 PASS，退出码 0。
- `python scripts/run.py --verify examples/output.sample/manuscript.md --input examples/input --output <tmp>` → `passed: true`，退出码 0，并正确报出孤儿条目 `Lee2021`。
- 包内 30 文件 / 56241 字节，无 `results/`、无 `logs/`、无占位脚本，`outputs/SKILL.md` 在根。

## 未做与不领

- 不判断引用是否语义支撑论断，只保证可解析、字段完整、DOI 可查。
- 不 OCR 扫描件，不解析图片。
- 不裁决数值冲突，只标记。
- GitHub 公开链接附加分 5 分未领，仓库保持私有。

<!-- platform-verbatim attempt=162395 (submitted, queued) -->
```json
{
  "id": 162395,
  "status": "submitted",
  "score": 0,
  "execStatus": null,
  "harness": "playground-cli",
  "modelTag": "deepseek-v4.1-flash-1017",
  "detail": "Submitted by @paper2arm/playground-cli 0.1.61.",
  "createdAt": "2026-12-14T12:11:44+00:00",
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
    "queuePosition": 514,
    "stage": "queued",
    "submittedAt": "2026-12-14T12:11:44+00:00",
    "waitingSeconds": 547,
    "workerReceivedAt": null
  },
  "resultsJson": null,
  "scoringDetails": null
}
```
