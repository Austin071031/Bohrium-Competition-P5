# 深度研究

- 赛道：深度研究与文献综述
- 挑战 ID：`agent-f8fb8bda`
- 题目链接：https://play.bohrium.com/challenge/agent-f8fb8bda

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-证据回链 | 深度研究与文献综述/深度研究/v1.0.0-证据回链 | 153835 | evaluation_error | evaluation_error | 一条命令出六类要点产物；fail-closed 引文/定位闸门 + 来源要点扫描 + 逐来源通读；退级仍落盘 |
| v1.1.0-调用兜底 | 深度研究与文献综述/深度研究/v1.1.0-调用兜底 | 154733 | evaluation_error | evaluation_error | 只改调用兜底：`/skills/weekly-skill` → `/app/submission` → 脚本自身目录，找不到即退出 2；机制与产物字段冻结 |
| v1.2.0-字段与判读 | 深度研究与文献综述/深度研究/v1.2.0-字段与判读 | 待填 | 待出分 | 待出分 | 修三处：证据矩阵补比较字段与逐行纳排理由（并改为透传，不再丢 agent 字段）、线索词改词边界匹配（修 `cast` 命中 `forecast` 的立场污染）并删掉离题兜底证据、新增汇总判断 research_verdict 与 material_missing/undetermined/run_failure 三类分述 |

## 榜单

- 已出分次数（含 0 分）：0
- evaluation_error 次数：2
- 预检失败次数：0
- 缺包次数：0
- 被取代次数：0
- 待出分次数：0（本版尚未提交；v1.2.0 待提交后回填）
- 最高终分：无（本题尚无已出分记录）
- 榜单分：未上榜
- rank：未上榜
- 上一名差距：无
- 下一名差距：无
- 查询时间：2026-12-11 10:30:59（北京时间）
- 榜单接口：`GET https://play.bohrium.com/api/leaderboard?challenge_id=agent-f8fb8bda`（33 行，均为本题 `challengeId`；未找到 userId `a0516` / 显示名 `A0516`）
- 说明：两条 attempt 走同一路径失败，包本身均已入站（`copied: true`、`files: 20`、`harbor_errors: 0`），判分在 `Standalone evaluation failed: JudgeUnavailable` 处中止，均未形成分数；两份包的 `submission_sha256` 不同（153835=`386063fd…`，154733=`ade5079a…`）却给出同一失败签名。按既有处置规则停止，不再提交第三次，待人工确认该 challenge 的判分配置。
