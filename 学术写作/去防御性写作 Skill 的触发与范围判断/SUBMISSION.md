# 去防御性写作 Skill 的触发与范围判断

- 赛道：学术写作
- 挑战 ID：`challenge-7817b701`
- 题目链接：https://play.bohrium.com/challenge/challenge-7817b701

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | 学术写作/去防御性写作 Skill 的触发与范围判断/v1.0.0-探针 | 138133 | 待出分（`pending_review`，`harbor_status: needs_review`，`scoringState.state: failed`，`scoreIsFinal: false`） | — | 能跑通的最小触发与范围判断骨架，预填 result.json，不加方向检查 |
| v2.0.0-边界路由 | 学术写作/去防御性写作 Skill 的触发与范围判断/v2.0.0-边界路由 | 162919 | scored（已出分，`scoreIsFinal: true`，`state: final`） | 75.3333 | 方向一（上游）：动笔前按当前轮请求路由 action/object/version/scope，逐交付物判 `dehedge_trigger`，含糊则澄清不交猜测稿；selfcheck 27 条含反向断言 |
| v2.0.0-交付闸门 | 学术写作/去防御性写作 Skill 的触发与范围判断/v2.0.0-交付闸门 | 162925 | scored（已出分，`scoreIsFinal: true`，`state: final`） | 53 | 方向二（下游）：对已备好的交付做 G1–G4 四道闸门审计（原样逐字、忠实保类、范围外存活、版本归属、澄清不猜），只判不改；selfcheck 含拒绝用例 |
| v3.0.0-边界路由升级 | 学术写作/去防御性写作 Skill 的触发与范围判断/v3.0.0-边界路由升级 | 165892 | scored（已出分，`scoreIsFinal: true`，`state: final`） | 75.3333 | 上游升级：真实子句级清理臂、否定词/判断题防误报、引文+改稿同轮拆分、角色化版本解析、忠实/判断由 Agent 成文并诚实 partial；selfcheck 46 条 |
| v4.0.0-闭包证据账本 | 学术写作/去防御性写作 Skill 的触发与范围判断/v4.0.0-闭包证据账本 | 166327 | 待出分（submitted，排队中，`scoreIsFinal: false`，外层 score 0 不是成绩） | — | 换方向（不再纯改路由正则）：SHA-256 材料账本 + 逐交付物闭包 + 确定性候选认证（原样/有界清稿/澄清）+ 模型成文约束 + `--replies` 成文后复核 + 逐轮 `--request` 不预读；selfcheck 70 条 |

## 提交总表

本表覆盖平台该题本账号的 6 条提交（新增 166327，2026-12-16 15:56 提交，未查分不轮询）（2026-12-16 14:36 北京时间逐号查一次 `playground status --attempt-id ID --json`；`playground attempt list --challenge-id challenge-7817b701 --limit 100 --json` 单页 5 条，`next_cursor` 为 null）。`138133`、`162919`、`162925`、`165892` 落在版本目录里；`162913` 没有任何版本目录写过，登记在 `提交登记说明.md`，版本归属待人工确认。

| Attempt | 版本 | 状态 | 得分 |
| --- | --- | --- | --- |
| 166327 | v4.0.0-闭包证据账本 | submitted（排队中，待出分） | — |
| 165892 | v3.0.0-边界路由升级 | scored（已出分，final） | 75.3333 |
| 162925 | v2.0.0-交付闸门 | scored（已出分，final） | 53 |
| 162919 | v2.0.0-边界路由 | scored（已出分，final） | 75.3333 |
| 162913 | 待人工确认 | 被取代 | — |
| 138133 | v1.0.0-探针 | 待出分（pending_review，scoreIsFinal false） | — |

## 提交登记（待人工确认版本）

| Attempt | 说明 |
| --- | --- |
| 162913 | `execLog` 写明「未评测 · 已被后续提交取代」（superseded by attempt 162919）；未进入评测，不算已出分。不配对到任何版本目录。 |

## 榜单

查询命令：`GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-7817b701`（查询参数名 `challenge_id`；单题榜，接口返回 30 行；查询时间 2026-12-16 14:36 北京时间）

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 3（162919、162925、165892） |
| evaluation_error 次数 | 0 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 1（162913，被 162919 取代） |
| 待出分次数 | 1（138133，`pending_review`，`scoreIsFinal: false`，外层 score 0 不是成绩） |
| 最高终分 | 75.3333（v2.0.0-边界路由 162919 与 v3.0.0-边界路由升级 165892 并列） |
| 榜单分 | 75.33（本账号行 `userId: a0516`，`name: A0516`，`rank: 10`，`score: 75.33`，`attempts: 3`） |
| rank | 10 |
| 上一名差距 | 0.34（rank 9，Quetzal，attempts 4，score 75.67） |
| 下一名差距 | 0（rank 11，jiang，attempts 3，score 75.33） |
| 查询时间（北京时间） | 2026-12-16 14:36 |

- 榜单分 75.33 与仓库最高终分 75.3333 是同一条记录（attempt 162919、165892，平台 `score: 75.3333`、`harbor_score: 75.333333`）的两种精度，数值一致；名次与前后差距以榜单接口为准。
