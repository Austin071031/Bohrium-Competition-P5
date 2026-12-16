# 去除稿件中的冗余防御性表达

- 赛道：学术写作
- 挑战 ID：`challenge-44dab433`
- 题目链接：https://play.bohrium.com/challenge/challenge-44dab433

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | 学术写作/去除稿件中的冗余防御性表达/v1.0.0-探针 | 138129 | evaluation_error | 未出分 | 能跑通的最小探针骨架：规范化空白并预填完整讨论与 result.json，不加方向检查 |
| v2.0.0-证据账本 | 学术写作/去除稿件中的冗余防御性表达/v2.0.0-证据账本 | 162896 | scored / final（`scoreIsFinal: true`，`harbor_status: scored`） | 66.08（已出分） | 上游方向（材料证据账本）：改稿前先按材料 ground test 给成稿每句定处置，每条删除锚到记录/编辑要求的一行，改稿只是账本的执行 |
| v2.0.0-防御审计 | 学术写作/去除稿件中的冗余防御性表达/v2.0.0-防御审计 | 162897 | scored / final（`scoreIsFinal: true`，`harbor_status: scored`） | 62.63（已出分） | 下游方向（防御审计闸门）：改稿后按 D1 无据疑虑／D2 先立后否／D3 空泛退让／D4 边界丢失四条不变式审计并就地修复，逐条留痕，支持 `--audit` |
| v2.1.0-证据锚点改稿 | 学术写作/去除稿件中的冗余防御性表达/v2.1.0-证据锚点改稿 | 165878 | scored / final（`scoreIsFinal: true`，`harbor_status: scored`） | 72.6（已出分） | 承接 66.08 的上游账本方向，处置粒度从整句推进到子句：混合句只删防御性子句，括号与统计量原子化，剥离残留从属连词/句首填充语，边界与数字冲突时原样保留并报 `partial`；双语触发词 + 52 条自检 |
| v2.2.0-证据锚点增强 | 学术写作/去除稿件中的冗余防御性表达/v2.2.0-证据锚点增强 | 166270 | submitted / queued（`scoringState.state: queued`，`scoreIsFinal: false`） | 待出分 | 承接 72.6 方向继续增强：谨慎谓语附着剥离、接地状语搜救（未接地诚实报 `partial`）、填充子句丢弃、悬空连接词过渡修复、具体限制优先于泛化退让、子句切分边界修正与双语词库扩充；65 条自检 |

## 榜单

查询命令：`GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-44dab433`（查询参数名 `challenge_id`；查询时间 2026-12-16 15:21 北京时间）

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 3 |
| evaluation_error 次数 | 1 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 1（attempt 166270，v2.2.0-证据锚点增强） |
| 最高终分 | 72.6（v2.1.0-证据锚点改稿，attempt 165878） |
| 榜单分 | 72.6 |
| rank | 24 |
| 上一名差距 | 0.4（rank 23，PPG，attempts 1，score 73.0） |
| 下一名差距 | 0.1（rank 25，刘宇轩，attempts 3，score 72.5） |
| 查询时间（北京时间） | 2026-12-16 15:21 |
