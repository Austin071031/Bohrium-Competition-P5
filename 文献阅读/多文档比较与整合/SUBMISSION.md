# 多文档比较与整合

- 赛道：文献阅读
- 挑战 ID：`challenge-95061011`
- 题目链接：https://play.bohrium.com/challenge/challenge-95061011

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | `文献阅读/多文档比较与整合/v1.0.0-探针` | 137438 | 已出分 | 66 | 能跑通的最小探针骨架：跨文档统一字段比较矩阵并预填 result.json，不加方向检查 |

另有 11 笔平台提交未写入任何版本目录，待人工确认版本，登记在 [提交登记说明.md](提交登记说明.md)。

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 10 |
| evaluation_error 次数 | 2 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 0 |
| 最高终分 | 67（attempt 70205） |
| 榜单分 | 68（单题榜接口返回值；与仓库最高终分 67 不一致，两个数字并列） |
| rank | 17 |
| 上一名差距 | 0（上一名 rank 16，med-non，4 次提交，68.0） |
| 下一名差距 | 0（下一名 rank 18，jialin，3 次提交，68.0） |
| 查询时间（北京时间） | 2026-12-03 11:16 |

统计口径：`playground attempt list --challenge-id challenge-95061011 --limit 100 --json` 单页返回 12 笔（`next_cursor` 为空），逐笔 `playground status --attempt-id ID --json` 各查一次；其中 attempt 82319 的 `resultsJson.non_scored_subtype` 为 `evaluation_error`，按规则计入 evaluation_error 而不计入已出分，故已出分 10 笔、最高终分取这 10 笔的最大 score 67。榜单分与名次取 `GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-95061011` 中 userId `a0516` 那一行的 `rank` 与 `score`，不自行重排；该行 score 68 与 attempt 82319 的外层 score 相同，榜单分因此高于仓库最高终分。附加分：本次 12 笔状态中均未出现 `github_reason: not_found`，仓库保持私有，未领 GitHub 公开链接附加分 5 分。
