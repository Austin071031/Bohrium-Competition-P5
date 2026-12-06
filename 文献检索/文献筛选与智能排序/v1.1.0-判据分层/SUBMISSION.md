# v1.1.0-判据分层

| 项 | 内容 |
| --- | --- |
| 挑战 ID | challenge-2dd1f64c |
| Attempt ID | 145751 |
| 方向 | 三值判据网格 + 结构化画像 + 硬闸门分层 + 稳定性审计 |
| 父版本 | v1.0.0-探针（attempt 137548，60 分） |
| 本次改动的评分格 | 结果正确性；质量增益；效率增益；增益可验证性；新增能力/方法改进/创新证据 |
| 8 个夹具退出码 | F1–F8 全部 0 |
| 包自检（selftest） | PASS 8/8，两跑字节一致，引文失败 0 |
| run.py 退出码（3 个合成骨架） | 全部 0（≤0.2s/案例） |
| 状态 | 已出分 |
| 得分 | 64.6667 |
| 查询命令 | playground status --attempt-id 145751 --json |

一句话方向：把标量关键词排序换成三值判据网格，每个评分点都落到可由代码算出、
可用夹具证伪的字段（判据编号、引文、分层、k、平局、复核队列、稳定性、对照计数）。

<!-- platform-verbatim attempt=145751 -->
评语（原文）：Received and graded in full. Solid — refine for a more complete and rigorous solution.
execLog：null
<!-- /platform-verbatim attempt=145751 -->
