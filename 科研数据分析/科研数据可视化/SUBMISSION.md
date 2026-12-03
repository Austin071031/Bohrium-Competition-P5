# 科研数据可视化

- 赛道：科研数据分析
- 挑战 ID：`challenge-9562cc8d`
- 题目链接：https://play.bohrium.com/challenge/challenge-9562cc8d

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | 科研数据分析/科研数据可视化/v1.0.0-探针 | 139268 | 待出分 |  | 五段式出图骨架：材料分类→有界机械准备→按数据结构选图并色盲安全编码→图上元素与源表重算核验→契约全字段预填（不加方向检查） |

## 出分回填记录

本题在建立本目录前没有任何已登记的 attempt（题级表原为空），因此按开荒规则只交 1 个探针包（attempt 139268，bundle 66277 字节，sha256 9b2871dd20cc446b87fbbf0913ec15edf2ece26db407402e00a6594af5dcb0bc，配额 used 1/5）。

回填查询记录：`playground status --attempt-id 139268 --json` 返回外层 `status=submitted`、`scoringState.state=queued`、`scoreIsFinal=false`；`resultsJson` 中尚无 `harbor_status`/`non_scored_subtype`，`execLog` 为空，`workerReceivedAt` 为空。外层 `score=0` 是排队占位值，不是成绩，故状态记为待出分，不写成 0 分。守到出分为否，本会话到此停止，不轮询、不删除重排。评语、zeroReason 与 execLog 原文待出分后写入 `<!-- platform-verbatim attempt=139268 -->` 标记对之间。
