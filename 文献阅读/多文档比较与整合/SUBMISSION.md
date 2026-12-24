# 多文档比较与整合

- 赛道：文献阅读
- 挑战 ID：`challenge-95061011`
- 题目链接：https://play.bohrium.com/challenge/challenge-95061011

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | `文献阅读/多文档比较与整合/v1.0.0-探针` | 137438 | 已出分 | 66 | 能跑通的最小探针骨架：跨文档统一字段比较矩阵并预填 result.json，不加方向检查 |
| v1.1.0-真实抽取 | `文献阅读/多文档比较与整合/v1.1.0-真实抽取` | 179736 | 待出分 | 待出分 | 承接 175846 字段账本：无标签论文抽取、PDF 页码定位、六轴可比检查 |

另有 14 笔平台提交未写入任何版本目录，待人工确认版本，登记在 [提交登记说明.md](提交登记说明.md)。

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 13 |
| evaluation_error 次数 | 2 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 0 |
| 最高终分 | 73.6667（attempt 175846） |
| 榜单分 | 73.67（单题榜接口返回值；与仓库最高终分 73.6667 不一致，两个数字并列） |
| rank | 12 |
| 上一名差距 | 0.33（上一名 rank 11，庐州月，5 次提交，74.0） |
| 下一名差距 | 0.67（下一名 rank 13，lris，3 次提交，73.0） |
| 查询时间（北京时间） | 2026-12-24 09:37 |

统计口径：`playground attempt list --challenge-id challenge-95061011 --limit 100 --json` 单页返回 15 笔（`next_cursor` 为空），版本目录 attempt 与未登记 attempt 各查一次 `playground status --attempt-id ID --json`；其中 attempt 82319 的 `resultsJson.non_scored_subtype` 为 `evaluation_error`，attempt 79967 的 `resultsJson.harbor_status` 为 `evaluation_error`，按规则计入 evaluation_error 而不计入已出分，故已出分 13 笔、最高终分取这 13 笔的最大 score 73.6667。榜单分与名次取 `GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-95061011` 中 userId `a0516` 那一行的 `rank` 与 `score`，不自行重排。附加分：本次状态中均未出现 `github_reason: not_found`。
