# AI 特征如何改得更好

- 赛道：学术写作
- 挑战 ID：`ai-e194e609`
- 题目链接：https://play.bohrium.com/challenge/ai-e194e609

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | `学术写作/AI 特征如何改得更好/v1.0.0-探针` | 138073 | 待出分 | 未出分 | 能跑通的最小保真改写骨架，不加方向检查 |
| v2.0.0-增益补齐 | `学术写作/AI 特征如何改得更好/v2.0.0-增益补齐` | 162669 | 已提交·排队 | 未出分 | AI 特征清单 + 六条保真护栏核验器 + extract/verify/emit 三段式可核交付 |
| v2.0.0-保真改写 | `学术写作/AI 特征如何改得更好/v2.0.0-保真改写` | 162705 | 待出分 | — | 两段式 prepare/finalize + 八类保真闸门 + 20 条自检 + 三案例 A/B 验证 |

## 总表

| Attempt | 版本 | 状态 | 得分 |
| --- | --- | --- | --- |
| 138073 | v1.0.0-探针 | 待出分（`pending_review`，`scoreIsFinal: false`） | — |
| 162669 | v2.0.0-增益补齐 | 已提交·排队（`scoreIsFinal: false`） | — |
| 162705 | v2.0.0-保真改写 | 待出分（`scoringState.state: queued`，`scoreIsFinal: false`） | — |

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 0 |
| evaluation_error 次数 | 0 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 3 |
| 已接收次数 | 3 |
| 剩余次数 | 2 |
| 最高终分 | 无（本题尚无已出分记录） |
| 榜单分 | 无（本账号未出现在本题榜上） |
| rank | 未上榜 |
| 上一名差距 | 无 |
| 下一名差距 | 无 |
| 查询时间（北京时间） | 2026-12-14 22:07 |

- 题目榜接口：`GET https://play.bohrium.com/api/leaderboard?challenge_id=ai-e194e609`（查询参数名为 `challenge_id`）。未找到 userId `a0516` 或显示名 `A0516`。
- 已接收次数 = 已出分 + 待出分 + evaluation_error + 缺包 + 被取代 = 3；剩余次数 = 5 − 3 = 2。12 月赛每人每期每题 5 次，这里只记账。
- 本题为 Skill 创作任务：评分为外部 Harbor verifier（`harbor_external_verifier`），提交入口 `/app/submission/SKILL.md`。
- 本次提交 attempts 列表：`138073`（v1.0.0-探针）、`162669`（v2.0.0-增益补齐）、`162705`（v2.0.0-保真改写），无仓库未登记的多余 attempt。
- v2.0.0-保真改写 的本轮 A/B 验证记录：A 均值 R 90.56 / B 均值 R 94.09，三案例全部 B ≥ A，B 无重大保真错误，均值 R3 30.17 → 31.09。证据在 `v2.0.0-保真改写/ab/results/`。
- 状态中未见 `github_reason: not_found`，无 GitHub 附加分备注。
