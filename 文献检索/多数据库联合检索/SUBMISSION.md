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
| v1.3.0-合规打包 | 文献检索/多数据库联合检索/v1.3.0-合规打包 | 150002 | 已出分 | 73.3333 | 引擎（run.py/merge.py/field_map.json/examples）与 v1.2.0 逐字节相同；只把提交包改为 CLI `--outputs` 路径，补齐 arm_manifest.json 与 traces/trace.jsonl（前两次 JudgeUnavailable 的根因），9 条打包闸门全过；SKILL.md/README 补失败处置与映射表复用；归因父版本 v1.0.0-探针 |
| v1.4.0-编排筛选 | 文献检索/多数据库联合检索/v1.4.0-编排筛选 | 150301 | evaluation_error | evaluation_error | 在已出分的 v1.3.0 产物上只新增六个只读模块（本份未获评测，平台侧 JudgeUnavailable）：query_plan 查询编排 / screening+ranking 筛选与可复算排序 / coverage.estimate 覆盖率估计 / raw_excerpt 原文片段 / reproducibility 可复现清单 / record_flags 撤稿更正标记；既有键逐字节冻结（回归闸门 4 组夹具相等），11 条打包闸门全过；基底 v1.3.0-合规打包＝73.3333 |

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 2 |
| evaluation_error 次数 | 3 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 0 |
| 最高终分 | 73.3333 |
| 榜单分 | 73.33 |
| rank | 15 |
| 上一名差距 | 0.0（上一名 rank 14，fc，5 次提交，同为 73.33） |
| 下一名差距 | 0.33（下一名 rank 16，PPG，1 次提交，73.0） |
| 查询时间（北京时间） | 2026-12-10 16:27 |
