# 文献文档解析

- 赛道：文献阅读
- 挑战 ID：`product-arena-08-3027d350`
- 题目链接：https://play.bohrium.com/challenge/product-arena-08-3027d350

## 版本

| 版本 | 路径 | Attempt ID | 状态 | 得分 | 一句话方向 |
| --- | --- | --- | --- | --- | --- |
| v1.0.0-探针 | `文献阅读/文献文档解析/v1.0.0-探针` | 137432 | 已出分 | 50.6667 | 能跑通的最小探针骨架：按页提取 PDF 文本层并预填 result.json，不加方向检查 |
| pdf-column-order | `5th/文献阅读/3027d350__pdf-column-order/skill` | 175749 | 待出分 |  | 上游数据真实性：词框恢复双栏阅读顺序并隔离页眉页脚 |
| pdf-structure-layout | `5th/文献阅读/3027d350__pdf-structure-layout/skill` | 175751 | 待出分 |  | 下游渲染工程：章节、表格单元格与公式编号还原为 Markdown/HTML |
| pdf-parse-audit | `5th/文献阅读/3027d350__pdf-parse-audit/skill` | 175752 | 待出分 |  | 整合方向：双栏顺序 + 结构还原 + 原文词流核对 |

## 榜单

| 项 | 值 |
| --- | --- |
| 已出分次数（含 0 分） | 3 |
| evaluation_error 次数 | 3 |
| 预检失败次数 | 0 |
| 缺包次数 | 0 |
| 被取代次数 | 1 |
| 待出分次数 | 0 |
| 未归类次数 | 1（attempt 66141：status=scored、score=0、scoreIsFinal=true，但 resultsJson.harbor_status 缺失，不满足已出分四项条件；scoringDetails.source=missing_worker_submission，execLog 为空，未含缺包判据关键词） |
| 最高终分 | 50.6667 |
| 榜单分 | 50.67 |
| rank | 404 |
| 上一名差距 | 0（rank 403 · bohr6346ce · attempts 1） |
| 下一名差距 | 0（rank 405 · justwingdong · attempts 3） |
| 查询时间（北京时间） | 2026-12-03 11:03 |

说明：最高终分取自本账号在该题 13 次提交中已出分记录的最大 score（50.6667，attempt 137432），不取最新一次提交的分数；榜单分为单题榜接口 `GET /api/leaderboard?challenge_id=product-arena-08-3027d350` 返回行（userId `a0516`，name `A0516`）的 score，与最高终分在四舍五入后一致。全部 13 次提交中仅 attempt 137432 已绑定版本目录，其余 12 次见 `提交登记说明.md`。
