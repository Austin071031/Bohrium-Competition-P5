# 学术论文写作

- 赛道：学术写作
- 挑战 ID：`challenge-308a6fdc`
- 题目链接：https://play.bohrium.com/challenge/challenge-308a6fdc

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | 学术写作/学术论文写作/v1.0.0-探针 | 138086 | scored（已出分，final） | 55.6667 | 能跑通的最小探针骨架：按章节原样写入稿件并预填 result.json，不加方向检查 |
| v2.0.0-增益补齐 | 学术写作/学术论文写作/v2.0.0-增益补齐 | 162493 | scored（已出分，final） | 58.6667 | 同 v2，修掉第一轮暴露的审计误报（引用年份被当数值、实测数字被要求挂引用）后重交 |
| v2.0.0-增益补齐 | 学术写作/学术论文写作/v2.0.0-增益补齐 | 162395 | evaluation_error | — | 首版 v2：`--verify` 审计模式，但审计对自身输出过度报警 |
| v3.0.0-准入闸门 | 学术写作/学术论文写作/v3.0.0-准入闸门 | 163863 | submitted（排队评测中） | 待出分 | 上游准入：句子进稿前 admit/hold，冲突值不选边，不重算统计 |

## 提交总表

本表覆盖平台该题本账号的 18 条提交（2026-12-15 14:10 北京时间，含刚提交的 `163863`）。`138086`、`162395`、`162493`、`163863` 落在版本目录里；其余 14 条没有任何版本目录写过，登记在 `提交登记说明.md`，版本归属待人工确认。

| Attempt | 版本 | 状态 | 得分 |
| --- | --- | --- | --- |
| 163863 | v3.0.0-准入闸门 | submitted（排队评测中） | 待出分 |
| 162493 | v2.0.0-增益补齐 | scored（已出分，final） | 58.6667 |
| 162395 | v2.0.0-增益补齐 | evaluation_error | — |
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

分类口径按字段判定：`status=scored` + `resultsJson.harbor_status=scored` + `scoringState.scoreIsFinal=true` + `scoringState.state=final` 记为已出分；`harbor_status` 或 `non_scored_subtype` 为 `evaluation_error` 记为 evaluation_error；`execLog` 含「未进入沙箱评测」「不扣次数」或 unsupported Skill resource 记为预检失败。本轮缺包 0、被取代 0、待出分 1（163863 仍在排队）。162395 的 execLog 不含「已被后续提交取代」或 superseded。

## 榜单

- 已出分次数（含 0 分）：8
- evaluation_error 次数：4
- 预检失败次数：5
- 缺包次数：0
- 被取代次数：0
- 待出分次数：1（attempt 163863，`state: queued`，外层 score 0 不是终分）
- 最高终分：67
- 榜单分：67.0
- rank：23
- 上一名差距：0.33（rank 22，name wo，score 67.33，attempts 7）
- 下一名差距：0（rank 24，name NIUXUDONG，score 67.0，attempts 4）
- 查询时间（北京时间）：2026-12-15 12:03
