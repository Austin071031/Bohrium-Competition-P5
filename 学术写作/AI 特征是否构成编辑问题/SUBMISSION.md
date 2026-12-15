# AI 特征是否构成编辑问题

- 赛道：学术写作
- 挑战 ID：`ai-53cb5f80`
- 题目链接：https://play.bohrium.com/challenge/ai-53cb5f80

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | `学术写作/AI 特征是否构成编辑问题/v1.0.0-探针` | 138102 | 待出分（`pending_review` / `needs_review`，`scoreIsFinal: false`） | — | 能跑通的最小判断骨架，不加方向检查 |
| v1.0.0-锚点证据账本 | `学术写作/AI 特征是否构成编辑问题/v1.0.0-锚点证据账本` | 164105 | submitted（`state: queued`，`scoreIsFinal: false`） | 待出分 | 上游候选锚点发现与证据真实性账本：OOXML 高亮/批注/分组定位 + 逐字引文核验 + fail-closed 保护门禁 |
| v1.0.0-语境边界闸门 | `学术写作/AI 特征是否构成编辑问题/v1.0.0-语境边界闸门` | 164112 | submitted（`state: queued`，`scoreIsFinal: false`） | 待出分 | 下游语境功能裁决与不变量边界保护：固定矩阵指派角色 + boundary_contract + INV-1..5 闸门 |

## 总表

| Attempt | 版本 | 状态 | 得分 |
| --- | --- | --- | --- |
| 138102 | v1.0.0-探针 | 待出分（`pending_review` / `needs_review`，`scoreIsFinal: false`，`scoringState.state: failed`） | — |
| 164105 | v1.0.0-锚点证据账本 | submitted（`state: queued`，`scoreIsFinal: false`） | 待出分 |
| 164112 | v1.0.0-语境边界闸门 | submitted（`state: queued`，`scoreIsFinal: false`） | 待出分 |

查询命令：`playground status --attempt-id 164105 --json`、`playground status --attempt-id 164112 --json`。本账号在该题共 3 次提交，无仓库外新增 attempt。

## 榜单

- 已出分次数（含 0 分）：0
- evaluation_error 次数：0
- 预检失败次数：0
- 缺包次数：0
- 被取代次数：0
- 待出分次数：3
- 最高终分：无（尚无已出分记录）
- 榜单分：未上榜
- rank：未上榜
- 上一名差距：无
- 下一名差距：无
- 查询时间（北京时间）：2026-12-15 16:19

榜单查询：`GET https://play.bohrium.com/api/leaderboard?challenge_id=ai-53cb5f80`。返回 26 行，未找到 userId `a0516` 或显示名 `A0516`。三次提交均未形成终分，因此仓库最高分仍为空，与榜单无分一致。
