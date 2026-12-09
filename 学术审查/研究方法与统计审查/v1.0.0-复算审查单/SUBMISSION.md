# 研究方法与统计审查：v1.0.0-复算审查单

- 挑战：`challenge-9e7302fd`
- 版本目录：`学术审查/研究方法与统计审查/v1.0.0-复算审查单`
- Attempt ID：150497
- 状态：已出分（`status=scored`，`resultsJson.harbor_status=scored`，`scoringState.scoreIsFinal=true`，`state=final`）
- 得分：0
- 出分时间：2026-12-08 15:34（北京时间；平台 `updatedAt=2026-12-08T07:34:56+00:00` 换算）
- 查询命令：`playground status --attempt-id 150497 --json`
- 查询时间：2026-12-09 11:48（北京时间）
- 方向：清点 → 抽统计事实 → 复算与缺项举证 → 判读 → 闸门 → 交付

## 好任务

真实问题不是意见写得短，而是三件事同时缺失：意见指不到第几句，作者无法逐条回复；
"没有报告"和"做错了"被混为一谈；复算没有留下输入与容差，第二个人无法复现。
统计报告里的 p 与 df、区间与 SE、人数守恒、表内加和、样本量公式本来就有确定答案，
缺的是把数算出来、把"未报告"证伪、并把定位与原文一起落成字段。

## 好作品

一条 `prepare → 抽事实 → 复算/举证 → 判读 → 闸门 → finalize` 的链。

- 输入 `/input/case.json`、`task.md` 与稿件；第一条命令是
  `python3 /skills/weekly-skill/scripts/prepare_case.py --input /input --work /app/work`。
  prepare 只做机械抽取，失败写 `degraded`，不抛栈。
- 模型只抄原文的数，缺 `df`/`n`/效应量留 `null`；`recompute.py` 跑 R1–R14 并记录
  输入与容差；`verify_absence.py` 按 A 表术语与设计类型举证缺项。
- 判读每批 8 条，每条写 finding 或 `checked_clean`；major 以上先做反证；
  `check_evidence.py --strict` 做逐字引文、定位、枚举、规则上界与计数对账闸门。
- `finalize_result.py` 合并批次、契约透传、写 `result.json` 与 `audit_report.md`，
  同一份数据重复运行逐字节相同。
- 适用有可解析正文或可退化到页级的实证稿件；不适用无正文的具体数值判断、联网核验
  DOI、学科专属事实裁决，以及综述、翻译、润色、代写结论或投稿决策。

## 好效果

- 每条 finding 带 `locator`、逐字 `quote`、`facet`、`category`、`rule_id`、
  `defect_class`、`state`、`severity`、`impact`、`basis`、`revision`、`recheck`。
- 数值结论带 `recompute`（R 编号与 reported/recomputed/delta/tolerance）；缺输入记
  `indeterminate` 并列出缺哪个字段，只能配 `insufficient + needs_review`。
- 缺项结论带 `absence.verified = true` 与 `hits = 0`；要素不适用于设计类型会被拒。
  `examples/minimal` 的陷阱验证：缺失值处理在方法节末段、不在统计方法小节，
  `scope: document` 的"未报告"主张被证伪。
- 没有问题的句子进 `checked_clean`；五面与六类各有一态；摘要、方法、结果、讨论
  各有点位。误报由逐字闸门、`indeterminate` 不判错、缺项检索、反证检查四道机制压住。
- `changes[]` 记每批判读量；`coverage.item_states` 与 `queue_total` 对账；
  `not_checked` 写 `budget`，不把 `partial` 改成 `success`。
- 平台生成基础 Agent 与技能 Agent 的对照；本包不写差值、百分比或名次。

## 覆盖表

