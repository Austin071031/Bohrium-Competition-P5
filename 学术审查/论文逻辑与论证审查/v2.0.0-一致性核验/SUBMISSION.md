# 论文逻辑与论证审查：v2.0.0-一致性核验

- 挑战：`challenge-16d4414d`
- 赛道：学术审查
- 版本目录：`学术审查/论文逻辑与论证审查/v2.0.0-一致性核验`
- 父版：`v1.0.0-论证链`（attempt 150538，73.33 / 100，已出分）
- Attempt ID：151509
- 状态：已出分（scored / final）
- 得分：50.3333 / 100
- 查询命令：`playground status --attempt-id 151509 --json`；查询时间 2026-12-12 18:19（北京时间）
- 提交时间：2026-12-09 10:31（北京时间，平台 `created_at` 2026-12-09T02:31:02Z）；bundle sha256 `dfb7664a…`，513364 字节；quota limit=5 used=2 refused=false
- 平台字段：status=scored，resultsJson.harbor_status=scored，scoringState.scoreIsFinal=true，scoringState.state=final；execLog 为空（无预检失败/缺包/被取代记录）；outcome=partial
- 结果：低于父版 73.33（-23.0）。本题最高终分仍为 v1.0.0-论证链 的 73.33；本版按事实记录，原样保留

<!-- platform-verbatim attempt=151509 -->
scoringDetails.summary: "Received and graded in full. Partial credit — push your agent for a more complete, genuinely-derived solution."
score: 50.3333 (displayScore 50.3333, harbor_score 50.333333)
outcome: partial
execLog: null
zeroReason: null
<!-- platform-verbatim-end -->
- 方向：prepare（含确定性主张—证据对齐/跨节一致性扫描）→ 立场/证据/章节判读 → fail-closed 闸门 → finalize

## 好任务

论文评审里最高频、也最费时的核查，不是错别字，而是“读起来通顺，但论证不成立”：摘要说“证明”，结果只到“提示”；引言承诺检验剂量效应，结果没有剂量分组；横断面设计用“驱动”写因果；方法写 120 人，结果写 128 人；引用标记在，但被引文献并不支持这句话。

这些判断要进入真实评审流程，必须能回到某一句话。只给章节名，作者无法逐条回复；只给“建议加强论证”，作者仍需自己重写；把明确标注的假设、有意设置的对照、带引用的转述报成作者自相矛盾，会让整份报告失去可信度。本作品把“可回查”做成硬约束：定位、逐字原文、立场、规则号四样同时在場，缺一项就过不了闸门。

## 好作品

一条链，四个动作：

1. `prepare_case.py` 只做机械抽取：清掉上一次中间产物，解析 PDF/MD/TXT，建行号与页码映射，切句并标注六种立场、强度词梯、因果动词、引用与数字；抽承诺、跨节锚点、六类检查项；并跑一次确定性**主张—证据对齐与跨节一致性扫描**（设计标签与因果可用性、每条作者主张的支撑类型、无支撑强主张、摘要—正文方向冲突、同签名跨节数值冲突），写 `consistency_scan.json`；按“对齐候选 → 要求 → 六类 → 四组链接 → 五节 → 强主张 → 数字”分层建队，第一档上限 40 条，每批 8 条。
2. 模型按队列读被引行段，每条写 finding 或 `checked_clean`；先判立场，再判问题类型，最后按三判据定严重度；`major` 以上先做反证搜索，`contradiction` 必须双 `author_claim` 锚点。
3. `check_evidence.py --strict` 是 fail-closed 闸门：八字段、逐字引文、定位边界、立场防线、严重度三问、建议三式、枚举组合、规则表、`case_id`、批次计数，任一不过退出码 1。
4. `finalize_result.py` 合并批次、契约透传、按固定顺序写 `result.json` 与 `review_report.md`；同一工作目录重复运行逐字节相同。

输入：`/input/case.json`、`/input/task.md`、稿件。输出：`/app/output/result.json`（主文件）与 `review_report.md`（同一数据的渲染）。适用有可解析正文的实证论文、综述性论证与报告型材料；不适用语言润色、查重、参考文献格式、原始数据复算与投稿决策。

## 好效果

本包实际交付的是可核对的结构，不是自述分数：

