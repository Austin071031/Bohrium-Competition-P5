# v1.2.1-交付稳健

| 项 | 值 |
| --- | --- |
| 挑战 ID | challenge-ad3e9357 |
| Attempt ID | 未提交（本会话提交数已用尽于 v1.2.0） |
| 方向 | 交付稳健性修复，判定逻辑与 v1.2.0 相同 |
| 父版本 | v1.2.0-结论核验（attempt 144698，终分 0） |
| 修复内容 | 精确占位符值检查（不再把 FULFILLING 等语料词当占位符）；交付检查非致命化（记 status_notes，退出码恒 0）；未捕获异常兜底写诚实 partial；顶层 records 显式入契约（修复别名误映射）；text_full 不交付；recheck 新增 R8e |
| 守成夹具退出码 | F1–F8 全 0；新增 F9（语料含 FULFILLING）0；v1.2.0 在 F9 上退出 1（缺陷复现） |
| 本地断言 | tests/assert_fixtures.py（本机，不进包）64 项全过；每夹具 recheck 18/18；两跑一致；真实著录本机验证通过（不进包） |
| 领取 GitHub 附加分 | 否 |
| 状态 | 本地就绪，未提交 |
| 得分 | — |

## 说明

attempt 144698 终分 0 的失败分析见 `../v1.2.0-结论核验/SUBMISSION.md`。本版只修交付层，不改实体解析/号码/同族/状态/权项/结论判定；SKILL.md frontmatter `name` 仍为 `patent-tech-literature-search`，一条命令仍为 `python3 /skills/weekly-skill/scripts/run.py`。不发起 HTTP，不新增模型请求。
