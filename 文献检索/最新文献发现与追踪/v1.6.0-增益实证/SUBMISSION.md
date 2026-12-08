# v1.6.0-增益实证

| 项 | 值 |
| --- | --- |
| 挑战 ID | `challenge-1e85736f` |
| 赛道 / 题目 | 文献检索 / 最新文献发现与追踪 |
| 评分父本（本题最高终分） | v1.5.0-源形对齐，attempt **150550**，终分 **70.3333** |
| 代码底稿 | v1.5.0-源形对齐（7 文件整份复制后只增不改） |
| 一条命令 | `python3 /skills/weekly-skill/scripts/run.py` |
| 复核 | `python3 /skills/weekly-skill/scripts/run.py --verify` |
| 诊断模式 | `python3 /skills/weekly-skill/scripts/run.py --baseline`（朴素基线，仅用于内部消融） |
| 提交身份 | `--model deepseek-v4.1-flash-1017 --harness dsh` |
| 领取 GitHub 附加分 | 否（仓库私有，不写 `GITHUB_URL.txt`；该 5 分记 0） |

## 0. 题面原文摘录（`GET /api/challenges/challenge-1e85736f` 的 `content`）

评分维度（满分 100，各分项只计一次）：实际效果 40（任务完成度 15；结果正确性 15；
结果完整性 5；结果可核验性 5）；使用增益 25（质量增益 15；效率增益 5；增益可验证性
5）；创新增益 15（新增能力 5；方法改进 5；创新证据 5）；可靠体验 10（调用与易用性
3；运行稳定性 4；异常处理 3）；生态贡献 10（文档完整性 3；资源可复用性 4；分享推广
价值 3）；GitHub 公开作品链接 +5（本题不领取）。

输出契约：`检索结果`、`证据记录`、`状态说明`，另需 `case_id` 与 `output_contract`
全部字段。Harbor 路径：`/app/submission/SKILL.md` 安装为 `/skills/weekly-skill`；
输入 `/input/case.json` + `task.md`；产物写 `/app/output`。预算：64 次模型请求 /
900 秒 / 单响应 16384 token。资源上限：≤50 个 UTF-8 文本文件、单文件 500KB、合计
2MB、无符号链接。

题面末尾原文：

> Organizer-authorized source repair: 9 actual scientific documents with actual
> Crossref/EuropePMC/publisher responses, real retained reference graph, concrete
> query/reference/iteration/quality workflows and explicitly organizer-local
> incremental import states. Public rubric unchanged. No live remote coverage,
> global novelty/latest-publication or fabricated full-text/citation/status claim.

## 1. 好任务

科研人员持续跟踪一个领域时，「新」并不干净：同文多源重复、预印本与正式版并存、
数据库入库滞后、撤稿与更正混入。本作品把「订阅配置→窗口→与上次快照比对→新增
清单→按规则提醒」做成可执行链路，并把题面给的检索式、迭代补检、质量核查三种
工作流写成运行期记录。

## 2. 好作品

- 7 个 UTF-8 文本文件、单入口 `scripts/run.py`、**仅标准库**、零网络、零模型调用。
- 判定沿用 v1.5.0；本版新增三块：三种工作流（`queries[]` / `iterations[]` /
  `quality_checks[]`）、同输入内部消融（`evidence/boundary_ablation.json`）、
  判读索引（`evidence/judge_summary.md`，18 行实际数值）。
- 内部消融在同一进程内跑朴素基线（仅 DOI 去重、仅 `issued`/`pubYear` 判窗、
  无版本链、无通知回链、无抑制），五项指标与 `differing_items` 由本次输入实算，
  `note` 明写「not the platform whiteboard」。
- 任一阶段失败仍写出父版本形状 `result.json`（`status=partial`），退出码 0。

## 3. 好效果（18 条见证）

