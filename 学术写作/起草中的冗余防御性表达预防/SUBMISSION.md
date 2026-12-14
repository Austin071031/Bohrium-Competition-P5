# 起草中的冗余防御性表达预防

- 赛道：学术写作
- 挑战 ID：`challenge-b54a152b`
- 题目链接：https://play.bohrium.com/challenge/challenge-b54a152b

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | 学术写作/起草中的冗余防御性表达预防/v1.0.0-探针 | 138118 | 待出分 | 未出分 | 能跑通的最小起草骨架，按来源状态写入讨论并预填 result.json，不加方向检查 |
| v1.0.0-路由方向 | 学术写作/起草中的冗余防御性表达预防/v1.0.0-路由方向 | 162838 | 待出分 | 未出分 | 上游方向（claim ledger）：先按提纲声明状态把每条路由到事实／边界／阴性／待核实／建议，再成句，待核实强制为问句 |
| v1.0.0-预防闸门 | 学术写作/起草中的冗余防御性表达预防/v1.0.0-预防闸门 | 162839 | 待出分 | 未出分 | 下游方向（prevention guard）：起草后按 F1 缺陷膨胀／F2 无支撑退让／F3 边界丢失／F4 力度膨胀四条不变量审计并就地修复，支持 `--audit` 复核任意初稿 |

## 提交记录

| Attempt | 版本 | 提交时间（北京时间） | 状态 | 查询命令 | 包 |
| --- | --- | --- | --- | --- | --- |
| 162838 | v1.0.0-路由方向 | 2026-12-14 23:16 | 待出分（`status: submitted`，`scoringState.state: queued`，`scoreIsFinal: false`；排队中的 0 不是成绩） | `playground status --attempt-id 162838 --json` | `final.zip` sha256 `2f1b999268a0019a0d55025edfa740cc28f552cea4f089ebac3a84eab396d4bf`，23 文件 / 29524 字节 |
| 162839 | v1.0.0-预防闸门 | 2026-12-14 23:18 | 待出分（`status: submitted`，`scoringState.state: queued`，`scoreIsFinal: false`） | `playground status --attempt-id 162839 --json` | `final.zip` sha256 `4cc8248506e24232dcd785b93aa83ca37f854a74b8e85af31c7ed7df734ca60f`，24 文件 / 30238 字节 |

两包均由官方 Harness 在评测时运行；本题每题 5 次额度，当前已用 3 次（`attempt 138118` 探针 + 本次两次）。

## 榜单

查询命令：`GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-b54a152b`（查询参数名 `challenge_id`；查询时间 2026-12-14 22:35 北京时间）

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 0 |
| evaluation_error 次数 | 0 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 1 |
| 最高终分 | 无（尚无已出分记录） |
| 榜单分 | 无（未上榜） |
| rank | 未上榜 |
| 上一名差距 | 未上榜 |
| 下一名差距 | 未上榜 |
