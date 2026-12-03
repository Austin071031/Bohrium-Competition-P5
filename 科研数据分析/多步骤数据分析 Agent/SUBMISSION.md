# 多步骤数据分析 Agent

- 赛道：科研数据分析
- 挑战 ID：`agent-6aefb2fd`
- 题目链接：https://play.bohrium.com/challenge/agent-6aefb2fd

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | 科研数据分析/多步骤数据分析 Agent/v1.0.0-探针 | 139550 | 已出分（scored，final） | 56 | 探针骨架：分类→有界机械修复→分析→交付核验→契约预填五段一条命令串通，预填 result.json 全部契约字段（不加方向检查） |
| v1.1.0-增益补齐 | 科研数据分析/多步骤数据分析 Agent/v1.1.0-增益补齐 | 140215 | 待出分（submitted） | 待填 | 补齐整数编码分组识别、回归目标识别与回归分析、正态性+多重比较、结构化结论（父版本 v1.0.0 56） |

## 榜单

统计口径：本题本账号提交共 1 次（`playground attempt list --challenge-id agent-6aefb2fd --limit 100 --json` 只有 1 条，`next_cursor` 为空，无其他分页）；分类依据 `playground status --attempt-id 139550 --json` 的 `status`、`resultsJson.harbor_status`、`scoringState.scoreIsFinal`、`scoringState.state` 与 `execLog`。

榜单接口：`GET https://play.bohrium.com/api/leaderboard?challenge_id=agent-6aefb2fd`（查询参数名 `challenge_id`，单题榜，非赛季总分榜），本账号行 `userId=a0516`、`name=A0516`，直接采用该行 `rank` 与 `score`。

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 1 |
| evaluation_error 次数 | 0 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 0 |
| 最高终分（已出分记录最大 score） | 56（attempt 139550） |
| 榜单分 | 56.0 |
| rank | 25（单题榜共 26 行） |
| 上一名差距 | 7.33（rank 24 zxyymx，score 63.33，attempts 1；63.33 − 56.0 = 7.33） |
| 下一名差距 | 56.00（rank 26 陈勇润，score 0.0，attempts 8；56.0 − 0.0 = 56.00） |
| 查询时间 | 2026-12-03 23:47（北京时间） |

仓库最高终分 56 与榜单分 56.0 为同一条记录的两种精度，数值一致，无分歧。附加分：平台状态中没有 `github_reason: not_found` 字段，未触发附加分记 0 的条款；仓库保持私有、未改可见性。
