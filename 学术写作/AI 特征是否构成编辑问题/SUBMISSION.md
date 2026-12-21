# AI 特征是否构成编辑问题

- 赛道：学术写作
- 挑战 ID：`ai-53cb5f80`
- 题目链接：https://play.bohrium.com/challenge/ai-53cb5f80

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | `学术写作/AI 特征是否构成编辑问题/v1.0.0-探针` | 138102 | 待出分（`pending_review` / `needs_review`，`scoreIsFinal: false`） | — | 能跑通的最小判断骨架，不加方向检查 |
| v1.0.0-锚点证据账本 | `学术写作/AI 特征是否构成编辑问题/v1.0.0-锚点证据账本` | 164105 | scored（已出分，`harbor_status: scored`，`state: final`） | 69.6667 | 上游候选锚点发现与证据真实性账本：OOXML 高亮/批注/分组定位 + 逐字引文核验 + fail-closed 保护门禁 |
| v1.0.0-语境边界闸门 | `学术写作/AI 特征是否构成编辑问题/v1.0.0-语境边界闸门` | 164112 | scored（已出分，`harbor_status: scored`，`state: final`） | 67.6667 | 下游语境功能裁决与不变量边界保护：固定矩阵指派角色 + boundary_contract + INV-1..5 闸门 |
| v2.0.0-锚点语境账本 | `学术写作/AI 特征是否构成编辑问题/v2.0.0-锚点语境账本` | — | 版本目录未写 Attempt ID，不建分 | — | 承接 69.6667 锚点证据账本：5 段语境窗口 + 章节标题、作者范围/Word 锁定、伦理/理论/研究设计保护、过度因果外推、成组枚举门禁，合成 selftest PASS 100 |
| v3.0.0-逐句功能复核 | `学术写作/AI 特征是否构成编辑问题/v3.0.0-逐句功能复核` | 174175 | submitted（`state: queued`，`score: 0` 为排队占位，不是成绩） | — | 逐句功能复核：先读候选所在句、前后句和作者范围，再判断应修改或应保留 |

## 总表

| Attempt | 版本 | 状态 | 得分 |
| --- | --- | --- | --- |
| 138102 | v1.0.0-探针 | 待出分（`pending_review` / `needs_review`，`scoreIsFinal: false`，`scoringState.state: failed`） | — |
| 164105 | v1.0.0-锚点证据账本 | scored（已出分，`harbor_status: scored`，`state: final`，`scoreIsFinal: true`） | 69.6667 |
| 164112 | v1.0.0-语境边界闸门 | scored（已出分，`harbor_status: scored`，`state: final`，`scoreIsFinal: true`） | 67.6667 |
| 166000 | 待人工确认版本 | scored（已出分，`harbor_status: scored`，`state: final`，`scoreIsFinal: true`） | 55.6667 |
| 174175 | v3.0.0-逐句功能复核 | submitted（`state: queued`，返回 `score: 0` 是排队占位） | — |

查询命令：`playground status --attempt-id 138102 --json`、`playground status --attempt-id 164105 --json`、`playground status --attempt-id 164112 --json`、`playground status --attempt-id 166000 --json`、`playground status --attempt-id 174175 --json`。本账号在该题共 5 次提交。`166000` 未写入任何版本目录 `SUBMISSION.md`，登记在 `提交登记说明.md`，待人工确认版本。`174175` 提交时间北京时间 2026-12-21 16:08，尚未出分，榜单仍以 2026-12-21 15:55 的查询为准。

## 榜单

- 已出分次数（含 0 分）：3
- evaluation_error 次数：0
- 预检失败次数：0
- 缺包次数：0
- 被取代次数：0
- 待出分次数：2（`138102` 仍为 pending_review；`174175` 已提交、排队中，未出分）
- 最高终分：69.6667
- 榜单分：69.67
- rank：21
- 上一名差距：0.33（rank 20，name forget me not，score 70.0，attempts 1）
- 下一名差距：0.34（rank 22，name 想吃年糕，score 69.33，attempts 3）
- 查询时间（北京时间）：2026-12-21 15:55
