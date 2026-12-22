# 实验结果解释与异常分析

- 赛道：实验方案设计
- 挑战 ID：`challenge-8354c69a`
- 题目链接：https://play.bohrium.com/challenge/challenge-8354c69a

## 版本

| 版本 | 路径 | 一句话方向 |
| --- | --- | --- |
| v1.0.0-双方向套件 | `v1.0.0-双方向套件/` | 上游来源异常审计与下游渲染保真两个独立模块；组合根未提交 |
| v1.1.0-全源判读 | `v1.1.0-全源判读/` | 承接高分上游方向，增加全源剖面、覆盖对账、Iris 同划分配对和三案专用协议 |
| v1.1.1-判读闭环 | `v1.1.1-判读闭环/` | 修复配对条件、交付投影、不可判定无异常与 PDF 工作文本锚点 |

## 提交总表

| Attempt | 版本 | 状态 | 得分 |
| --- | --- | --- | --- |
| 174304 | `v1.0.0-双方向套件/modules/provenance-anomaly-audit` | scored；harbor_status=scored；scoreIsFinal=true；state=final | 70.3333 |
| 174305 | `v1.0.0-双方向套件/modules/render-fidelity-audit` | scored；harbor_status=scored；scoreIsFinal=true；state=final | 53.3333 |
| 175712 | `v1.1.0-全源判读` | scored；harbor_status=scored；scoreIsFinal=true；state=final | 76.3333 |
| 175829 | `v1.1.1-判读闭环` | scored；harbor_status=scored；scoreIsFinal=true；state=final | 79.0 |

方向映射依据两个独立构建目录的原始 `trace.jsonl`：方向 A 先完成 dry-run，方向 B 后完成 dry-run，与平台两个 attempt 的创建顺序一致；高分方向因此确认为上游来源异常审计。

## 榜单

| 指标 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 2 |
| evaluation_error 次数 | 0 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 0 |
| 待出分次数 | 0 |
| 最高终分 | 79.0（attempt 175829，v1.1.1-判读闭环） |
| 榜单分 | 79.0 |
| rank | 2 |
| 上一名差距 | 3.67（rank 1，张正明，score 82.67，attempts 10） |
| 下一名差距 | 1.0（rank 3，bohr5ba316，score 78.0，attempts 1） |
| 第三名分数 | 78.0（当前领先 1.0） |
| 前两名分数 | 82.67、79.0 |
| 查询时间（北京时间） | 2026-12-22 14:40:48 CST |

平台只返回总分，未获得分项分数；不能把 70.3333 精确归因到某个评分格。版本优化依据是题面评分维度、固定案例形态、两个方向实际总分差异和对上游代码的静态/合成运行审查。
