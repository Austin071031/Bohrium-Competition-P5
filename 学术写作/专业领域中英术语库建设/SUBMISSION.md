# 专业领域中英术语库建设

- 赛道：学术写作
- 挑战 ID：`challenge-4ca18f1d`
- 题目链接：https://play.bohrium.com/challenge/challenge-4ca18f1d

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | 学术写作/专业领域中英术语库建设/v1.0.0-探针 | 138163 | 待出分（`pending_review`，`harbor_status: needs_review`，`scoringState.state: failed`，`scoreIsFinal: false`；外层 score 0 是占位不是成绩） | — | 能跑通的最小术语库骨架：从本地材料建表/核对/维护并预填契约文件与 result.json，不加方向检查 |
| v1.1.0-证据闸门 | 学术写作/专业领域中英术语库建设/v1.1.0-证据闸门 | 162980 | scored（已出分，`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） | 70（已出分） | A 方向·上游证据真实性：五道闸门（配对完整/引文逐字可查/定位符行内含引文/来源已读/概念对应）决定收录，抽取只产候选；30/30 自检 |
| v1.2.0-维护账本 | 学术写作/专业领域中英术语库建设/v1.2.0-维护账本 | 162981 | scored（已出分，`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） | 62（已出分） | B 方向·下游版本演进：上一版每行必须有且只有一个处置（retain/merge/revise/hold），合并记去向、修订不改 ID、请求三态记账；32/32 自检 |
| v2.0.0-证据闸门账本 | 学术写作/专业领域中英术语库建设/v2.0.0-证据闸门账本 | 165899 | scored（已出分，`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） | 73（已出分） | 承接 70 分上游方向，统一 build/audit/maintain：七道有序证据闸门 + 维护账本；四合成示例端到端退出 0、selfcheck 92/92 |
| v2.1.0-增益对照账本 | 学术写作/专业领域中英术语库建设/v2.1.0-增益对照账本 | 166324 | submitted（已提交，排队中） | — | 承接 73 分 v2.0.0：补齐受控对照（baseline.py/compare.py，同输入离线双臂，基线 31 对中 9 对错配/未授权/不支持且 0 条可追溯 vs 闸门臂 22 条全部可追溯）、raw/ 原始输出与 manual-revisions.json、真实维基摘录领域示例（8 条达标）、捕获清洗与使用边界抽取；selfcheck 107/107 |

## 榜单

查询命令：`GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-4ca18f1d`（查询参数名 `challenge_id`；单题榜；查询时间 2026-12-16 14:46 北京时间）

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 3（162980、162981、165899） |
| evaluation_error 次数 | 0 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 1（138163，`pending_review`，`needs_review`，`scoreIsFinal: false`，外层 score 0 不是成绩） |
| 最高终分 | 73（v2.0.0-证据闸门账本，attempt 165899） |
| 榜单分 | 73.0（本账号行 `userId: a0516`，`name: A0516`，`rank: 23`，`score: 73.0`，`attempts: 3`） |
| rank | 23 |
| 上一名差距 | 0（rank 22，bohrccee56，attempts 2，score 73.0） |
| 下一名差距 | 2.0（rank 24，波尔用户小丸子，attempts 1，score 71.0） |
| 查询时间（北京时间） | 2026-12-16 14:46 |

- 榜单分 73.0 与仓库最高终分 73 数值一致（attempt 165899，平台 `score: 73`、`harbor_score: 73`）；名次与前后差距以榜单接口为准。
- 附加分：本次查询的 4 笔状态中均未出现 `github_reason: not_found`；仓库保持公开，未单独声明领分，不据此重交。
- 数据来源：逐号各查一次 `playground status --attempt-id ID --json`（138163、162980、162981、165899）、`playground attempt list --challenge-id challenge-4ca18f1d --limit 100 --json`（单页 4 条，`next_cursor` 为 null）、`GET /api/leaderboard?challenge_id=challenge-4ca18f1d`（34 行）。