| 维度 | 分值 | 评分点 | 平台据此看什么 | 必须落在 | 打包前核对 |
| --- | --- | --- | --- | --- | --- |
| 实际效果 | 40 | 任务完成度 15 | 五面是否逐一走过；每条意见是否齐位置、缺陷类、严重度、依据、建议；`task.md` 点名项是否逐条回答 | `findings[]` 的 `facet` P1–P5 + `locator`/`quote`/`defect_class`/`severity`/`basis`/`revision`；`requirements[]` 的 `addressed_by` 或 `not_applicable`；`coverage.facets` 五键 | 有 |
| 实际效果 | 40 | 结果正确性 15 | 节/表/图/句是否真实存在；p 与统计量/df、CI 与 SE/n、多重比较、样本量依据、变量与模型是否成立；严重度是否相称；是否把"未报告"写成"做错了" | 逐字引文闸门；`evidence.recompute[]` 的 reported/recomputed/tolerance；`rule_id` 回查 R/V/A 表；严重度组合闸门；`absence.verified` | 有 |
| 实际效果 | 40 | 结果完整性 5 | 五面与六类是否都处理；关键缺陷是否漏检 | `coverage.facets` 与 `coverage.categories` 各键非无理由 `not_checked`；分层队列；`limits` 列未做项 | 有 |
| 实际效果 | 40 | 结果可核验性 5 | 第三方能否按记录回查同一处、同一张表、同一组数并复算 | `locator` + `quote` + `recheck`（含命令）+ `evidence.recompute[]` 输入与容差 + absence 的 terms/span/hits | 有 |
| 使用增益 | 25 | 质量增益 15 | 同稿、同输入、同预算下召回、定位精度、误报控制的净变化 | 分层队列（五面各一条 + 四章节各一条 + 其余候选）；缺项举证与反证检查；复算把"疑似"变"已核" | 有 |
| 使用增益 | 25 | 效率增益 5 | 是否减少回查原文、补依据与返工 | 一条命令出队列与证据锚点；判读只读被引行段；每批落盘；`audit_report.md` 可直接逐条回复 | 有 |
| 使用增益 | 25 | 增益可验证性 5 | 是否留下同输入可复算记录 | `rule_id` 可回查 registry；recompute 记全输入、公式与容差；`changes[]` 记每批判读量；不写自评分/对照分 | 有 |
| 创新增益 | 15 | 新增能力 5 | 是否做出基础 Agent 不稳的能力 | R1–R14 确定性复算、缺项可证伪举证、变量—模型失配表，三者都落成字段 | 有 |
| 创新增益 | 15 | 方法改进 5 | 检查流程、判定规则、严重度分级是否有实质改进 | 五面 × 六类矩阵 + 四类缺陷 + 四态 + 严重度门 + 反证与合并规则，写进 `references/` 并带规则号 | 有 |
| 创新增益 | 15 | 创新证据 5 | 是否证明创新点的价值与边界 | `rule-registry.md` 每条写"能判/判不了/与人工审查相比省了哪一步"；`examples/minimal` 的判读；退化输入实测 | 有 |
| 可靠体验 | 10 | 调用与易用性 3 | 能否被正确触发；用户能否按说明独立跑完 | frontmatter 的 `description` 有触发条件与第一条命令；README quickstart 一条命令出 `result.json` | 有 |
| 可靠体验 | 10 | 运行稳定性 4 | 电子全文、扫描件、仅摘要、双栏、跨页表、中英混排、重复运行是否稳定 | 输入形态分支 + 文本层缺失页级定位 + 跨页表合并 + 三次重跑逐字节相同 | 有 |
| 可靠体验 | 10 | 异常处理 3 | 缺页、扫描失败、图表无法解析、统计输出缺失、语言混杂、材料不足的识别与处置 | `references/failure-modes.md` 25 条，每条对应 `status` 与 `limits` 写法 | 有 |
| 生态贡献 | 10 | 文档完整性 3 | 检查项、严重度、输出字段、依赖与限制是否齐全 | `SKILL.md` + `README.md` + `SUBMISSION.md` 分工不重复；`output-schema.md` 列枚举与必填 | 有 |
| 生态贡献 | 10 | 资源可复用性 4 | 清单、规则、题集、评分表与脚本能否被直接复用 | `references/` 九份 + `examples/minimal/EXAMPLE_OUTPUT.md` + `examples/CASE_TEMPLATE.md` + `scripts/selftest.py` | 有 |
| 生态贡献 | 10 | 分享推广价值 3 | 是否沉淀可分享的案例、缺陷类型库与实践经验 | 本文件的好任务/好作品/好效果；`audit-protocol.md` 的缺陷类型与误判反例 | 有 |

## 本地实测

| 项 | 实测 |
| --- | --- |
| 文件数 | 24（含本文件） |
| 扩展名 | 仅 `md`、`json`、`py` |
| 合计字节 | 204740（操作余量 ≤ 204800） |
| 单文件上限 | 无 > 500KB；最大约 28KB |
| 符号链接 | 无 |
| 编码 | 全部严格 UTF-8，无 NUL |
| 占位词 | 无命中 |
| 脚本编译 | `python3 -m py_compile scripts/*.py` 退出码 0 |
| selftest | `python3 scripts/selftest.py` 退出码 0 |
| 确定性 | 连续 3 次 finalize，`result.json` 与 `audit_report.md` 逐字节相同 |
| 退化输入 | 纯扫描 PDF `partial`、仅摘要 `partial`、双栏跨页表 `partial`（表块合并、无双栏串行）、中英混排 `partial`，四者均写出 `result.json` |
| 无稿件 | 写出 `status=failed` 的 `result.json`，退出码 0 |

不写自评分、不写与基础 Agent 的分数差；对照结果由平台在同一批案例上生成。

## 平台原文（attempt 150497）

<!-- platform-verbatim attempt=150497 -->
status: scored
execStatus: completed
outcome: failed
score: 0.0
resultsJson.harbor_status: scored
resultsJson.harbor_reward: 0.0
scoringState: scoreIsFinal=true, state=final, scoreMax=100.0
scoringDetails.summary: Received and graded in full. The grader did not find a complete, genuinely-derived solution — have your agent work the problem through and verify its result before resubmitting.
<!-- /platform-verbatim -->
