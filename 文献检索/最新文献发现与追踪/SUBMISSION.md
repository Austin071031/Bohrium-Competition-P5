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
| v1.3.0-复交加固 | 文献检索/最新文献发现与追踪/v1.3.0-复交加固 | 150085 | evaluation_error | evaluation_error | 机制冻结（判定逻辑与 v1.2.0 逐字节相同）+ 三处只读落点（window.coverage / novelty_basis / boundary.differences）+ 形态收敛为 7 文件单命令 |
| v1.4.0-证据闭环 | 文献检索/最新文献发现与追踪/v1.4.0-证据闭环 | 150324 | 已出分 | **68.6667** | 形态冻结为 7 文件单命令（对齐 137632 出分形态）+ 15 个评分分项逐项给运行期见证字段 + `/app/output/evidence/` 六件证据（manifest/window_ledger/identity_graph/changes/delivery_log/replay） |
| v1.5.0-源形对齐 | 文献检索/最新文献发现与追踪/v1.5.0-源形对齐 | 150550 | 已出分 | **70.3333** | 四种输入形态适配（Crossref / EuropePMC / publisher 响应 / 参考图+组织方导入状态）+ 导入状态语义与参考图用途边界 + 15 分项见证各配变异反例 + 平台形态演练与四条轴自验证（回归 PASS 247/247）；首轮 JudgeUnavailable，平台重跑后出分为本题最高终分 |

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 3（137632 68；150324 68.6667；150550 70.3333） |
| evaluation_error 次数 | 3（148318：`files: 16`；149193：`files: 7`；150085：`files: 7`；均为 `Standalone evaluation failed: JudgeUnavailable`、`state=failed`、`scoreIsFinal=false`，未形成分数） |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 0（平台 attempt 列表共 6 条，均已终态；150550 首轮记 evaluation_error，平台重跑后为 scored） |
| 最高终分 | 70.3333（150550，v1.5.0-源形对齐） |
| 榜单分 | 70.33 |
| rank | 18 |
| 上一名差距 | 0（rank 17，bohrbc7e92，1 次提交，70.33） |
| 下一名差距 | 1.33（rank 19，小猫钓鱼，6 次提交，69.0） |
| 查询时间（北京时间） | 2026-12-08 17:00 |
