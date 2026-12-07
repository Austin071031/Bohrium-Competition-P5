# 学术 PPT 模板与格式适配

- 赛道：学术PPT
- 挑战 ID：`ppt-710fbc72`
- 题目链接：https://play.bohrium.com/challenge/ppt-710fbc72

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-初版 | 学术PPT/学术 PPT 模板与格式适配/v1.0.0-初版 | 138687 | evaluation_error | evaluation_error | 74063 原样 |
| v1.0.1-打包修复 | 学术PPT/学术 PPT 模板与格式适配/v1.0.1-打包修复 | 138978 | 已出分 | 62.3333 | 平台未评后重交同一清洗包 |
| v1.1.0-补齐主产物 | 学术PPT/学术 PPT 模板与格式适配/v1.1.0-补齐主产物 | 140040 | 已出分 | 62.3333 | 原生表格移植 |
| v1.2.0-增益套用 | 学术PPT/学术 PPT 模板与格式适配/v1.2.0-增益套用 | 140602 | 已出分 | 61 | 听众时长收束 + 行距先于字号 + 同版式标题对齐 |
| v1.3.0-内容编译 | 学术PPT/学术 PPT 模板与格式适配/v1.3.0-内容编译 | 145350 | 已出分 | 55.6667 | 模型写计划 + 脚本编译模板 + 自动兜底地板；删除行数收束 |
| v1.4.0-保真主线 | 学术PPT/学术 PPT 模板与格式适配/v1.4.0-保真主线 | 149748 | 已出分 | 57.6667 | 回 v1.1.0 引擎；原文顺序均分消灭空壳补页 + 标题逐字取自原文；零模型请求 |

## 榜单

- 已出分次数（含 0 分）：16（其中 0 分 4 次：72600、73002、73187、73414）
- evaluation_error 次数：1（attempt 138687，Harbor 沙箱执行 ConnectTimedout，未进入有效评测）
- 预检失败次数：0
- 缺包次数：0
- 被取代次数：0
- 待出分次数：0（149748 已于 2026-12-07 21:43 北京时间转为 final）
- 最高终分：83（attempt 74063，见 提交登记说明.md，待人工确认版本）
- 榜单分：83.0（与仓库最高分一致）
- rank：3（共 95 行）
- 上一名差距：0（rank 2，Kevin，attempts 21，score 83.0）
- 下一名差距：6.33（rank 4，贺丽智2119260014，attempts 2，score 76.67）
- 本次查询的 attempt 数：17（6 个已登记版本目录 + 11 个仅登记在 提交登记说明.md）；每号只查一次，无轮询
- 查询时间：2026-12-07 21:43（北京时间）
- 榜单接口：`GET https://play.bohrium.com/api/leaderboard?challenge_id=ppt-710fbc72`（参数名 `challenge_id`）
- 状态字段无 `github_reason: not_found`；仓库保持私有，未领 GitHub 附加分 5 分

第五期六次提交的终分序列：138978 = 140040 = 62.3333（并列最高）、140602 = 61、149748 = 57.6667、145350 = 55.6667。评语只有两档：62.3333 与 61 为 "Solid — refine for a more complete and rigorous solution."，55.6667 与 57.6667 为 "Partial credit — push your agent for a more complete, genuinely-derived solution."；评语在 61–62.3333 与 55.6667–57.6667 之间跳档，与终分同向变化，不能据此断定评语单独诊断了某一次的内容问题。

字段口径说明：attempt 107635/107640/107641/107643/107644 五个记录里 `resultsJson.non_scored_subtype` 仍写着 `evaluation_error`，但同一记录 `status=scored`、`harbor_status=scored`、`scoringState.scoreIsFinal=true`、`scoringState.state=final`、`scoringDetails.gradable=true` 且给出实数终分（66.3333/65.6667/59.3333/58/65），已出分四项条件全部成立，故按题面「已出分」在先的口径计入已出分。这五个是第四期提交，未并入本题目录的任何版本。
