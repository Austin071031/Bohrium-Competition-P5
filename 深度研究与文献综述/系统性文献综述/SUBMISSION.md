# 系统性文献综述

- 赛道：深度研究与文献综述
- 挑战 ID：`challenge-51977f9b`
- 题目链接：https://play.bohrium.com/challenge/challenge-51977f9b

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-综述流程 | 深度研究与文献综述/系统性文献综述/v1.0.0-综述流程 | 162002 | scored / final | **59** | 综述流程：一条命令出检索式/两轮筛选/质量评价/证据回链/冲突/空白/不确定性，fail-closed 引文+定位闸门；真实 9 篇本地 A/B 题面五维考察内容行为召回 1.00 vs 基础 0.23、字段覆盖 1.00 vs 0.46、precision 1.0、引文/定位真实性 1.0、材料级发现 0.833 持平；23 文件 268KB、selftest PASS 65/65、纯管线 `status=success` 六方面 6/6 |
| v2.0.0-证据审计 | 深度研究与文献综述/系统性文献综述/v2.0.0-证据审计 | 163339 | scored / final | **64.3333** | 与 v1 错位：不写综述，审计已有综述。四轮审计（论断回链六判定 / 纳入集复算 / PRISMA 恒等式 / 纳排条款可判定），零共享文件；合成示例六判定各命中一次，真实 9 篇 PDF 24 条论断 24/24 supported、注入 5 处缺陷全部抓出且其余 19 条不变，selftest 28/28 |

## 提交记录

- 提交时间：北京时间 2026-12-14 17:49
- 通道：`playground submit --challenge-id challenge-51977f9b --bundle playground-arm-v1.0.0.zip --raw-messages native_trace.jsonl`
- bundle sha256：`2e5b194188aed6e13349b3b7e9a99243358d6c566039feb92916736ae1928d94`（36 文件，36 entries）
- 账号：`austin0710@163.com`（用户 `a0516`）
- 返回：`status=submitted`、`state=queued`、`score=0` 为排队占位、`countsTowardQuota=false`、`contest_upload_quota.used=1`
- 本包未放 `GITHUB_URL.txt`：仓库保持私有，不领「公开作品链接」5 分

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 2 |
| evaluation_error 次数 | 0 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 0 |
| 最高终分 | 64.3333 |
| 榜单分 | 64.33 |
| rank | 28 |
| 上一名 | rank 27，bohr7aa217（userId 4801345，attempts 1，score 64.33），差距 0 |
| 下一名 | rank 29，HW（userId 4729242，attempts 7，score 63.67），差距 0.66 |
| 查询时间 | 2026-12-16 16:09（北京时间） |

- 榜单接口：`GET https://play.bohrium.com/api/leaderboard?challenge_id=challenge-51977f9b`（38 行，均本题 `challengeId`；本账号 userId `a0516` / 显示名 `A0516` 在 rank 28，score 64.33，attempts 2）。
- 最高终分与榜单分不一致：仓库最高终分为 64.3333（attempt 163339），榜单分为 64.33，两个数字都写；名次与前后差距以榜单接口为准。上一名与自己榜单分同为 64.33，差距 0。
- 状态字段无 `github_reason: not_found`；仓库保持私有，本包未放 `GITHUB_URL.txt`，未领「公开作品链接」5 分；不改仓库可见性，也不据此重交。

## 提交说明

- 本会话只做成绩回写，未调用 `playground submit`、未上传包。
- 平台上本题共有 attempt `162002`、`163339` 两条，分别登记在 `v1.0.0-综述流程/SUBMISSION.md` 与 `v2.0.0-证据审计/SUBMISSION.md`，无未登记 attempt，故未建 `提交登记说明.md`。
