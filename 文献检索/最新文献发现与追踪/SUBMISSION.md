# 最新文献发现与追踪

- 赛道：文献检索
- 挑战 ID：`challenge-1e85736f`
- 题目链接：https://play.bohrium.com/challenge/challenge-1e85736f

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | 文献检索/最新文献发现与追踪/v1.0.0-探针 | 137632 | 已出分 | 68 | 本地快照比对与去重，不加方向检查 |
| v1.1.0-水位链路 | 文献检索/最新文献发现与追踪/v1.1.0-水位链路 | 148318 | evaluation_error | evaluation_error | 水位状态 + `[start, end)` 窗口引擎 + 显式版本链 + 提醒合并抑制 + 幂等回放 |
| v1.2.0-窗口语义 | 文献检索/最新文献发现与追踪/v1.2.0-窗口语义 | 149193 | submitted/queued（scoreIsFinal=false，待出分） | 未出分 | 以 v1.1.0 为底稿修六处：增量与投递分离、按来源取发表日期、关系边并链、撤稿通知回链、task.md 窗口、单次原子写四槽产物 |

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 1 |
| evaluation_error 次数 | 1（attempt 148318：`harbor_status=evaluation_error`，`Standalone evaluation failed: JudgeUnavailable`，`state=failed`，`scoreIsFinal=false`） |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 1（attempt 149193：`status=submitted`、`scoringState.state=queued`、`scoreIsFinal=false`，`harbor_status` 尚未产生） |
| 最高终分 | 68 |
| 榜单分 | 68.0 |
| rank | 22 |
| 上一名差距 | 0.33（rank 21，GGB，2 次提交，68.33） |
| 下一名差距 | 1.0（rank 23，Mingjun Xu，1 次提交，67.0） |
| 查询时间（北京时间） | 2026-12-07 09:03 |
