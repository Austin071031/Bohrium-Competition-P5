# v1.0.0-探针

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `agent-6aefb2fd` |
| 题目链接 | https://play.bohrium.com/challenge/agent-6aefb2fd |
| Attempt ID | （提交后回填） |
| 赛道名称 | 科研数据分析 |
| 题目名称 | 多步骤数据分析 Agent |
| 方向 | 探针骨架：一条命令跑完「分类 → 有界机械修复 → 分析 → 交付核验 → 契约预填」五段，产出带全部 `output_contract` 字段与 `case_id` 的 `/app/output/result.json`，不加方向检查 |
| 评分点 | 实际效果 40 分（任务完成度 15、结果正确性 15、结果完整性 5、结果可核验性 5）。题面原文：「评价是否把一条真实分析任务从原始表推进到可交回的报告，导入、清洗、分析、可视化、报告五段是否真的在同一环境里串通」「评价数值、统计口径与图形是否算对，处理规则是否与实际执行一致」「评价证据链是否完整到可以重跑，而不是只能看结论」 |
| 父版本 | 无 |
| 本地检查前退出码 | `python3 -m py_compile scripts/run.py` → 0（初版无父版本，无「改动前」夹具值） |
| 本地检查后退出码 | `python3 scripts/run.py --input examples/minimal --work /tmp/probe-work --output /tmp/probe-out` → 0（`status=success`，`all_checks_passed=true`，32 行进 31 行出，8 张图） |
| 状态 | （提交后回填） |
| 得分 | （提交后回填） |
| 查询命令 | `playground status --attempt-id <ID> --json` |

解决的科研问题：把一批原始表格加一句需求，做成可复跑、可回算的多步骤分析链条——题面 point 出的失败模式是任务边界不清、换数据跑不动、过程不可复核、清洗了多少行按什么规则筛说不清、失败后只能从头再来。

怎么运行：评测环境第一条命令 `python3 /skills/weekly-skill/scripts/run.py`（默认 `--input /input --work /app/work --output /app/output`，退出码恒为 0，不消耗模型请求）。

输入：`/input/case.json`（`case_id`、`materials`、`output_contract`）、`/input/task.md`，以及 `csv`/`tsv`/`json`/SQLite `.db`/`.sql` 材料。

输出：`/app/output/result.json`（含 `case_id` 与契约全部字段）及 `cleaned_table.csv`、`raw_snapshot.csv`、`quality_report.json`、`change_log.json`、`statistics.json`、`figures/*.png`、`report.md`、`verification.json`，证据带 `file:line`。

相对手工完成，使用者少做的一步：不再需要逐条把数据字典的字段语义、缺失口径、单位因子和物理上下限翻译成清洗代码，再逐行核对报告数字与结果表、图形是否同源——脚本按声明规则执行、把每条规则的行数影响写成台账，并在交付前从落盘的清洗表回读重算一遍。

## 平台回填

<!-- platform-verbatim attempt=PENDING -->
<!-- /platform-verbatim -->
