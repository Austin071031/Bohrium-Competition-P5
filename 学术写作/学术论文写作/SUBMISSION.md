# 学术论文写作

- 赛道：学术写作
- 挑战 ID：`challenge-308a6fdc`
- 题目链接：https://play.bohrium.com/challenge/challenge-308a6fdc

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | 学术写作/学术论文写作/v1.0.0-探针 | 138086 | scored（已出分，final） | 55.6667 | 能跑通的最小探针骨架：按章节原样写入稿件并预填 result.json，不加方向检查 |
| v2.0.0-增益补齐 | 学术写作/学术论文写作/v2.0.0-增益补齐 | 162493 | submitted（已提交，排队评测中） | 待出分 | 同 v2，修掉第一轮暴露的审计误报（引用年份被当数值、实测数字被要求挂引用）后重交 |
| v2.0.0-增益补齐 | 学术写作/学术论文写作/v2.0.0-增益补齐 | 162395 | superseded（被 162493 取代） | — | 首版 v2：`--verify` 审计模式，但审计对自身输出过度报警 |

## 提交总表

本表覆盖平台该题本账号的全部 17 条提交。只有 `138086`、`162395`、`162493` 落在版本目录里；其余 14 条没有任何版本目录写过，登记在 `提交登记说明.md`，版本归属待人工确认。

| Attempt | 版本 | 状态 | 得分 |
| --- | --- | --- | --- |
| 162493 | v2.0.0-增益补齐 | submitted（排队评测中） | 待出分 |
| 162395 | v2.0.0-增益补齐 | superseded（被 162493 取代） | — |
| 138086 | v1.0.0-探针 | scored（已出分，final） | 55.6667 |
| 108020 | 待人工确认 | evaluation_error | — |
| 106698 | 待人工确认 | scored（已出分，final） | 66 |
| 106696 | 待人工确认 | scored（已出分，final） | 67 |
| 106694 | 待人工确认 | scored（已出分，final） | 60 |
| 106692 | 待人工确认 | scored（已出分，final） | 64.3333 |
| 106688 | 待人工确认 | scored（已出分，final） | 63 |
| 99608 | 待人工确认 | 预检失败 | — |
| 99607 | 待人工确认 | 预检失败 | — |
| 99606 | 待人工确认 | 预检失败 | — |
| 99605 | 待人工确认 | 预检失败 | — |
| 99604 | 待人工确认 | 预检失败 | — |
| 88991 | 待人工确认 | evaluation_error | — |
| 71602 | 待人工确认 | scored（已出分，final） | 58.6667 |
| 71227 | 待人工确认 | evaluation_error | — |

分类口径按字段判定：`status=scored` + `resultsJson.harbor_status=scored` + `scoringState.scoreIsFinal=true` + `scoringState.state=final` 记为已出分；`harbor_status` 或 `non_scored_subtype` 为 `evaluation_error` 记为 evaluation_error；`execLog` 含「未进入沙箱评测 · 格式不匹配（不扣次数）」与 `unsupported Skill resource` 记为预检失败。本轮没有缺包、没有被取代、没有待出分。

## 榜单

- 已出分次数（含 0 分）：6
- evaluation_error 次数：4
- 预检失败次数：5
- 缺包次数：0
- 被取代次数：0
- 待出分次数：1（attempt 162493，`state: queued`）
- 被取代次数：1（attempt 162395 被 162493 取代）
- 最高终分：67（attempt 106696，已出分；该 attempt 未落在任何版本目录）
- 榜单分：67.0
- rank：23
- 上一名差距：0.33（rank 22 `wo`，score 67.33，attempts 7；67.33 − 67.0 = 0.33）
- 下一名差距：0（rank 24 `NIUXUDONG`／userId `niuxudong`，score 67.0，attempts 4；两行 score 相同）
- 查询时间（北京时间 / Asia/Hong_Kong）：2026-12-14 20:25
- 榜单接口：`GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-308a6fdc`

口径说明：仓库最高终分取已出分记录里的最大 `score`，为 67（attempt 106696），而该 attempt 没有写过任何版本目录，因此版本目录 `v1.0.0-探针` 的得分仍是它自己的 55.6667，两者不混写。榜单分与仓库最高终分一致，均为 67。排名、前后名与差距以单题榜接口返回的 `rank`、`score`、`attempts` 原值为准，未自行重排。

GitHub 公开链接附加分 5 分未领取：仓库保持私有，本轮不修改可见性，也不据此重交。
