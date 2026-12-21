# 起草中的冗余防御性表达预防

- 赛道：学术写作
- 挑战 ID：`challenge-b54a152b`
- 题目链接：https://play.bohrium.com/challenge/challenge-b54a152b

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | 学术写作/起草中的冗余防御性表达预防/v1.0.0-探针 | 138118 | 待出分（`status: pending_review`，`harbor_status: needs_review`，`scoringState.state: failed`，`scoreIsFinal: false`） | 未出分 | 能跑通的最小起草骨架，按来源状态写入讨论并预填 result.json，不加方向检查 |
| v1.0.0-路由方向 | 学术写作/起草中的冗余防御性表达预防/v1.0.0-路由方向 | 162838 | scored / final（`scoreIsFinal: true`，`harbor_status: scored`） | 72.3333（已出分） | 上游方向（claim ledger）：先按提纲声明状态把每条路由到事实／边界／阴性／待核实／建议，再成句，待核实强制为问句 |
| v1.0.0-预防闸门 | 学术写作/起草中的冗余防御性表达预防/v1.0.0-预防闸门 | 162839 | scored / final（`scoreIsFinal: true`，`harbor_status: scored`） | 73.6667（已出分） | 下游方向（prevention guard）：起草后按 F1 缺陷膨胀／F2 无支撑退让／F3 边界丢失／F4 力度膨胀四条不变量审计并就地修复，支持 `--audit` 复核任意初稿 |
| v2.0.0-预防闸门 | 学术写作/起草中的冗余防御性表达预防/v2.0.0-预防闸门 | 164275 | scored / final（`scoreIsFinal: true`，`harbor_status: scored`） | 71.3333（已出分） | 承接 162839 下游闸门：F1–F7 七条不变量（新增数字编造／极性反转／必需覆盖）＋多源读题与表格/JSON 提纲解析＋更自然的起草衔接，selfcheck 14/14 |
| v2.0.0-证据脊柱起草 | 学术写作/起草中的冗余防御性表达预防/v2.0.0-证据脊柱起草 | 166251 | scored / final（`scoreIsFinal: true`，`harbor_status: scored`） | 65（已出分） | 换轨综合优先：证据脊柱 11 种语篇角色 + 四层直接综合（发现与机制／设计与方法／边界与放大范围／开放问题与后续）＋ V1–V5 验证与逐字回退，selfcheck 16/16 |

## 提交记录

| Attempt | 版本 | 提交时间（北京时间） | 状态 | 得分 | 查询命令 | 包 |
| --- | --- | --- | --- | --- | --- | --- |
| 138118 | v1.0.0-探针 | 2026-12-03 00:52 | 待出分（`status: pending_review`，`harbor_status: needs_review`，`scoringState.state: failed`，`scoreIsFinal: false`；待复核中的 0 不是成绩） | 未出分 | `playground status --attempt-id 138118 --json` | 见 `v1.0.0-探针/SUBMISSION.md` |
| 162838 | v1.0.0-路由方向 | 2026-12-14 23:16 | scored / final（`scoreIsFinal: true`，`harbor_status: scored`） | 72.3333（已出分） | `playground status --attempt-id 162838 --json` | `final.zip` sha256 `2f1b999268a0019a0d55025edfa740cc28f552cea4f089ebac3a84eab396d4bf`，23 文件 / 29524 字节 |
| 162839 | v1.0.0-预防闸门 | 2026-12-14 23:18 | scored / final（`scoreIsFinal: true`，`harbor_status: scored`） | 73.6667（已出分） | `playground status --attempt-id 162839 --json` | `final.zip` sha256 `4cc8248506e24232dcd785b93aa83ca37f854a74b8e85af31c7ed7df734ca60f`，24 文件 / 30238 字节 |
| 164275 | v2.0.0-预防闸门 | 2026-12-15 17:26 | scored / final（`scoreIsFinal: true`，`harbor_status: scored`） | 71.3333（已出分） | `playground status --attempt-id 164275 --json` | `bundle-clean.zip` sha256 `d40f8cdb8c3cbfc4fc755e17820334ccce2256dc54fefdce6b1222b6f5d3fcdb`，27 文件 / 56243 字节 |
| 166251 | v2.0.0-证据脊柱起草 | 2026-12-16 14:57 | scored / final（`scoreIsFinal: true`，`harbor_status: scored`） | 65（已出分） | `playground status --attempt-id 166251 --json` | `bundle-clean.zip` sha256 `62874487f02730f155c4a2130840906f3f825eb7e8627e076521c33618d38919`，29 文件 / 69648 字节 |

版本目录 `v2.0.0-预防闸门/SUBMISSION.md` 表内写明 Attempt ID `164275`；该次为上一轮唯一一次提交，2026-12-16 14:04 查询为 scored / final，得分 71.3333。

版本目录 `v2.0.0-证据脊柱起草/SUBMISSION.md` 表内写明 Attempt ID `166251`；2026-12-21 16:10 查询为 scored / final，得分 65。

版本目录 `v1.0.0-路由方向/` 与 `v1.0.0-预防闸门/` 的 `SUBMISSION.md` 表内均未写 Attempt ID。
按约定，唯一的对应关系是版本目录 `SUBMISSION.md` 表内的 Attempt ID，故 attempts 162838、162839
不写入任何版本目录，单独登记在 `提交登记说明.md` 待人工确认；本题最高终分 73.6667 取自已出分记录 `162839`。

上述提交均由官方 Harness 在评测时运行；本题每题 5 次额度，当前已用 5 次（`attempt 138118` 探针 + `162838` + `162839` + `164275` + `166251`）。

## 榜单

查询命令：`GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-b54a152b`（查询参数名 `challenge_id`；查询时间 2026-12-21 16:10 北京时间）

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 4 |
| evaluation_error 次数 | 0 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 1 |
| 最高终分 | 73.6667（attempt 162839；版本目录未写 Attempt ID，登记在 `提交登记说明.md`） |
| 榜单分 | 73.67 |
| rank | 26 |
| 上一名差距 | 0（rank 25，Kevin，attempts 4，score 73.67） |
| 下一名差距 | 0（rank 27，henry，attempts 1，score 73.67） |
| 查询时间（北京时间） | 2026-12-21 16:10 |
