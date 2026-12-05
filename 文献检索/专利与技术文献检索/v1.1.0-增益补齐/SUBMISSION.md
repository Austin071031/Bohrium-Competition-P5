# v1.1.0-增益补齐

| 项 | 值 |
| --- | --- |
| 挑战 ID | challenge-ad3e9357 |
| Attempt ID | 141287 |
| 方向 | 使用增益 + 创新增益 |
| 父版本 | v1.0.0-探针（attempt 137577，终分 62.3333） |
| 新增内容 | 检索式分流（query expression + 候选 literature_class）、同族口径（family_scope / observed_links / priority_links）、法律状态分级（register_class / current_official_status）、权利要求定位（claims locator）、红标降级（degraded_capabilities / displayed_fields）、复核队列（review_queue / human_review_item_count）与方法边界（evidence_records.method.boundary） |
| EXAMPLE 著录 | US 4,683,195 A — Process for amplifying, detecting, and/or cloning nucleic acid sequences（Mullis / Cetus，公开著录，非平台隐藏案例） |
| 守成夹具退出码 | examples/minimal 父版本 0 / 本份 0；priority-shared 0；reprint-status 0；red-paywall 0；claim-header 0；missing-case 0；example-record 父版本 0 / 本份 0 |
| 领取 GitHub 附加分 | 否 |
| 状态 | 已出分 |
| 得分 | 64.3333 |
| 查询命令 | playground status --attempt-id 141287 --json |

## 说明

从父版本 `v1.0.0-探针` 整份复制，保留读入、号码规范化、主题打分、契约预填与退出码 0。新增 `scripts/gains.py`，由 `run.py` 在写 `result.json` 前调用；`gains.py` 抛错时 `run.py` 仍写父版本形状、`status` 保持 `partial`、退出码 0，并在 `status_notes` 记 `gains_failed`。frontmatter `name` 仍为 `patent-tech-literature-search`，一条命令仍为 `python3 /skills/weekly-skill/scripts/run.py`。

本份只补使用增益与创新增益；实际效果、可靠体验、生态贡献沿用父版本。

<!-- platform-verbatim attempt=141287 -->
评语（原文）：status --json 本次未返回评语字段（scorecard 只有 harbor_reward 0.64333333 / harbor_replay_executed 1）
execLog：null
<!-- /platform-verbatim attempt=141287 -->
