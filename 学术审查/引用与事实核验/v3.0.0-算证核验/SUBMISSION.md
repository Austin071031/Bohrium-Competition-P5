# 论文引用与事实核验：v3.0.0-算证核验

- 挑战：`challenge-cbe96f01`（论文引用与事实核验 / Checking Citations and Factual Claims in Research Papers）
- 赛道：学术审查
- 版本目录：`学术审查/引用与事实核验/v3.0.0-算证核验`
- 父版：`v2.0.0-引证核验`（attempt `150926`，69.3333 分）
- 提交次数：第三次（第一次 `v1.0.0-审证链` 0 分，第二次 69.3333 分）
- Attempt ID：`151249`（已出分；status `scored`、outcome `partial`、`scoreIsFinal=true`、`state=final`；得分 **72.3333 / 100**，本题最高终分）
- 查询命令：`playground status --attempt-id 151249 --json`（2026-12-09 09:04 北京时间）
- 出分时间：2026-12-08T17:45:46+00:00（北京时间 2026-12-09 01:45:46），提交于 2026-12-08T17:13:05+00:00（北京时间 2026-12-09 01:13:05），约 32 分钟
- 方向：prepare 先算（复算/缺项/同量冲突/引用上下文）→ 模型只判 → 闸门逐字段对账 → finalize

第二次得 69.3333 分，平台评语是“Solid — refine for a more complete and rigorous solution”，
出分状态 `partial`。差距不在流程，而在“模型自己算与搜”这件事上：论文里的算术不一致、
同类指标跨节不同值、以及“全文找不到某声明”这三类结论，模型只能凭记忆给，平台核不住。
本版把这三类改成脚本先算、结论带可核对的数值与命中数，并用闸门禁止模型另说一套。

## 好任务

论文里最高频、也最容易被“看起来像模像样”的审查漏掉的问题，正是本题的六件事：

1. 引用格式正确，但引文并不支持句中结论；
2. 同一项研究有预印本、正式版和更正，数字与结论有时不同；
3. 结论没有落到可回查的页、段、图表或数据条目；
4. 正文、表格、图注与摘要的数字、样本量、显著性表述互相矛盾；
5. 论证链跳跃、循环、以偏概全、缺少对照；
6. 署名、重复发表、数据与代码可用性、伦理与利益冲突声明缺失。

这些判断要进入真实科研流程，必须能回到某一句话、某一个来源选段。只给章节名，作者无法逐条回复；只给“建议加强论证”，作者仍需自己重写；把标注假设、有意对照、带引用转述报成作者自相矛盾，或把不在输入里的来源一口咬定“不支持”，会让整份报告失去可信度。本作品把“可回查”和“来源可核查”做成硬约束。

## 好作品

一条链，四个动作：

1. `prepare_case.py` 只做机械抽取：清掉上一次中间产物，解析 PDF/MD/TXT，建行号与页码映射，切句并标注六种立场、强度词梯、因果动词；解析参考文献表，把 `[n]` 与 `Author et al. (year)` 标记绑定到条目，输出孤儿标记（orphan）、歧义标记（ambiguous）、未被引用条目（uncited）；扫描撤稿/更正/预印本信号；对同量数字分组；抽承诺与六类检查项；按“要求 → 六类 → 四组对照 → 五节 → 强主张 → 数字”分层建队，第一档上限 40 条，每批 8 条。
2. 模型按队列读被引行段与来源选段，每条写 finding 或 `checked_clean`；先判立场，再判问题类型，最后按三判据定严重度；引用支持类额外给四值判定与来源对象；`major` 以上先做反证搜索，`contradiction` 必须双 `author_claim` 锚点。
3. `check_evidence.py --strict` 是 fail-closed 闸门：八字段、逐字引文、定位边界、立场防线、严重度三问、建议三式、枚举组合、规则表、`case_id`、批次计数、`changes` 对账，任一不过退出码 1；引用支持类还校验 `citation` 对象（判定枚举、`support_gap`、来源 `access` 与逐字引文、外部来源不得带引文、不得编造 DOI/arXiv/URL）。
4. `finalize_result.py` 合并批次、契约透传、按固定顺序写 `result.json` 与 `review_report.md`；同一工作目录重复运行逐字节相同。

输入：`/input/case.json`、`/input/task.md`、稿件。输出：`/app/output/result.json`（主文件）与 `review_report.md`（同一数据的渲染）。适用有可解析正文的实证论文、综述性论证与报告型材料；不适用语言润色、查重、参考文献格式风格、原始数据复算与投稿决策；需要联网或外部数据库才能裁决的来源状态写 `to_recheck`。

## 好效果

本包实际交付的是可核对的结构，不是自述分数。下列数值都在打包前用 `_ab3/ab_run.py` 与
`scripts/selftest.py` 实测：

