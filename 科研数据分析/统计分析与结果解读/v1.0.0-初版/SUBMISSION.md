# v1.0.0-初版 提交记录

| 项目 | 内容 |
| --- | --- |
| 挑战 ID | challenge-c0e1e220 |
| Attempt ID | 139097 |
| 状态 | 已出分 |
| 得分 | 59 |
| 方向 | 五段式确定性统计管线（分类→有界机械修复→分析→交付核验→契约预填）：描述统计 + 假设检验 + 效应量 + 置信区间 + 结果解读，可复跑可审计 |
| 评分点 | 实际效果（任务完成度/结果正确性/完整性/可核验性，覆盖缺失/异常/重复/假设/图表/代码/数据库七类情形）；使用增益（质量/效率/增益可验证）；创新增益（按数据分布与设计自动选检验、效应量与区间绑定结论）；可靠体验（易用/稳定/异常处理）；生态贡献（文档/复用/分享） |
| 父版本 | 无 |
| 本地检查前后退出码 | 前：`python3 -m py_compile scripts/reproduce.py scripts/stat_engine.py` 退出码 0；后：`python3 scripts/reproduce.py --input examples --work /tmp/work --output /tmp/output` 退出码 0 |
| 查询命令 | `playground status --attempt-id 139097 --json` |
| 查询时间 | 2026-12-07 23:27（北京时间） |

- 解决的科研问题：把带缺失、异常、重复记录的数据清洗到可统计状态，并完成描述统计、推断统计、效应量与置信区间，交付可读的结果解释。
- 怎么运行：`python3 scripts/reproduce.py --input /input --work /app/work --output /app/output`。
- 输入：`/input/case.json`（含 `output_contract`）、`/input/task.md`、以及 CSV/JSON/SQLite 数据文件。
- 输出：`/app/output/result.json`（含 `case_id` 与契约全部字段）及清洗表、统计结果、图表、报告、日志与变更记录。
- 相对手工完成，使用者少做的一步：不再自己判断用哪个检验、效应量口径与多重比较校正——由脚本按固定规则完成并留痕，只需复核结论与单位。

<!-- platform-verbatim attempt=139097 -->
status: scored
score: 59
outcome: partial
non_scored_subtype: null
resultsJson: {"harbor_errors": 0, "harbor_reward": 0.59, "harbor_score": 59, "harbor_status": "scored", "score_percent": 59, "scored_by": "playground-worker/harbor-lbg", "trace_score": null, "trace_score_engine": null}
scoringState: {"actionNeeded": false, "displayScore": 59, "overrideInEffect": false, "provisionalScore": null, "scoreIsFinal": true, "scoreMax": 100, "state": "final", "workerStatus": null, "zeroEvidence": {}, "zeroReason": null}
zeroReason: null
scoringDetails.summary: Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.
scoringDetails: {"gradable": true, "harbor_reward": 0.59, "playground_score": 59, "source": "harbor_worker", "summary": "Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution.", "total_score": 59, "trace_factor": 1}
execStatus: completed
countsTowardQuota: false
execLog: （空，平台未返回执行日志文本）
<!-- platform-verbatim-end attempt=139097 -->
