# 科研图表解析

- 赛道：文献阅读
- 挑战 ID：`challenge-f35e4ca5`
- 题目链接：https://play.bohrium.com/challenge/challenge-f35e4ca5
- 观察范围：12 月月赛，2026-12-02 21:00 至 2027-01-01 00:00（北京时间）。该区间以外的提交不纳入计数。

## 版本

| Attempt | 版本 | 路径 | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| 137547 | v1.0.0-探针 | 文献阅读/科研图表解析/v1.0.0-探针 | evaluation_error | 无（不计分） | 能跑通的最小探针骨架：盘点给定原图并解析原表，预填 result.json，不加方向检查 |

另有 3 笔本期平台提交未写入任何版本目录，待人工确认版本，登记在 [提交登记说明.md](提交登记说明.md)。

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 3 |
| evaluation_error 次数 | 1 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 0 |
| 最高终分 | 57.3333（attempt 175820） |
| 榜单分 | 70.33（单题榜接口两位小数；本期仓库最高终分 57.3333。榜单行 attempts 13、score 70.33 含赛期外提交，名次仍按接口原文记录） |
| rank | 18 |
| 上一名差距 | 0.67（上一名 rank 17，one two，8 次提交，71.0） |
| 下一名差距 | 0.33（下一名 rank 19，AI4S，3 次提交，70.0） |
| 查询时间（北京时间） | 2026-12-24 09:12 |

统计口径：只计提交时间落在 2026-12-02 21:00 至 2027-01-01 00:00（北京时间）的 attempt。`playground attempt list --challenge-id challenge-f35e4ca5 --limit 100 --json` 单页返回 20 笔（`next_cursor` 为空），其中本期 4 笔：`137547`、`175820`、`175821`、`175822`。赛期外 16 笔不纳入本期观察。单题榜取 `GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-f35e4ca5` 中 userId `a0516` 那一行的 `rank` 与 `score`。本次查询未出现 `github_reason: not_found`。
