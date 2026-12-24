# 文献数据清洗与标准化

- 赛道：文献阅读
- 挑战 ID：`challenge-f4bca185`
- 题目链接：https://play.bohrium.com/challenge/challenge-f4bca185

## 版本

| Attempt | 版本 | 路径 | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| 137669 | v1.0.0-探针 | `文献阅读/文献数据清洗与标准化/v1.0.0-探针` | 已出分 | 69.3333 | 能跑通的最小清洗骨架，不加方向检查 |

另有 15 笔平台提交未写入任何版本目录，待人工确认版本，登记在 [提交登记说明.md](提交登记说明.md)。其中 attempt 176167 得 74，为本题本账号已出分记录的最高终分。attempt 176166 得 72.3333，attempt 176168 得 69.6667。attempt 79681 与 84020 为 evaluation_error，未形成分数。

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 14 |
| evaluation_error 次数 | 2 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 0 |
| 最高终分 | 74（attempt 176167，未写入版本目录；仓库内版本目录最高 69.3333，attempt 137669） |
| 榜单分 | 74.0（单题榜接口一位小数；与仓库最高终分 74 数值相同） |
| rank | 22 |
| 上一名差距 | 0（上一名 rank 21，forget me not，2 次提交，74.0） |
| 下一名差距 | 0（下一名 rank 23，liruirui，3 次提交，74.0） |
| 查询时间（北京时间） | 2026-12-24 10:46 |

统计口径：`playground attempt list --challenge-id challenge-f4bca185 --limit 100 --json` 单页返回 16 笔（`next_cursor` 为空），版本目录 attempt 与未登记 attempt 各查一次 `playground status --attempt-id ID --json`；其中 attempt 79681 的 `resultsJson.harbor_status` 为 `evaluation_error`，attempt 84020 的 `resultsJson.non_scored_subtype` 为 `evaluation_error`，按规则计入 evaluation_error 而不计入已出分，故已出分 14 笔、最高终分取这 14 笔的最大 score 74。榜单分与名次取 `GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-f4bca185` 中 userId `a0516` 那一行的 `rank` 与 `score`，不自行重排。榜单共 69 行，本账号为第 22 名。

附加分：本次查询的状态中均未出现 `github_reason: not_found`。
