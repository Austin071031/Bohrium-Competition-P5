# 最新文献发现与追踪

- 赛道：文献检索
- 挑战 ID：`challenge-1e85736f`
- 题目链接：https://play.bohrium.com/challenge/challenge-1e85736f

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | 文献检索/最新文献发现与追踪/v1.0.0-探针 | 137632 | 已出分 | 68 | 本地快照比对与去重，不加方向检查 |
| v1.1.0-水位链路 | 文献检索/最新文献发现与追踪/v1.1.0-水位链路 | 148318 | evaluation_error | evaluation_error | 水位状态 + `[start, end)` 窗口引擎 + 显式版本链 + 提醒合并抑制 + 幂等回放 |
| v1.2.0-窗口语义 | 文献检索/最新文献发现与追踪/v1.2.0-窗口语义 | 149193 | evaluation_error | evaluation_error | 以 v1.1.0 为底稿修六处：增量与投递分离、按来源取发表日期、关系边并链、撤稿通知回链、task.md 窗口、单次原子写四槽产物 |
| v1.3.0-复交加固 | 文献检索/最新文献发现与追踪/v1.3.0-复交加固 | 150085 | 已提交，待出分 | 待出分 | 机制冻结（判定逻辑与 v1.2.0 逐字节相同）+ 三处只读落点（window.coverage / novelty_basis / boundary.differences）+ 形态收敛为 7 文件单命令 |

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 1 |
| evaluation_error 次数 | 2（148318：`files: 16`；149193：`files: 7`；均为 `Standalone evaluation failed: JudgeUnavailable`、`state=failed`、`scoreIsFinal=false`，未形成分数） |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 1（150085，`scoringState.state=queued`；按会话指示不轮询等待，终态由后续会话单次 `status` 回填） |
| 最高终分 | 68 |
| 榜单分 | 68.0 |
| rank | 22 |
| 上一名差距 | 0.33（rank 21，GGB，2 次提交，68.33） |
| 下一名差距 | 1.0（rank 23，Mingjun Xu，1 次提交，67.0） |
| 查询时间（北京时间） | 2026-12-07 21:16（榜单行未改动；150085 出分后另行回填） |
