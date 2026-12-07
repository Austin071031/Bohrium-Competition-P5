# 多数据库联合检索

- 赛道：文献检索
- 挑战 ID：`challenge-5c918ff0`
- 题目链接：https://play.bohrium.com/challenge/challenge-5c918ff0

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | 文献检索/多数据库联合检索/v1.0.0-探针 | 137450 | 已出分 | 67.6667 | 能跑通的最小探针骨架：从本地多库响应按精确 DOI 归并并预填 result.json，不加方向检查 |
| v1.1.0-归并溯源 | 文献检索/多数据库联合检索/v1.1.0-归并溯源 | 148315 | evaluation_error | evaluation_error | 字段映射表 + 可解释去重与仲裁 + 冲突消解 + 覆盖分析 + 全链路溯源 + 失败降级 + 方法边界；父版本 v1.0.0-探针 |
| v1.2.0-归并复交 | 文献检索/多数据库联合检索/v1.2.0-归并复交 | 149102 | evaluation_error | evaluation_error | 机制与机制底稿 v1.1.0-归并溯源逐字节相同，只重写 CHANGELOG 并更新版本与提交信息；148315、149102 两次均为平台侧 JudgeUnavailable，未形成分数；归因父版本 v1.0.0-探针 |
| v1.3.0-合规打包 | 文献检索/多数据库联合检索/v1.3.0-合规打包 | 150002 | 已提交，待出分 | — | 引擎（run.py/merge.py/field_map.json/examples）与 v1.2.0 逐字节相同；只把提交包改为 CLI `--outputs` 路径，补齐 arm_manifest.json 与 traces/trace.jsonl（前两次 JudgeUnavailable 的根因），9 条打包闸门全过；SKILL.md/README 补失败处置与映射表复用；归因父版本 v1.0.0-探针 |

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 1 |
| evaluation_error 次数 | 2 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 1（attempt 150002） |
| 最高终分 | 67.6667 |
| 榜单分 | 67.67 |
| rank | 23 |
| 上一名差距 | 1.0（上一名 rank 22，justwingdong，1 次提交） |
| 下一名差距 | 67.67（下一名 rank 24，陈勇润，8 次提交） |
| 查询时间（北京时间） | 2026-12-07 21:33 |