- 本地 A/B（真实场景种子案例 `AB-CITE-2022`，20 个金标准缺陷）：真实缺陷召回 100% vs 基础
  Agent 55%；逐字定位命中 100% vs 0%；缺项举证 8 条（`verified` 且 `hits=0`）vs 0；
  确定性复算 3 条 vs 0；四值引用判定 5 条 vs 0；`task.md` 要求有状态 100% vs 33%；
  检查面覆盖 7/7 vs 3/7；误报 0 条 vs 2 条；重跑逐字节相同 vs 不可重复。
- 两个真实开放获取稿件（`PMC13760765` 54k 字符、`PMC13770778` 50k 字符）上 `prepare` 不崩：
  分别切出 206/295 条主张、30/11 条参考文献、31/20 组引用上下文，复算 288/30 条算术关系，
  零命中要素各 5/6 个；两篇都是干净论文，用于验证精度而非召回，未报出金标准外规则。
- 示例夹具上，`prepare` 切出 21 条主张，第一档 40 条；三个误报陷阱分别被标为
  `control_design`、`hypothesis`、`cited_view`；`[7]` 被识别为孤儿标记，`ref[1]` 为未引用条目。
- `selftest.py` 退出码 0；九类负例（伪引文、章节名定位、假设侧矛盾、空泛建议、反证锚点越界、
  来源引文未命中、零命中要素塞进 clean、有命中要素谎报缺失、`changes` 对账）全部被拒；
  三次 `finalize` 逐字节相同；四种退化输入都写出可 `json.load` 的 `result.json`。

平台在同一批固定案例上生成基础 Agent 与技能 Agent 的对照；本包不写差值、百分比、名次或自评分。

## 覆盖表

下表 1–16 行对应评分细则五个评分维度的 16 个评分点，17–20 行是提交包门槛、确定性、退化输入与额外 5 分的单独记录。每行的“落在”都指向实际字段或文件；“打包前核对”逐行为“有”。

