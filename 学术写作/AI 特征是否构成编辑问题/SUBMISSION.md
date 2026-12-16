# AI 特征是否构成编辑问题

- 赛道：学术写作
- 挑战 ID：`ai-53cb5f80`
- 题目链接：https://play.bohrium.com/challenge/ai-53cb5f80

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | `学术写作/AI 特征是否构成编辑问题/v1.0.0-探针` | 138102 | 待出分（`pending_review` / `needs_review`，`scoreIsFinal: false`） | — | 能跑通的最小判断骨架，不加方向检查 |
| v1.0.0-锚点证据账本 | `学术写作/AI 特征是否构成编辑问题/v1.0.0-锚点证据账本` | 164105 | scored（已出分，`harbor_status: scored`，`state: final`） | 69.6667 | 上游候选锚点发现与证据真实性账本：OOXML 高亮/批注/分组定位 + 逐字引文核验 + fail-closed 保护门禁 |
| v2.0.0-锚点语境账本 | `学术写作/AI 特征是否构成编辑问题/v2.0.0-锚点语境账本` | 166000 | submitted（已提交，排队中） | — | 承接 69.6667 锚点证据账本：5 段语境窗口 + 章节标题、作者范围/Word 锁定、伦理/理论/研究设计保护、过度因果外推、成组枚举门禁，合成 selftest PASS 100 |

## 总表

| Attempt | 版本 | 状态 | 得分 |
| --- | --- | --- | --- |
| 138102 | v1.0.0-探针 | 待出分（`pending_review` / `needs_review`，`scoreIsFinal: false`，`scoringState.state: failed`） | — |
| 164105 | v1.0.0-锚点证据账本 | scored（已出分，`harbor_status: scored`，`state: final`，`scoreIsFinal: true`） | 69.6667 |
| 164112 | v1.0.0-语境边界闸门 | scored（已出分，`harbor_status: scored`，`state: final`，`scoreIsFinal: true`） | 67.6667 |
| 166000 | v2.0.0-锚点语境账本 | submitted（已提交，排队中） | — |

查询命令：`playground status --attempt-id 138102 --json`、`playground status --attempt-id 164105 --json`、`playground status --attempt-id 164112 --json`、`playground status --attempt-id 166000 --json`。本账号在该题共 4 次提交，无仓库外新增 attempt。

## 榜单

- 已出分次数（含 0 分）：2
- evaluation_error 次数：0
- 预检失败次数：0
- 缺包次数：0
- 被取代次数：0
- 待出分次数：1
- 最高终分：69.6667
- 榜单分：69.67
- rank：14
- 上一名差距：0.66（rank 13，name 张成威，score 70.33，attempts 3）
- 下一名差距：0.34（rank 15，name 想吃年糕，score 69.33，attempts 3）
- 查询时间（北京时间）：2026-12-16 10:58

榜单查询：`GET https://play.bohrium.com/api/leaderboard?challenge_id=ai-53cb5f80`。返回 32 行，找到 userId `a0516` / 名称 `A0516`，rank 14，score 69.67，attempts 2。榜单分 69.67 与仓库最高终分 69.6667 一致（四舍五入差异）。`v1.0.0-探针`（138102）仍为 `pending_review` / `needs_review`，未形成终分。
