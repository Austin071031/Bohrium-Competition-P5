# 专业领域中英术语库建设

- 赛道：学术写作
- 挑战 ID：`challenge-4ca18f1d`
- 题目链接：https://play.bohrium.com/challenge/challenge-4ca18f1d

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | 学术写作/专业领域中英术语库建设/v1.0.0-探针 | 138163 | 待出分（pending_review，needs_review，scoreIsFinal false） | — | 能跑通的最小术语库骨架：从本地材料建表/核对/维护并预填契约文件与 result.json，不加方向检查 |
| v1.1.0-证据闸门 | 学术写作/专业领域中英术语库建设/v1.1.0-证据闸门 | 162980 | scored（已出分，`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） | 70（已出分） | A 方向·上游证据真实性：五道闸门（配对完整/引文逐字可查/定位符行内含引文/来源已读/概念对应）决定收录，抽取只产候选；30/30 自检 |
| v1.2.0-维护账本 | 学术写作/专业领域中英术语库建设/v1.2.0-维护账本 | 162981 | scored（已出分，`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） | 62（已出分） | B 方向·下游版本演进：上一版每行必须有且只有一个处置（retain/merge/revise/hold），合并记去向、修订不改 ID、请求三态记账；32/32 自检 |
| v2.0.0-证据闸门账本 | 学术写作/专业领域中英术语库建设/v2.0.0-证据闸门账本 | 165899 | submitted / queued（`scoringState.state: queued`，`scoreIsFinal: false`） | 待出分 | 统一 build/audit/maintain：七道有序证据闸门 + 维护账本；四合成示例端到端退出 0、selfcheck 92/92 |

## 榜单

查询命令：`GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-4ca18f1d`（查询参数名 `challenge_id`；查询时间 2026-12-16 09:37 北京时间）

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 2（162980、162981） |
| evaluation_error 次数 | 0 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 1（138163，`pending_review`，`needs_review`，`scoreIsFinal: false`，外层 score 0 不是成绩） |
| 最高终分 | 70（v1.1.0-证据闸门，attempt 162980） |
| 榜单分 | 70.0（本账号行 `userId: a0516`，`name: A0516`，`rank: 25`，`score: 70.0`，`attempts: 2`） |
| rank | 25 |
| 上一名差距 | 0（rank 24，bohr9463ab，attempts 2，score 70.0） |
| 下一名差距 | 0（rank 26，VanZ-Y，attempts 1，score 70.0） |
| 查询时间（北京时间） | 2026-12-16 09:37 |

- 榜单分 70.0 与仓库最高终分 70 数值一致（attempt 162980，平台 `score: 70`、`harbor_score: 70`）；名次与前后差距以榜单接口为准。
- 附加分：本次查询的 3 笔状态中均未出现 `github_reason: not_found`；仓库保持私有，未领这 5 分，不据此重交。
- 数据来源：逐号各查一次 `playground status --attempt-id ID --json`（138163、162980、162981）、`playground attempt list --challenge-id challenge-4ca18f1d --limit 100 --json`（单页 3 条，`next_cursor` 为 null）、`GET /api/leaderboard?challenge_id=challenge-4ca18f1d`（34 行）。
- 本账号在这道题只有这三条提交，全部已落在版本目录，没有版本目录之外的多余 attempt。