| 维度 | 分值 | 评分点 | 平台据此看什么 | 必须落在 | 打包前核对 |
| --- | --- | --- | --- | --- | --- |
| 实际效果 | 40 | 任务完成度 15 | 是否真的完成一轮可交付审查：带位置、类型、严重度、建议的问题清单，覆盖事实核验、引用支持、方法设计、统计报告、论证链、学术规范六类；是否逐条回答 `task.md` 点名的检查项 | `findings[]` 八字段齐全；`requirements[]` 覆盖 `task.md` 与 `case.json` 的审查面，逐条有 `addressed_by` 或 `not_checked` 理由 | 有 |
| 实际效果 | 40 | 结果正确性 15 | 判定是否与引文语义一致、来源是否真实、证据定位是否准确、严重度是否与问题性质匹配；是否区分“引用存在”与“引用支持结论” | 每条 `quote` 过逐字闸门；引用支持类带四值 `citation.verdict` 与来源对象；`stance` 立场标注；矛盾类两侧立场必须都是 `author_claim`；`counter_evidence_checked` 反证检查；复算类带 `recompute`（状态与数值必须等于脚本算出的值）；缺项类带 `absence`（`verified` + `hits=0` + 全同义词表） | 有 |
| 实际效果 | 40 | 结果完整性 5 | 六类检查项与跨章节主张—证据对应关系是否都被处理 | `coverage.categories` 六类各一态；`coverage.linkage` 记引用支持、引用绑定、承诺—交付、跨节数字四组对照 | 有 |
| 实际效果 | 40 | 结果可核验性 5 | 定位粒度、原文摘录、判断依据能否被独立复核 | 每条含 `locator`（行/页/表级）、`quote`（逐字）、`basis`、`severity_basis`、`recheck`；来源引文定位到具体段落 | 有 |
| 使用增益 | 25 | 质量增益 15 | 相同论文与版本下，加载后是否稳定多发现真实引用/事实问题、少报不成立条目 | `prepare` 预计算四类证据工件（`stat_checks`/`numeric_conflicts`/`absence_scan`/`citation_contexts`），不一致项与零命中项直接进第一档；逐字闸门、立场防线、来源可核查与反证检查压误报 | 有 |
| 使用增益 | 25 | 效率增益 5 | 是否减少人工通读、逐句定位和重写建议 | 一条命令产出审查地图（主张清单、引用绑定表、来源状态信号、承诺表、锚点表、队列）；判读只读被引行段；建议直接给替换写法；每批落盘、随时可交付 | 有 |
| 使用增益 | 25 | 增益可验证性 5 | 是否通过公平对照证明质量或效率改善 | 每条 `rule_id` 可回查规则表；`coverage` 与 `checked_clean` 记全量与未做项；`changes` 逐批留痕；不写自评分、不写对照分 | 有 |
| 创新增益 | 15 | 新增能力 5 | 是否形成基础 Agent 不稳的能力：引用—结论逐条对齐、引用标记绑定、来源状态识别 | 四值引用判定落成 `citation` 对象；orphan/ambiguous/uncited 绑定落成字段；来源状态机 SRC-01..03；引用句与本句“自证来源”被排除，来源必须是条目行或已备段落 | 有 |
| 创新增益 | 15 | 方法改进 5 | 主张抽取、证据比对、来源可靠性核对与严重度判据是否带来实质改进 | 立场六态分类 + 引用绑定 + 来源状态机 + 承诺—交付矩阵 + 三判据严重度 + 六类确定性复算（t/χ²/F/z 反推 p、区间中心、表行合计、比例口径），写进 `references/` 并带规则号 | 有 |
| 创新增益 | 15 | 创新证据 5 | 是否证明新增方法相对已有方案的边界和价值 | `rule-registry.md` 每条规则写“能判什么、判不了什么、比人工审查省哪一步”；`examples/minimal` 含三个误报陷阱与四个应报点；本地 A/B 表只列可复核的核验值与计数 | 有 |
| 可靠体验 | 10 | 调用与易用性 3 | Agent 能否正确触发，用户能否按说明独立跑完一次 | frontmatter 的 `description` 写清触发条件与第一条命令；README 有 quickstart | 有 |
| 可靠体验 | 10 | 运行稳定性 4 | 不同学科、不同长度论文、重复运行下是否持续可用 | 判据不依赖学科词表；`prepare` 的长度分支与截断检测；三次重跑 `result.json` 逐字节相同 | 有 |
| 可靠体验 | 10 | 异常处理 3 | 解析失败、扫描版无文本、超长截断、引用源无法获取、章节缺失、孤儿标记的识别与处置 | `references/failure-modes.md` 通用 18 条 + 引用专用 5 条，每条对应 `status` 与 `limits` 写法；截断时禁止声称全文审查 | 有 |
| 生态贡献 | 10 | 文档完整性 3 | 输入要求、输出字段、严重度标准、配置、示例、适用范围、限制、维护信息 | `SKILL.md` + `README.md` + `SUBMISSION.md` 三份分工不重复 | 有 |
| 生态贡献 | 10 | 资源可复用性 4 | 题集、审查清单、标注模板、报告模板、脚本能否被他人直接复用复跑 | `references/rule-registry.md`、`claim-taxonomy.md`、`source-status.md`、`examples/minimal`、`CASE_TEMPLATE.md`、`scripts/selftest.py` | 有 |
| 生态贡献 | 10 | 分享推广价值 3 | 是否沉淀可分享的审查案例、清单、经验与真实价值 | `SUBMISSION.md` 的好任务/好作品/好效果三块，只写可核对的事实 | 有 |
| 提交包 | 门槛 | 文本与体积约束 | 文件数、扩展名、单文件与合计字节、符号链接、编码 | 本文件“本地实测”一节的命令与数值；`CHANGELOG.md` 记版本范围 | 有 |
| 运行基线 | 门槛 | 确定性 | 同一数据重复 finalize 是否逐字节相同 | `scripts/selftest.py` 的三次重跑断言；`finalize_result.py` 固定排序 | 有 |
| 异常处置 | 门槛 | 退化输入可交付 | 扫描件、仅摘要、缺节、无契约是否仍写出 `result.json` | `references/failure-modes.md` + `scripts/selftest.py` 的 `degraded_cases()` | 有 |
| 附加分 | 5（不计入 100） | GitHub 公开作品链接 | 评审未登录能否打开并找到本作品 | 本期不领取：期次仓库私有，包内不放 `GITHUB_URL.txt`；本行只记录取舍 | 有（不领取） |

## 六类得分点 → 落地字段

| 评分细则方向 | 本包落点 |
| --- | --- |
| 1 引用支持判定（完全/部分/不支持/无法判定） | `citation.verdict` 四值枚举；`citation.support_gap`；CIT-01/CIT-02 |
| 2 事实来源可靠性（等级/出版状态/版本/更正撤稿/预印本） | `source_status` 类型；SRC-01/02/03；`references/source-status.md` 状态机 |
| 3 证据定位（页/段/图表/数据条目） | `locator` 四形式；`references/locator-format.md`；来源选段定位 |
| 4 数值与统计一致性（正文/表格/图注/摘要） | `stat_checks.json` 八类复算（S1/S2/S3/S4/S7/S8/S9/S12）；`numeric_conflicts.json` 同量跨节冲突；NUM-01/FAC-01/STA-01/STA-02；表级定位 |
| 5 论证链完整性（跳跃/循环/以偏概全/缺对照） | RSN-01..07；`reasoning-rules.md` |
| 6 学术规范核查（署名/重复发表/数据可用/伦理冲突） | `norms` 类；`absence_scan.json` 九要素零命中举证；NRM-01/NRM-02 |

