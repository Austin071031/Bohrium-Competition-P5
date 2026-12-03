# v1.0.0-初版

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-a0e888fa |
| Attempt ID | 139083 |
| 状态 | 已出分（scored / final） |
| 得分 | 55.6667 |
| 查询命令 | `playground status --attempt-id 139083 --json` |
| 方向 | 字段级规则与可复现流水线：按数据字典与工作单做有界机械清洗（缺失分类不填补、单位换算、越界打标、主键去重），质量报告数字从清洗表重算 |
| 评分点 | 实际效果 40 分（任务完成度 15、结果正确性 15、结果完整性 5、结果可核验性 5）——题面原文：是否按输入数据的字段结构和数据字典，真正完成约定的缺失值、异常值、重复记录、格式转换与数据质量报告，并交付可直接使用的清洗结果 |
| 父版本 | 无 |
| 本地检查（示例夹具）退出码 | 0（初版无「前」值；`python3 scripts/run.py --input examples/minimal --work /tmp/cleaning-work --output /tmp/cleaning-output`） |

解决的科研问题：让一份有存储/编码故障、缺失哨兵、混用单位、重复行与越界值的转写表，在数据字典和工作单约束下变成可复核、可复跑的清洗结果。

怎么运行：评测环境第一条命令 `python3 /skills/weekly-skill/scripts/run.py`；本机复跑用 `python3 scripts/run.py --input examples/minimal --work /tmp/cleaning-work --output /tmp/cleaning-output`。

输入：`/input/case.json`、`/input/task.md` 及 case 里 `materials` 引用的数据表、数据字典、清洗工作单。

输出：`/app/output/result.json`（含 `case_id` 与全部 `output_contract` 字段）及 `cleaned_table.csv`、`quality_report.json`/`.md`、`change_log.json`、`rules_applied.json`，证据带 `file:line`。

相对手工完成，使用者少做的一步：不再需要逐字段把数据字典、缺失值口径、单位换算与物理上下限翻译成清洗代码，再逐行核对质量报告数字与清洗表是否一致。

<!-- platform-verbatim attempt=139083 -->
- status：`scored`；resultsJson.harbor_status：`scored`；scoringState.scoreIsFinal：`true`；scoringState.state：`final`；score：`55.6667`（harbor_reward 0.55666667，score_percent 55.666667）
- 评语（scoringDetails.summary）：Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.
- zeroReason：（空）
- execLog：（空）
- outcome：`partial`；execStatus：`completed`
- createdAt：2026-12-03 07:55:15 UTC（北京时间 2026-12-03 15:55:15）；updatedAt：2026-12-03 08:49:58 UTC（北京时间 2026-12-03 16:49:58）
<!-- /platform-verbatim attempt=139083 -->