- 示例夹具上，`prepare` 切出 27 条主张，第一档 40 条，六类与四组跨节对照均有入队项；扫描判定设计为 `cross_sectional`、无时序，并把 32/40/8 三个百分值归入同一签名；三个误报陷阱分别被标为 `control_design`、`hypothesis`、`cited_view`，最终 `findings` 中没有以陷阱句为锚的 `contradiction`。
- 独立未见案例（两中心横断面护士调查）上的本地 A/B：技能侧金标准缺陷召回 7/7、误报 0、误报陷阱命中 0、形式分 1.00；基础 Agent 侧召回 2/7、误报 1、把作者的局限误写成矛盾、形式分 0.40。两处跨节数值冲突（样本量 210/214、血压 12/4 mmHg）由确定性扫描给出候选，避免漏检。
- 三条示例 finding 均带定位、逐字原文、立场、规则号、三问严重度、可执行修改与复核路径；`review_report.md` 的逐条表行数等于 `findings` 条数。
- 反证检查、逐字闸门、立场防线、同口径检查和截断诚实闸门都在 `selftest.py` 中有正例与负例；伪引文、章节名定位、假设侧矛盾、空泛建议、反证锚点越界、`changes` 对账不一致都会被拒绝。
- `selftest.py` 退出码 0；三次 `finalize` 的 `result.json` 与 `review_report.md` 逐字节相同；无稿件写出 `status=failed`，截断变体写出 `status=partial` 且不含“全文”式表述。
- 四种退化输入（纯扫描 PDF、仅摘要、无讨论节、无 `output_contract`）都写出可 `json.load` 的 `result.json`，不崩。

平台在同一批固定案例上生成基础 Agent 与技能 Agent 的对照；本包不写差值、百分比、名次或自评分。

## 覆盖表

下表 1–16 行对应题面五个评分维度的 16 个评分点，17–20 行是提交包门槛、确定性、退化输入与额外 5 分的单独记录。每行的“落在”都指向实际字段或文件；“打包前核对”逐行为“有”。

| 维度 | 分值 | 评分点 | 平台据此看什么 | 必须落在 | 打包前核对 |
| --- | --- | --- | --- | --- | --- |
| 实际效果 | 40 | 任务完成度 15 | 是否真的完成一轮可交付审查：带位置、类型、严重度、建议的问题清单，覆盖论点、证据、推理链、章节衔接；是否逐条回答 `task.md` 点名的检查项 | `findings[]` 八字段齐全；`requirements[]` 覆盖 `task.md` 与 `case.json` 的审查面，逐条有 `addressed_by` 或 `not_checked` 理由 | 有 |
| 实际效果 | 40 | 结果正确性 15 | 报出的问题是否真实成立；摘录是否与原文一致；有没有把有意对照、标注假设、转述观点误判为缺陷 | 每条 `quote` 过逐字闸门；每条 finding 带 `stance` 立场标注；矛盾类 finding 两侧立场必须都是 `author_claim`（MIS 防线）；`counter_evidence_checked` 反证检查 | 有 |
| 实际效果 | 40 | 结果完整性 5 | 六类检查项（事实核验、引用支持、方法设计、统计报告、论证链、学术规范）与跨章节主张—证据对应关系是否都被处理 | `coverage.categories` 六类各一态；`coverage.linkage` 记承诺—交付、摘要—正文、图表—正文、跨节数字四组对照 | 有 |
| 实际效果 | 40 | 结果可核验性 5 | 定位粒度、原文摘录、判断依据能否被独立复核 | 每条含 `locator`（行/页/表级）、`quote`（逐字）、`basis`、`severity_basis`、`recheck` | 有 |
| 使用增益 | 25 | 质量增益 15 | 相同论文与版本下，加载后是否稳定多发现真实问题、少报不成立条目 | `prepare` 分层入队保召回（六类各一条 + 摘要/引言/方法/结果/讨论各一条 + 全部强主张句与跨节锚点）；逐字闸门、立场防线、反证检查压误报 | 有 |
| 使用增益 | 25 | 效率增益 5 | 是否减少人工通读、逐句定位和重写建议 | 一条命令产出审查地图（主张清单、承诺表、锚点表、队列）；判读只读被引行段；建议直接给替换写法；每批落盘、随时可交付 | 有 |
| 使用增益 | 25 | 增益可验证性 5 | 是否通过公平对照证明质量或效率改善 | 每条 `rule_id` 可回查规则表；`coverage` 与 `checked_clean` 记全量与未做项；`changes` 逐批留痕；不写自评分、不写对照分 | 有 |
| 创新增益 | 15 | 新增能力 5 | 是否形成基础 Agent 不稳的能力：主张—证据逐条对齐、跨章节一致性检查、可解释严重度分级 | **确定性扫描**：`consistency_scan.json` 给出设计标签、每条作者主张的支撑类型（`cited`/`number`/`none`）、无支撑强主张、摘要—正文方向冲突、同签名跨节数值冲突；`evidence.claim_alignment` 与 `coverage.claim_alignment` 承接；`linkage` 四组跨节对照落成字段；严重度三判据写成 `severity_basis` 而非叙述 | 有 |
| 创新增益 | 15 | 方法改进 5 | 主张抽取、证据比对、跨段核查与严重度判据是否带来实质改进 | 立场六态分类 + 推理链七型 + 承诺—交付矩阵 + 三判据严重度 + **设计/时序守卫与受信数量签名**，写进 `references/` 并带规则号；扫描只出候选、判定仍由模型做 | 有 |
| 创新增益 | 15 | 创新证据 5 | 是否证明新增方法相对已有方案的边界和价值 | `rule-registry.md` 每条规则写“能判什么、判不了什么、比人工审查省哪一步”；`references/consistency-scan.md` 写清扫描的受信签名与设计守卫边界；`examples/minimal` 含三个误报陷阱的判读示例；本地 A/B 用未见案例对比基础 Agent 侧；不写“比基础 Agent 高多少” | 有 |
| 可靠体验 | 10 | 调用与易用性 3 | Agent 能否正确触发，用户能否按说明独立跑完一次 | frontmatter 的 `description` 写清触发条件与第一条命令；README 有 quickstart | 有 |
| 可靠体验 | 10 | 运行稳定性 4 | 不同学科、不同长度论文、重复运行下是否持续可用 | 判据不依赖学科词表；`prepare` 的长度分支与截断检测；三次重跑 `result.json` 逐字节相同 | 有 |
| 可靠体验 | 10 | 异常处理 3 | 解析失败、扫描版无文本、超长截断、引用无法获取、章节缺失的识别与处置 | `references/failure-modes.md` 至少 10 条，每条对应 `status` 与 `limits` 写法；截断时禁止声称全文审查 | 有 |
| 生态贡献 | 10 | 文档完整性 3 | 输入要求、输出字段、严重度标准、配置、示例、适用范围、限制、维护信息 | `SKILL.md` + `README.md` + `SUBMISSION.md` 三份分工不重复 | 有 |
| 生态贡献 | 10 | 资源可复用性 4 | 题集、审查清单、标注模板、报告模板、脚本能否被他人直接复用复跑 | `references/rule-registry.md`、`claim-taxonomy.md`、`examples/minimal`、`CASE_TEMPLATE.md`、`scripts/selftest.py` | 有 |
| 生态贡献 | 10 | 分享推广价值 3 | 是否沉淀可分享的审查案例、清单、经验与真实价值 | `SUBMISSION.md` 的好任务/好作品/好效果三块，只写可核对的事实 | 有 |
| 提交包 | 门槛 | 文本与体积约束 | 文件数、扩展名、单文件与合计字节、符号链接、编码 | 本文件“本地实测”一节的命令与数值；`CHANGELOG.md` 记版本范围 | 有 |
| 运行基线 | 门槛 | 确定性 | 同一数据重复 finalize 是否逐字节相同 | `scripts/selftest.py` 的三次重跑断言；`finalize_result.py` 固定排序 | 有 |
| 异常处置 | 门槛 | 退化输入可交付 | 扫描件、仅摘要、缺节、无契约是否仍写出 `result.json` | `references/failure-modes.md` + `scripts/selftest.py` 的 `degraded_cases()` | 有 |
| 附加分 | 5（不计入 100） | GitHub 公开作品链接 | 评审未登录能否打开并找到本作品 | 本期不领取：期次仓库私有，包内不放 `GITHUB_URL.txt`；本行只记录取舍 | 有（不领取） |

