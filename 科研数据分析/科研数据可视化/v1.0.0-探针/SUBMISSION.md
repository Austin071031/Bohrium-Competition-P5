# v1.0.0-探针

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-9562cc8d |
| Attempt ID | 139268 |
| 状态 | 已出分（`status=scored`，`resultsJson.harbor_status=scored`，`scoringState.state=final`，`scoreIsFinal=true`） |
| 得分 | 74.6667 |
| 查询命令 | `playground status --attempt-id 139268 --json` |
| 出分时间 | 2026-12-03 18:47（北京时间；平台 `updatedAt=2026-12-03T10:47:24+00:00` 换算） |
| 方向 | 探针骨架（不加方向检查）：五段式确定性出图管线——材料分类（CSV/TSV/SQLite/SQL 文本、逐列类型与宽长表形态）、有界机械准备（去重、强制转换失败记缺失不插补）、按数据结构与分析目的选图并按色盲安全/灰度可辨编码成图、图上元素与源表重算一致性核验、`output_contract` 全字段预填 |
| 评分点 | 实际效果 40 分（任务完成度 15、结果正确性 15、结果完整性 5、结果可核验性 5）；使用增益 25 分（质量增益 15、效率增益 5、增益可验证性 5）；创新增益 15 分（新增能力 5、方法改进 5、创新证据 5）；可靠体验 10 分（调用与易用性 3、运行稳定性 4、异常处理 3）；生态贡献 10 分（文档完整性 3、资源可复用性 4、分享推广价值 3）。GitHub 公开链接附加分 5 分：不领取 |
| 父版本 | 无 |
| 本地检查（示例夹具）退出码 | 前后均为 0（初版）；`python3 scripts/run.py --input examples/minimal --work /tmp/viz-work --output /tmp/viz-out` 与 `python3 scripts/run.py --input examples/sqlite_case --work /tmp/viz-sql --output /tmp/viz-sql-out`，两者 `result.json` 的 `status` 为 `success`；无绘图结构的表与空输入目录两种边界同样退出码 0 并给出诚实 `partial` |

解决的科研问题：把一份真实科研数据表做成能不经二次修补直接进入投稿或正式报告的图件，同时交付绘图代码、可独立读懂的图注与「图上每个视觉元素与源数据一一对应」的核验记录，让从数据到成图的过程可被他人按记录重跑。

怎么运行：评测环境第一条命令 `python3 /skills/weekly-skill/scripts/run.py`；本机复跑用 README 中的两条 `--input/--work/--output` 命令。

输入：`/input/case.json`（`case_id`、材料角色、`output_contract`）、`/input/task.md`，以及材料引用的数据表（CSV/TSV、SQLite 库或 SQL 文本导出）与可选数据字典。

输出：`/app/output/result.json`（含 `case_id`、诚实 `status`、契约全部字段）与 `figures/figure_01.{png,pdf,svg}`、`plot_script.py`、`reproduce.sh`、`figure_caption.md`、`data_summary.csv`、`data_table_clean.csv`、`quality_checks.json`、`run_log.jsonl`，证据带 `file:line`。

相对手工完成少做的一步：不再需要人工判断图型是否匹配数据结构、逐条核对配色在色觉障碍与灰度下是否可辨、手写单位与误差线含义的图注、反复试错导出分辨率与字体嵌入，再逐元素核对图上数值与源表是否一致。

## 出分卡

- [x] 示例夹具骨架写出主文件，退出码 0
- [x] 包自检九项通过
- [x] 真实轨迹路径在（本次会话对话记录导出，见 `native_trace/native_trace.jsonl`）
- [x] model 与 harness 为本次真实标识（SciMaster）
- [x] auth 邮箱 = austin0710@163.com
- [x] 仓库 commit 已推送至私有期次仓库（未改为 public）
- 领取 GitHub 附加分：否，包内不含 `GITHUB_URL.txt`

评语与 zeroReason 原文见下（`scoringDetails.summary` 与 `scoringState.zeroReason`；`execLog` 平台返回为空）。

<!-- platform-verbatim attempt=139268 -->
- scoringDetails.summary: Received and graded in full. Solid — refine for a more complete and rigorous solution.
- scoringState.zeroReason: null
- execLog: （空，平台该字段为 null）
- scorecard: {"harbor_replay_executed": 1, "harbor_reward": 0.74666667, "harbor_score": 74.666667, "trace_score": null}
- outcome: partial
<!-- /platform-verbatim attempt=139268 -->
