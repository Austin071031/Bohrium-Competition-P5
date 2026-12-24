# 论文复现与方法验证

- 赛道：文献阅读
- 挑战 ID：`challenge-da62e8d4`
- 题目链接：https://play.bohrium.com/challenge/challenge-da62e8d4

## 版本

| Attempt | 版本 | 路径 | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| 137452 | v1.0.0-探针 | `文献阅读/论文复现与方法验证/v1.0.0-探针` | 已出分 | 62 | 能跑通的最小探针骨架：实际运行包内两份候选数值方法，对照来源、环境与事前容差并预填 result.json，不加方向检查 |
| 179755 | v1.1.0-增益补齐 | `文献阅读/论文复现与方法验证/v1.1.0-增益补齐` | 待出分 | 待出分 | 承接 175867 运行比较，补参数表、缺失清单、file:line、日志归因和分级结论 |

另有 15 笔平台提交未写入任何版本目录，待人工确认版本，登记在 [提交登记说明.md](提交登记说明.md)。其中 attempt 175867 得 73，为本题本账号已出分记录的最高终分。attempt 175866 得 72.3333，attempt 175868 得 71。attempt 84656 为 evaluation_error，未形成分数。

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 15 |
| evaluation_error 次数 | 1 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 1（attempt 179755，scoreIsFinal=false；排队中的 0 不是成绩） |
| 最高终分 | 73（attempt 175867，未写入版本目录；仓库内版本目录最高 62，attempt 137452） |
| 榜单分 | 73.0（单题榜接口一位小数；与仓库最高终分 73 数值相同） |
| rank | 6 |
| 上一名差距 | 0（上一名 rank 5，forget me not，1 次提交，73.0） |
| 下一名差距 | 0（下一名 rank 7，余哲浩，2 次提交，73.0） |
| 查询时间（北京时间） | 2026-12-24 10:13 |

统计口径：`playground attempt list --challenge-id challenge-da62e8d4 --limit 100 --json` 单页返回 16 笔（`next_cursor` 为空），版本目录 attempt 与未登记 attempt 各查一次 `playground status --attempt-id ID --json`；单题榜取 `GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-da62e8d4` 中 userId `a0516` 那一行的 `rank` 与 `score`。榜单共 61 行，本账号为第 6 名。

附加分：本次查询的状态中均未出现 `github_reason: not_found`。