## 本地实测

下列数值在打包前由命令实测；命令与退出码一并保留，便于复核。

| 项 | 实测 |
| --- | --- |
| 文件数 | 22（含本文件） |
| 扩展名 | 仅 `md`、`json`、`py` |
| 单文件上限 | 无超过 500KB；最大文件 52673 字节（`scripts/prepare_case.py`） |
| 合计字节 | 199196 字节（对本目录全部文件求和） |
| 符号链接 | 无 |
| 编码 | 全部严格 UTF-8，无 NUL |
| `SKILL.md` | 根目录恰好一份；frontmatter `name: logic-argument-audit`，`description` 含触发条件、第一条命令、输出 |
| 占位词 | 无占位模板词命中；包自检的 grep 无输出 |
| 脚本编译 | `python3 -m py_compile scripts/*.py` 退出码 0 |
| selftest | `python3 scripts/selftest.py` 退出码 0 |
| 确定性 | 三次 finalize，`result.json` 与 `review_report.md` 逐字节相同 |
| 无稿件 | 写出 `status=failed` 的 `result.json`，退出码 0 |
| 截断变体 | `status=partial`，`coverage.text_completeness.truncated=true`，`not_checked` 含 `reason: truncated`，无“全文”式表述 |
| 退化输入 | 纯扫描 PDF `failed`、仅摘要 `partial`、无讨论节 `partial`、无 `output_contract` `partial`，四者均写出 `result.json` |

不写自评分、不写与基础 Agent 的分数差；对照结果由平台在同一批案例上生成。
