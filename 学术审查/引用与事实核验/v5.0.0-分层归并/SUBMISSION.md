# 论文引用与事实核验：v5.0.0-分层归并

- 挑战：`challenge-cbe96f01`（论文引用与事实核验 / Checking Citations and Factual Claims in Research Papers）
- 赛道：学术审查
- 版本目录：`学术审查/引用与事实核验/v5.0.0-分层归并`
- 父版：`v4.0.0-区间复核`（attempt `151523`，71 分）
- 提交次数：第五次（v1 0 分，v2 69.3333，v3 72.3333，v4 71）
- Attempt ID：`151842`（已出分；status `scored`、outcome `partial`、`scoreIsFinal=true`、`state=final`；得分 **70.3333 / 100**，低于本题最高终分 72.3333）
- 查询命令：`playground status --attempt-id 151842 --json`（2026-12-09 17:04 北京时间）
- 出分时间：2026-12-09T08:10:53+00:00（北京时间 2026-12-09 16:10:53），提交于 2026-12-09T07:24:51+00:00（北京时间 2026-12-09 15:24:51），约 46 分钟；bundle sha256 `8bd1d3fc…`、877,816 字节
- 方向：prepare 先算（复算/缺项/同量冲突/**分层区间复核**/引用上下文）→ 模型只判 → 闸门逐字段对账 → finalize

v4 得 71 分，低于 v3 的 72.3333。复盘发现 v4 的区间复核只按“估计值相同”分桶：真实论文里
同一数值常被不同人群复用，例如 `1.09` 既是全队列合并估计、又是二级医院亚组的估计。v4 把
亚组区间并进摘要 vs 正文表的冲突，多报两条，误报控制反而变差。本版把桶键从 `(估计值)` 改成
`(估计值, 分层)`，只在同一人群内比较，亚组复用合并估计不再计为矛盾；闸门仍要求第二锚点。

## 好任务

论文里最高频、也最容易被“看起来像模像样”的审查漏掉的问题，正是本题的六件事：

1. 引用格式正确，但引文并不支持句中结论；
2. 同一项研究有预印本、正式版和更正，数字与结论有时不同；
3. 结论没有落到可回查的页、段、图表或数据条目；
4. 正文、表格、图注与摘要的数字、样本量、显著性表述互相矛盾；
5. 论证链跳跃、循环、以偏概全、缺少对照；
6. 署名、重复发表、数据与代码可用性、伦理与利益冲突声明缺失。

第 4 类里最难自动抓住的，不是“数值变了”，而是**同一个估计值在两处带不同区间**：数字看上去没变，
只有把估计值和它自己的区间对齐才看得出矛盾。它直接影响“结果可核验性”和“结果正确性”，
因为摘要与正文表是读者最先并置对照的两处。本作品把这类矛盾做成脚本先算、模型只判、闸门对账。

## 好作品

一条链，四个动作：

1. `prepare_case.py` 只做机械抽取：解析 PDF/MD/TXT，建行号与页码映射，切句并标注六种立场、
   强度词梯、因果动词；解析参考文献表并绑定标记；扫描撤稿/更正/预印本信号；对同量数字分组；
   抽承诺与六类检查项；按分层建队，第一档上限 40 条，每批 8 条。**本版修正**：把 `估计值(下限, 上限)`
   拆成“估计值 + 它自己的区间”后，按 `(估计值, 分层)` 分桶——从每条主张原文里读行标签
   （`Total effect` / `Secondary` / `Female`），`overall` 与亚组各自成桶，只有同层才比，
   落成 `interval_conflicts.json`。
2. 模型按队列读被引行段与来源选段，每条写 finding 或 `checked_clean`；先判立场，再判问题类型，
   最后按三判据定严重度；引用支持类给四值判定与来源对象；跨节冲突类（数值型与区间型）都必须带第二锚点。
