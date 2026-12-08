# 多步骤数据分析 Agent

- 赛道：科研数据分析
- 挑战 ID：`agent-6aefb2fd`
- 题目链接：https://play.bohrium.com/challenge/agent-6aefb2fd

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | 科研数据分析/多步骤数据分析 Agent/v1.0.0-探针 | 139550 | 已出分（scored，final） | 56 | 探针骨架：分类→有界机械修复→分析→交付核验→契约预填五段一条命令串通，预填 result.json 全部契约字段（不加方向检查） |
| v1.1.0-增益补齐 | 科研数据分析/多步骤数据分析 Agent/v1.1.0-增益补齐 | 140215 | 已出分（scored，final） | 60.6667 | 补齐整数编码分组识别、回归目标识别与回归分析、正态性+多重比较、结构化结论（父版本 v1.0.0 56） |
| v1.2.0-跨表协议 | 科研数据分析/多步骤数据分析 Agent/v1.2.0-跨表协议 | 149786 | 已出分（scored，final） | 58 | 跨表协议：比较结论回组间检验、多表主键对齐、正态拒绝后秩检验、图轴跟随结论、去 8 列上限与 `.data` 读取、SKILL 使用协议、可复跑作图/全链脚本、契约统计键填计算值、`task.md` SELECT 只读执行（父本 v1.1.0 60.6667，本版 −2.6667） |
| v1.3.0-交付可见 | 科研数据分析/多步骤数据分析 Agent/v1.3.0-交付可见 | 150176 | 已出分（scored，final） | 56 | 交付可见：无字典案例从数据推断字典（映射不再有空值）、状态口径按交付物是否齐全判、题面点名七检查点做成可核对表、管线写出 `answer.md` 作最终回答正文、清洗台账永远打印全部计数器（含 0）；另回取父本两处表面修复（比较结论不被回归触发词换掉、组间比较覆盖全部测量列），不整体回取 v1.2.0 行为（父本 v1.1.0-增益补齐 60.6667） |
| v1.4.0-提交件补全 | 科研数据分析/多步骤数据分析 Agent/v1.4.0-提交件补全 | 150430 | 已提交（submitted，queued 评测中） | 待出分 | 提交件补全（第六次/最后一次）：运行层冻结回 v1.1.0（九个非 run.py 文件逐字节一致），只补四次都缺的必交件——包根+outputs 的 `SUBMISSION.md`（好任务/好作品/好效果+交付路径表）、`--skill` 技能注册（`skills/manifest.json` 逐文件 sha256）；条件项 P1 过三道硬门后并入（比较任务结论回组间检验、去 `[:8]`/`[:12]` 截断）。不领 GitHub 附加分，仓库私有（父本 v1.1.0-增益补齐 60.6667） |

第六次提交（v1.4.0-提交件补全，attempt 150430）已于 2026-12-08 13:52（北京时间）提交，bundle `93e4ba8a…`（1,146,485 字节 / 36 条目 / outputs 11 文件），当前 `status=submitted`、`scoringState.state=queued`、`scoringQueue.queuePosition=685`，`score: 0` 是排队占位不是成绩。本次运行层冻结回本题最高终分的父本 v1.1.0（60.6667），只补题面点名却四次都缺的提交说明与技能注册；P1 两道表面修复在 Wine/Iris/Concrete 三个形态夹具与 `examples/minimal` 逐字节守成三门全过后才并入。**本题额度 limit=5 已用尽（本次为第 5 次），此后本会话与后续会话只做成绩写回（`playground status` / `attempt list` / 单题榜单），不再 `playground submit`。** 提交后平台 attempt 记录的 `skills` 字段仍为 `[]`（包内 `skills/manifest.json` 与 `submission.json` 的 `skills` 记录完整，如实记录，未重交）。