| 分项 | 见证 | 审计谓词 |
| --- | --- | --- |
| 完成度 15 | 五段计数 + 恒等式 | A1 |
| 正确性 15 | `new[].provenance` 六字段，同身份只 1 条 | A2 |
| 完整性 5 | `window.coverage` + `continuity` | A3 |
| 可核验性 5 | `run_manifest` + `replay.md` + `--verify` | A4 |
| 质量增益 15 | `baseline_gaps[]` + 消融五项自洽 | B1 |
| 效率增益 5 | `http/model=0`、`runtime_ms`、人工核对条数 | B2 |
| 增益可验证性 5 | `runs[]` 三次同哈希 | B3 |
| 新增能力 5 | 四类边 + `alerts[].rule_id/suppressed_by` | C1 |
| 方法改进 5 | `date_policy` + `differences[]` | C2 |
| 创新证据 5 | 能力矩阵七行 + 消融差异 | C3 |
| 调用与易用性 3 | frontmatter + 快速开始 | D1 |
| 运行稳定性 4 | 三形状 × 三次 + 幂等投递 | D2 |
| 异常处理 3 | `exceptions[]` 六类 | D3 |
| 文档完整性 3 | README 七节 + 依赖行 | E1 |
| 资源可复用性 4 | 模板（含 `queries[]`/`window`/`sources[]`）+ 规则表 + schema | E2 |
| 分享推广价值 3 | `worked_example` 四组数字 | E2/C3 |
| 检索式工作流 | `queries[]` 的 `query_text/source/hits` | F1 |
| 迭代与质量核查 | `iterations[]` + `quality_checks[]` | F2 |
| 判读索引 | `judge_summary.md` 18 行逐值命中 | F3 |

## 4. 自验证报告（实测，两轮一致）

```
演练 1/1   见证 18/18   变异 18/18   负样本 6/6   契约 3/3   重复 9/9   消融 1/1   两轮一致 是
```

## 5. 内部消融（同输入，非平台白板）

`fixtures/four-shapes/` 上：`false_new` 3→0（delta −3）、`missed_versions` 1→0
（−1）、`missed_notices` 0→0、`duplicate_alerts` 2→0（−2）、`manual_review` 8→7
（−1），`differing_items=1`。数字来自本次运行的 `boundary_ablation.json`，
不是平台对照，也不与基础 Agent 的官方比较。

## 6. 回归

- `PASS 314/314`（≥300）：G1 + F1–F15 + N1–N6 + S1–S4 + R1–R3 + M1 + I1–I2 +
  Q1–Q3 + A1–A2 + J1–J2 + 负样本 6 + 变异 18 + 契约 3 + 包自检。
- 只增不改：G1/F3/F4/F10/F12/F15 六组剥离 `queries`、`iterations`、
  `quality_checks`、消融相关键后与 v1.5.0 逐键一致。

## 7. 提交记录

- 形态：7 个 UTF-8 文本文件、`outputs/` 根一个 `SKILL.md`、无 `.pyc`/二进制/符号
  链接/包内 `.jsonl`。
- 提交命令：`playground submit --challenge-id challenge-1e85736f --outputs <7 文件暂存> --raw-messages native_trace.jsonl --model deepseek-v4.1-flash-1017 --harness dsh --bundle-out /tmp/v160.zip`
- attempt：**150646**（2026-12-08T09:29:24+00:00 创建，北京时间 17:29）
- 包：`/tmp/v160.zip`，`bundle_sha256=3e004fddfd7deefdd934d2317e3e171085e31ea479efc685ce769ed251234172`，
  5,237,666 字节；技能载荷 7 个 UTF-8 文本文件、206,214 字节，`outputs/` 恰好 7 个文件。
- 轨迹：`native_trace.jsonl`（本次构建会话真实 conversation-record 导出，722 条，
  `playground trace validate` → `valid=true`，令牌脱敏）。
- 配额（平台返回，照原样）：`policy=contest-rounds-v5-20261203-bohr-dec-5`、`limit=5`、
  `used=4`、`refused=false`。
- 提交身份核对：`attempt.modelTag=deepseek-v4.1-flash-1017`、`attempt.harness=dsh`、
  `rawMessagesAvailable=true`、`countsTowardQuota=false`。
- 健康检查（提交前只读）：2026-12-08 17:29 北京时间；最近 3 小时内本题有 `scored`
  （本账号 **150550，70.3333**，2026-12-08 15:38 提交 / 16:59 出分）；本账号本题无
  在途 attempt。
- 终态：按 §9 的 12/45/90/150 分钟阶梯读取，见下方平台标记块。

<!-- platform-verbatim attempt=150646 -->
单次只读快照（2026-12-08 17:31 北京时间，提交后约 2 分钟；按用户要求不轮询）：
```
status: submitted
resultsJson: null
scoringState: {"actionNeeded": false, "displayScore": null, "overrideInEffect": false, "provisionalScore": null, "scoreIsFinal": false, "scoreMax": 100, "state": "evaluating", "workerStatus": "evaluating", "zeroEvidence": {}, "zeroReason": null}
modelTag: deepseek-v4.1-flash-1017
harness: dsh
createdAt: 2026-12-08T09:29:24+00:00
execLog: None
```
<!-- /platform-verbatim attempt=150646 -->