3. `check_evidence.py --strict` 是 fail-closed 闸门：八字段、逐字引文、定位边界、立场防线、
   严重度三问、建议三式、枚举组合、规则表、`case_id`、批次计数、`changes` 对账，任一不过退出码 1；
   区间冲突类与数值冲突类一样必须有 `also_at`，否则 `conflict_needs_second_anchor`。
4. `finalize_result.py` 合并批次、契约透传、按固定顺序写 `result.json` 与 `review_report.md`；
   同一工作目录重复运行逐字节相同。

输入：`/input/case.json`、`/input/task.md`、稿件。输出：`/app/output/result.json`（主文件）与
`review_report.md`（同一数据的渲染）。适用有可解析正文的实证论文、综述性论证与报告型材料；
不适用语言润色、查重、参考文献格式风格、原始数据复算与投稿决策；需要联网或外部数据库才能
裁决的来源状态写 `to_recheck`。

## 好效果

本包实际交付的是可核对的结构，不是自述分数。下列数值都在打包前用 `_ab5/ab_run.py` 与
`scripts/selftest.py` 实测：

- 新增得分点 A/B（真实开放获取论文 `PMC13760765` 摘录，含摘要、表 1 合并估计、表 4 三个医院层级）：
  - 金标准：1 处真冲突（`1.09` 合并估计，摘要 `(1.06,1.11)` vs 表 1 `(1.07,1.12)`）；
    2 处陷阱（`1.18`、`1.28` 只在二级医院亚组行重合，与摘要不是同一人群）。
  - 基础做法（只按估计值分桶，即“对比印刷数字”）：1 真 2 假，precision **33%**；
  - 本版（按 `(估计值, 分层)` 分桶）：1 真 0 假，precision **100%**，且冲突只含两个合并区间、
    分层标为 `overall`；
  - `_ab5/ab_run.py` 对召回、precision、区间归属、分层四项逐一断言，任一不达标退出码非 0。
- `selftest.py` 退出码 0；新增第三个区间夹具（亚组复用合并估计）：断言不新增冲突、分层为
  `overall`、亚组区间不得混入合并冲突。反向对照证明该断言有区分力：把桶键还原成 v4 的
  “只按估计值”后，亚组区间被并进合并冲突，断言即失败。
- 示例夹具上，`prepare` 切出的主张、第一档队列、三个误报陷阱与 `[7]`/`ref[1]` 绑定与父版一致，
  新增分层不影响既有输出。

平台在同一批固定案例上生成基础 Agent 与技能 Agent 的对照；本包不写差值、百分比、名次或自评分。

## 覆盖表

下表 1–16 行对应评分细则五个评分维度的 16 个评分点，17–20 行是提交包门槛、确定性、退化输入与额外 5 分的单独记录。

