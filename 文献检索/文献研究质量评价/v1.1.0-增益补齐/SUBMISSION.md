# v1.1.0-增益补齐

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `challenge-bace1c46` |
| Attempt ID | 141155 |
| 方向 | 使用增益与创新增益写进主产物 |
| 评分点 | 使用增益 25（质量增益 15、效率增益 5、增益可验证性 5）；创新增益 15（新增能力 5、方法改进 5、创新证据 5）。实际效果、可靠体验、生态贡献沿用 v1.0.0-探针。GitHub 公开链接附加分不领。 |
| 父版本 | v1.0.0-探针，attempt 137664，终分 66 |
| 本地检查（夹具运行前，py_compile 与 appraise 自检） | 0 |
| 本地检查（夹具运行后退出码） | 0 |
| 状态 | 预检失败（未进入沙箱评测，不扣次数） |
| 得分 | —（未评测，不计分） |
| 查询命令 | `playground status --attempt-id 141155 --json` |
| 查询时间（北京时间） | 2026-12-06 23:46 |
| 提交时间（北京时间） | 2026-12-04 14:28 |
| 包 sha256 | `77f934f92e4ffdf71f2041b5deedee8ca66fb2c43f4094f41bc28e096ab5b9ac` |
| 仓库 commit | `4581c11f3af2dff94671b4f00e60b59ba621bba5` |

<!-- platform-verbatim attempt=141155 -->
变更说明（changelog）：【未进入沙箱评测 · 格式不匹配（不扣次数）】提交格式不匹配（预检未通过）：outputs/scripts/__pycache__/appraise.cpython-312.pyc 属于不支持的文件类型（unsupported Skill resource: appraise.cpython-312.pyc）。本次未走完完整评测，不扣除您的提交次数，请修正格式后重新提交。
execLog：同上
status: pending_review
scoringState.state: failed
scoringState.scoreIsFinal: false
score: 0
countsTowardQuota: false
<!-- /platform-verbatim attempt=141155 -->

预检失败，未进入沙箱评测，不计入出分次数，也不按 0 分计。提交当时的排队快照已由上方权威记录替换。

2026-12-05 11:06（北京时间）复查：平台判定预检失败，未进入沙箱评测，不扣提交次数。原因是包内 `outputs/scripts/__pycache__/` 下的 `.pyc` 属不支持的文件类型（unsupported Skill resource）。该次提交无终分，不得分。2026-12-05 17:11 再次核对，结论不变；本题最高终分已由 v1.2.0-判断落地（attempt 144575）的 75.3333 接替，此前为 v1.0.0-探针 的 66。

父版本在真实材料上的 `证据记录` 没有 `appraisal`。这一版的判断依据是主产物字段，平台没有分项分，下表的「落地」都是推断。

| 格子 | 判断 | 主产物 |
| --- | --- | --- |
| 质量增益：同文献同量表下，维度覆盖和判断准确度高于泛化摘要 | 本版落地 | `证据记录.appraisal[].rows` 覆盖四类维度；等级只来自 `file:line` 引文，摘要不能给出支持、未见迹象或明确存在 |
| 效率增益：人工复核条目下降 | 本版落地 | `review_queue` 只留没有引文、可能存在或不可评价的条目；`human_review_item_count` 写在 `检索结果.quality_by_doc` |
| 增益可验证性：同量表对照能复核 | 本版落地 | 每条有 `rule_id`、`quote`、`threshold`；`overall.from_items` 可按 `overall.threshold` 重算总等级 |
| 新增能力：量表驱动、证据锚定、分级可解释、缺证据可弃权 | 本版落地 | `证据记录.scale.name` 为 `local-study-quality-v1`；无引文的条目是证据不足或不可评价 |
| 方法改进：量表映射、证据优先顺序、分级阈值、弃权规则 | 本版落地 | 方法/结果优先于摘要；总等级阈值写在 `overall.threshold`；「未报告」不升成「明确存在」 |
| 创新证据：相对通用摘要、公开报告清单、编辑初筛的边界 | 本版落地 | `证据记录.scale.boundary` 写明不替代同行评审、完整 CONSORT/PRISMA、RoB 2 和临床决策 |

## 本地核对

示例夹具 `examples/minimal/`（合成，不是官方案例）。父版本与这一版退出码都是 0，`case_id` 仍是 `example-min-quality`，`paper.md` 仍 `kept=true`。父版本没有 `appraisal`。这一版 `study_type=crossover`，`blinding=明确存在`（`paper.md` 方法段 open-label），`overall.level=高风险`，`washout` 为证据不足而不是明确存在。

仅摘要夹具（本机，不进包）：退出码 0。双盲只出现在摘要，`blinding=证据不足`，`overall.level=证据不足`，`exceptions.abstract_only=true`。

缺 `case.json`：退出码 0，`status=refused`，结果文件仍写出。

真实材料（本机，不进包，不进仓库）：Farjo R 等，*Efficient non-viral ocular gene transfer with compacted DNA nanoparticles*，PLoS One，2006-12-20，DOI `10.1371/journal.pone.0000038`，PMID 17183666，PMC1762345。全文来自 NCBI BioC（PMC1762345）。父版本退出码 0，无 `appraisal`。这一版退出码 0，`study_type=unclear`，`overall.level=证据不足`，`sample_size=已报告`，定位在抽取文本的小鼠样本量句，`human_review_item_count=7`。这次运行不是平台分数。

解决的科研问题：同一篇文献的设计、偏倚和报告完整性没有可回原文的评价表。

怎么运行：`python3 /skills/weekly-skill/scripts/run.py`

输入：`/input/case.json`、`task.md` 和本地全文。

输出：`/app/output/result.json` 里的评价表、总等级和复核队列。

相对上一版少做的一步：不用再从摘要里自己划维度和等级，只打开 `review_queue`。

## 出分卡

- 包：`outputs/SKILL.md` 在根上且只有一条；无 `results/`；无 `GITHUB_URL.txt`
- 轨迹：本次会话的 conversation-record JSONL
- model：`grok-4.7`
- harness：`cursor-agent`
- 邮箱：`austin0710@163.com`
