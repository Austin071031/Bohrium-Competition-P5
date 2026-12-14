# 去防御性写作 Skill 的触发与范围判断

- 赛道：学术写作
- 挑战 ID：`challenge-7817b701`
- 题目链接：https://play.bohrium.com/challenge/challenge-7817b701

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | 学术写作/去防御性写作 Skill 的触发与范围判断/v1.0.0-探针 | 138133 | 待出分（pending_review，scoreIsFinal false） | — | 能跑通的最小触发与范围判断骨架，预填 result.json，不加方向检查 |
| v2.0.0-边界路由 | 学术写作/去防御性写作 Skill 的触发与范围判断/v2.0.0-边界路由 | 162919 | 已提交，排队评测中（queued，scoreIsFinal false） | — | 方向一（上游）：动笔前按当前轮请求路由 action/object/version/scope，逐交付物判 `dehedge_trigger`，含糊则澄清不交猜测稿；selfcheck 27 条含反向断言 |
| v2.0.0-交付闸门 | 学术写作/去防御性写作 Skill 的触发与范围判断/v2.0.0-交付闸门 | 162925 | 已提交，排队评测中（queued，scoreIsFinal false） | — | 方向二（下游）：对已备好的交付做 G1–G4 四道闸门审计（原样逐字、忠实保类、范围外存活、版本归属、澄清不猜），只判不改；selfcheck 含拒绝用例 |

## 提交登记

| Attempt | 说明 |
| --- | --- |
| 162913 | 打包方式不合服务端要求，bundle 未上传成功，未进入评测、不占配额；已由 162919 取代（同一技能树，走 CLI 默认打包）。不配对到任何版本目录。 |

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 0 |
| evaluation_error 次数 | 0 |
| 预检失败次数 | 0 |
| 缺包次数 | 1（162913：`bundle must contain exactly one native_trace file`） |
| 被取代次数 | 1（162913 被 162919 取代） |
| 待出分次数 | 3（138133、162919、162925） |
| 最高终分 | 无（无已出分记录） |
| 榜单分 | 未上榜（接口数组 25 行内无 userId `a0516` / 显示名 `A0516`） |
| rank | 未上榜 |
| 上一名差距 | 无（未上榜） |
| 下一名差距 | 无（未上榜） |
| 查询时间 | 2026-12-14 23:17（北京时间，榜单与 138133 状态）；提交时间 2026-12-15 00:00（北京时间，162919 / 162925） |

- 榜单分与仓库最高终分：榜单未收录本账号，仓库也无已出分记录，两者不冲突。
- GitHub 公开链接附加分：本题 5 分不领，仓库保持私有，`github_reason: not_found` 时不据此重交。
- 数据来源：`playground status --attempt-id 138133 --json`（一次）、`playground attempt list --challenge-id challenge-7817b701 --limit 100 --json`（`next_cursor` 为 null）、`GET /api/leaderboard?challenge_id=challenge-7817b701`；162919 / 162925 取自 `playground submit` 返回。
- 配额：本题 5 次，已用 3 次（2026-12-15 00:00 北京时间平台回报 `used: 3`）。