第五次提交（v1.3.0-交付可见，attempt 150176）已于 2026-12-08 02:14（北京时间，平台 `updatedAt` 2026-12-07T18:14:36+00:00）出分，终分 **56**（`harbor_score` 56.0、`harbor_errors` 0、`outcome=partial`；`execLog` 与 `zeroReason` 均为 null）。相对父版本 `v1.1.0-增益补齐`（60.6667）为 **−4.6667**。按第五次提示词的止损口径，v1.3.0 不作为下一会话的父版本，本题当前最高终分仍是 v1.1.0 的 60.6667；剩余 1 次机会只打与本次不同的可见结构。提交记录：bundle `bb6261af…`（320,389 字节 / 23 条目），接收配额 policy `contest-rounds-v5-20261203-bohr-dec-5`、limit 5、used 4、refused false。

出分判据（本条与 v1.3.0 目录内 `SUBMISSION.md` 一致）：`status=scored`、`resultsJson.harbor_status=scored`、`scoringState.scoreIsFinal=true`、`harbor_errors=0`。若终分小于 3 的涨幅或低于父本 60.6667，按第五次提示词的止损口径，v1.3.0 不作为下一会话的父版本；剩余 1 次机会只打与本次不同的可见结构。

第四次提交（v1.2.0-跨表协议，attempt 149786）已出分 58，相对父版本 `v1.1.0-增益补齐`（60.6667）为 −2.6667；提示词在同目录 `第四次提交提示词.md`，第三次提示词的五条修正已并入该次提交（第三次本身未提交）。按该提示词的止损口径，v1.2.0 不作为下一次的父版本，本题当前最高分仍是 v1.1.0 的 60.6667。

## 榜单

统计口径：本题本账号提交共 5 次（`playground attempt list --challenge-id agent-6aefb2fd --limit 100 --json` 单页拉完，`next_cursor` 为空，无其他分页）；五个号 139550、140215、149786、150176、150430 都在版本目录 `SUBMISSION.md` 里写过，无榜外 attempt，未建 `提交登记说明.md`。分类依据 `playground status --attempt-id ID --json` 的 `status`、`resultsJson.harbor_status`、`scoringState.scoreIsFinal`、`scoringState.state`、`non_scored_subtype` 与 `execLog`。**接收额度 limit=5 已用尽（used=5），本题不再有任何提交动作。**

榜单接口：`GET https://play.bohrium.com/api/leaderboard?challenge_id=agent-6aefb2fd`（查询参数名 `challenge_id`，单题榜，非赛季总分榜），本账号行 `userId=a0516`、`name=A0516`，直接采用该行 `rank` 与 `score`。

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 4 |
| 已提交待出分次数 | 1（attempt 150430，`status=submitted`、`scoringState.state=queued`） |
| 接收额度 | limit=5、used=5、已用尽 |
| evaluation_error 次数 | 0 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 1 |
| 最高终分（已出分记录最大 score） | 60.6667（attempt 140215；其余 139550 为 56、149786 为 58、150176 为 56） |
| 榜单分 | 60.67 |
| rank | 28（单题榜共 29 行；榜单只计已终分记录，`attempts=4`，待出分的第 5 次尚未计入） |
| 上一名差距 | 2.66（rank 27 周行远，userId zxyymx，score 63.33，attempts 1；63.33 − 60.67 = 2.66） |
| 下一名差距 | 60.67（rank 29 陈勇润，score 0.0，attempts 8；60.67 − 0.0 = 60.67） |
| 查询时间 | 2026-12-08 13:53（北京时间） |
| 查询时间 | 2026-12-08 10:01（北京时间） |

仓库最高终分 60.6667（attempt 140215）与榜单分 60.67 为同一条记录的两种精度，数值一致，无分歧；榜单本账号行 `attempts=4`、`score=60.67`。附加分：四个 attempt 的平台状态中都没有 `github_reason: not_found` 字段，未触发附加分记 0 的条款；仓库保持私有、未改可见性。