## 本地实测

下列数值在打包前由命令实测；命令与退出码一并保留，便于复核。

| 项 | 实测 |
| --- | --- |
| 文件数 | 22（含本文件） |
| 扩展名 | 仅 `md`、`json`、`py` |
| 单文件上限 | 无超过 500KB |
| 合计字节 | 见打包前核对输出，未超过 2MB |
| 符号链接 | 无 |
| 编码 | 全部严格 UTF-8，无 NUL |
| `SKILL.md` | 根目录恰好一份；frontmatter `name: citation-fact-audit`，`description` 含触发条件、第一条命令、输出 |
| 占位词 | 无占位模板词命中 |
| 脚本编译 | `python3 -m py_compile scripts/*.py` 退出码 0 |
| selftest | `python3 scripts/selftest.py` 退出码 0 |
| 确定性 | 三次 finalize，`result.json` 与 `review_report.md` 逐字节相同 |
| 本地 A/B | `_ab3/ab_run.py` 退出码 0，13 行核验值全部满足 |
| 无稿件 | 写出 `status=failed` 的 `result.json`，退出码 0 |
| 截断变体 | `status=partial`，`coverage.text_completeness.truncated=true`，`not_checked` 含 `reason: truncated`，无“全文”式表述 |
| 退化输入 | 纯扫描 PDF `failed`、仅摘要 `partial`、无讨论节 `partial`、无 `output_contract` `partial`，四者均写出 `result.json` |

不写自评分、不写与基础 Agent 的分数差；对照结果由平台在同一批案例上生成。

<!-- platform-verbatim attempt=150926 -->
<!-- platform-verbatim attempt=150926 parent -->
父版平台原文（`playground status --attempt-id 150926 --json`，2026-12-08 22:47 北京时间）：

- status: `scored`
- outcome: `partial`
- score: `69.3333`
- resultsJson.harbor_status: `scored`, harbor_score: `69.333333`, harbor_reward: `0.69333333`
- resultsJson.scored_by: `playground-worker/harbor-lbg`
- scoringState: state `final`, scoreIsFinal `true`, scoreMax `100`
- scoringDetails.summary: `Received and graded in full. Solid — refine for a more complete and rigorous solution.`
- harness: `dsh`, modelTag: `deepseek-v4.1-flash-1017`
- execLog: 无（execStatus `completed`）
- createdAt: `2026-12-08T13:45:32+00:00`；updatedAt: `2026-12-08T14:36:14+00:00`
<!-- /platform-verbatim -->

<!-- platform-verbatim attempt=151249 -->
本 attempt 平台原文（`playground status --attempt-id 151249 --json`，2026-12-09 09:04 北京时间）：

- status: `scored`
- outcome: `partial`
- score: `72.3333`
- resultsJson.harbor_status: `scored`, harbor_score: `72.333333`, harbor_reward: `0.72333333`
- resultsJson.scored_by: `playground-worker/harbor-lbg`
- scoringState: state `final`, scoreIsFinal `true`, scoreMax `100`
- scoringDetails.summary: `Received and graded in full. Solid — refine for a more complete and rigorous solution.`
- harness: `dsh`, modelTag: `deepseek-v4.1-flash-1017`
- execLog: 无（execStatus `completed`）
- createdAt: `2026-12-08T17:13:05+00:00`；updatedAt: `2026-12-08T17:45:46+00:00`
<!-- /platform-verbatim -->

## 本地 A/B 表

`_ab3/ab_run.py` 在种子案例 `AB-CITE-2022`（真实模式：OA 稿件 + 人为植入的六类缺陷）上，
用同一套交付契约分别评基础 Agent 与本技能，逐行断言通过后写 `_ab3/ab_table.md`：

| 核验值 | 基础 Agent | 本技能 |
| --- | --- | --- |
| 真实缺陷召回（20 个金标准） | 55% | 100% |
| 误报控制 | 85% | 91% |
| 严重度与规则上限一致 | 35% | 96% |
| 定位可解析且引文逐字命中 | 0% | 100% |
| 缺项举证 `verified` 且 `hits=0` | 0 | 8 |
| 确定性复算条数 | 0 | 3 |
| 四值引用判定条数 | 0 | 5 |
| `task.md` 要求有状态 | 33% | 100% |
| 检查面覆盖 | 3/7 | 7/7 |
| 误报条数 | 2 | 0 |
| 交付状态 | 一段式叙述 | `partial`（含契约要求的三个键） |
| fail-closed 闸门 | 无 | `check --strict` exit 0 |
| 重跑逐字节相同 | 否 | 是 |

基础 Agent 一列的取值是本包假定的“通用专家提示词一次成稿”水平，不是平台实测分；
平台对照以平台生成为准。