| 维度 | 分值 | 评分点 | 平台据此看什么 | 必须落在 | 打包前核对 |
| --- | --- | --- | --- | --- | --- |
| 实际效果 | 40 | 任务完成度 15 | 是否真的完成一轮可交付审查：带位置、类型、严重度、建议的问题清单，覆盖六类 | `findings[]` 八字段齐全；`requirements[]` 逐条有 `addressed_by` 或 `not_checked` 理由 | 有 |
| 实际效果 | 40 | 结果正确性 15 | 判定是否与引文语义一致、来源是否真实、证据定位是否准确；是否区分“引用存在”与“引用支持结论” | 每条 `quote` 过逐字闸门；引用支持类带四值 `citation.verdict`；复算类带 `recompute`；缺项类带 `absence`；**区间冲突类带第二锚点 `also_at`** | 有 |
| 实际效果 | 40 | 结果完整性 5 | 六类检查项与跨章节主张—证据对应关系是否都被处理 | `coverage.categories` 六类各一态；`coverage.linkage` 四组对照 | 有 |
| 实际效果 | 40 | 结果可核验性 5 | 定位粒度、原文摘录、判断依据能否被独立复核 | 每条含 `locator`、`quote`、`basis`、`severity_basis`、`recheck`；冲突类两处锚点都可回查 | 有 |
| 使用增益 | 25 | 质量增益 15 | 相同论文与版本下，加载后是否稳定多发现真实引用/事实问题、少报不成立条目 | `prepare` 预计算五类证据工件，不一致项与零命中项直接进第一档；**区间冲突按人群分层，亚组巧合不再误报**；逐字闸门与立场防线压误报 | 有 |
| 使用增益 | 25 | 效率增益 5 | 是否减少人工通读、逐句定位和重写建议 | 一条命令产出审查地图；判读只读被引行段；建议直接给替换写法；每批落盘、随时可交付 | 有 |
| 使用增益 | 25 | 增益可验证性 5 | 是否通过公平对照证明质量或效率改善 | 每条 `rule_id` 可回查规则表；`coverage` 与 `checked_clean` 记全量与未做项；`changes` 逐批留痕；`_ab5` 表只列可复核核验值 | 有 |
| 创新增益 | 15 | 新增能力 5 | 是否形成基础 Agent 不稳的能力：引用—结论对齐、标记绑定、来源状态、**估计值↔区间对齐、人群分层** | 四值引用判定；orphan/ambiguous/uncited；来源状态机；**`interval_conflicts` 按 `(估计值, 分层)` 配对，跨多张表读行标签与继承** | 有 |
| 创新增益 | 15 | 方法改进 5 | 主张抽取、证据比对、来源可靠性核对与严重度判据是否带来实质改进 | 立场六态 + 引用绑定 + 来源状态机 + 承诺矩阵 + 三判据严重度 + 六类复算 + **分层区间复核（NUM-02）** | 有 |
| 创新增益 | 15 | 创新证据 5 | 是否证明新增方法相对已有方案的边界和价值 | `rule-registry.md` 每条写“能判什么、判不了什么、省哪一步”；**NUM-02 明写判不了“哪个区间才对”与“两个同名亚组是否同人群”**；本地 A/B 只列可复核值 | 有 |
| 可靠体验 | 10 | 调用与易用性 3 | Agent 能否正确触发，用户能否按说明独立跑完一次 | frontmatter `description` 写清触发条件与第一条命令；README 有 quickstart | 有 |
| 可靠体验 | 10 | 运行稳定性 4 | 不同学科、不同长度论文、重复运行下是否持续可用 | 判据不依赖学科词表；`prepare` 的长度分支与截断检测；三次重跑逐字节相同 | 有 |
| 可靠体验 | 10 | 异常处理 3 | 解析失败、扫描版无文本、超长截断、引用源无法获取、章节缺失、孤儿标记的识别与处置 | `references/failure-modes.md` 通用 18 条 + 引用专用 5 条；截断时禁止声称全文审查 | 有 |
| 生态贡献 | 10 | 文档完整性 3 | 输入要求、输出字段、严重度标准、配置、示例、适用范围、限制、维护信息 | `SKILL.md` + `README.md` + `SUBMISSION.md` 三份分工不重复 | 有 |
| 生态贡献 | 10 | 资源可复用性 4 | 题集、审查清单、标注模板、报告模板、脚本能否被他人直接复用复跑 | `references/`、`examples/minimal`、`CASE_TEMPLATE.md`、`scripts/selftest.py`、`_ab4/ab_run.py` | 有 |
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
| 4 数值与统计一致性（正文/表格/图注/摘要） | `stat_checks.json` 八类复算（S1/S2/S3/S4/S7/S8/S9/S12）；`numeric_conflicts.json` 数值变化型跨节冲突；**`interval_conflicts.json` 同分层内估计值不变、区间变化型跨节冲突（NUM-02）**；NUM-01/FAC-01/STA-01/STA-02；表级定位 |
| 5 论证链完整性（跳跃/循环/以偏概全/缺对照） | RSN-01..07；`reasoning-rules.md` |
| 6 学术规范核查（署名/重复发表/数据可用/伦理冲突） | `norms` 类；`absence_scan.json` 九要素零命中举证；NRM-01/NRM-02 |

## 本地实测

| 项 | 实测 |
| --- | --- |
| 文件数 | 见打包前核对输出，未超过 50 |
| 扩展名 | 仅 `md`、`json`、`py` |
| 单文件上限 | 无超过 500KB |
| 合计字节 | 未超过 2MB |
| 符号链接 | 无 |
| 编码 | 全部严格 UTF-8，无 NUL |
| `SKILL.md` | 根目录恰好一份；frontmatter `name: citation-fact-audit` |
| 脚本编译 | `python3 -m py_compile scripts/*.py` 退出码 0 |
| selftest | `python3 scripts/selftest.py` 退出码 0（含区间复核正负例与分层亚组例） |
| 确定性 | 三次 finalize，`result.json` 与 `review_report.md` 逐字节相同 |
| 本地 A/B（新增点） | `_ab5/ab_run.py` 退出码 0，基础做法 precision 33%（1 真 2 假）、本版 100%（1 真 0 假） |
| 退化输入 | 纯扫描 PDF `failed`、仅摘要 `partial`、无讨论节 `partial`、无 `output_contract` `partial`，四者均写出 `result.json` |

不写自评分、不写与基础 Agent 的分数差；对照结果由平台在同一批案例上生成。

<!-- platform-verbatim attempt=151249 -->
父版 v3 平台原文（`playground status --attempt-id 151249 --json`，2026-12-09 09:04 北京时间）：

- status: `scored`
- outcome: `partial`
- score: `72.3333`
- resultsJson.harbor_status: `scored`, harbor_score: `72.333333`, harbor_reward: `0.72333333`
- scoringState: state `final`, scoreIsFinal `true`, scoreMax `100`
- scoringDetails.summary: `Received and graded in full. Solid — refine for a more complete and rigorous solution.`
- harness: `dsh`, modelTag: `deepseek-v4.1-flash-1017`
- createdAt: `2026-12-08T17:13:05+00:00`；updatedAt: `2026-12-08T17:45:46+00:00`
<!-- /platform-verbatim -->

<!-- platform-verbatim attempt=151523 -->
直接父版 v4 平台原文（`playground status --attempt-id 151523 --json`，2026-12-09 11:39 北京时间）：

- status: `scored`
- outcome: `partial`
- score: `71`
- resultsJson.harbor_status: `scored`, harbor_score: `71`
- scoringState: state `final`, scoreIsFinal `true`, scoreMax `100`, displayScore `71`
- scoringDetails.summary: `Received and graded in full. Solid — refine for a more complete and rigorous solution.`
- execLog: 无（execStatus `completed`）
- createdAt: `2026-12-09T02:33:50+00:00`；updatedAt: `2026-12-09T03:19:59+00:00`
- contest_upload_quota: policy `contest-rounds-v5-20261203-bohr-dec-5`，limit 5，used 4，refused false
<!-- /platform-verbatim -->

<!-- platform-verbatim attempt=151842 -->
本次 attempt 平台原文（`playground status --attempt-id 151842 --json`，2026-12-09 17:04 北京时间）：

- status: `scored`
- outcome: `partial`
- score: `70.3333`
- resultsJson.harbor_status: `scored`, harbor_score: `70.333333`, harbor_reward: `0.70333333`
- scoringState: state `final`, scoreIsFinal `true`, scoreMax `100`, displayScore `70.3333`
- scoringDetails.summary: `Received and graded in full. Solid — refine for a more complete and rigorous solution.`
- harness: `harbor-lbg`, modelTag: `unknown`
- execLog: 无（execStatus `completed`）
- createdAt: `2026-12-09T07:24:51+00:00`；updatedAt: `2026-12-09T08:10:53+00:00`
- contest_upload_quota: limit 5, used 5, refused false
<!-- /platform-verbatim -->
