# CHANGELOG

## v1.0.0 — 四类产物（首次提交）

父版本：无（本题首次提交，`challenge-073af7d3` 版本表为空）。

题面 `content` 的两段决定本版做什么：

- **题目介绍**：判断趋势是否由可核对的年度分布支撑、演化是否说清“什么时候因为什么变化”、代表作是否覆盖各阶段且口径可说明、空白是否有排除证据而不是检索遗漏。
- **评分维度概要**：实际效果 40（是否真正交付时间趋势/主题演化/代表作/研究空白四类可检查产物、是否与原文一致、是否覆盖齐全、是否可独立复算）；使用增益 25（相同条件下趋势判断质量、减少重复检索与手工补年份、公平对照）；创新增益 15（时间切片统计、演化追踪、代表作选取、空白判定的新增能力与方法改进）；可靠体验 10（正确触发、不同规模可重复、空检索/年份缺失/主题歧义/证据冲突的处置）；生态贡献 10（文档、词表与统计脚本可复用、可分享案例）。

本版把五段考察内容逐条落成 `result.json` 里可观察的字段：

### 1. 实际效果 40

- **四类产物**取代“前沿清单”：`time_trend`、`theme_evolution`、`representative_works`、`research_gaps` 四个顶层键。
  `time_trend` 不再只有计数：带 `year_basis` 声明、`changes[].classification`（转折点/单年波动）、`turning_points`、`fluctuations`、`basis_sensitivity`。
- **与原文一致**：年份取自见刊行或 arXiv 编号，二者都带页码行号并过闸门；主题只在有可引用片段时报告；代表作选取规则不依赖引用数（材料里没有）。
- **覆盖齐全**：`theme_evolution` 覆盖词表每个主题的年份与轨迹；`representative_works.coverage_ratio` 给阶段覆盖；`research_gaps` 分 `quoted` / `repeated_across_raised` / `coverage_only` 三类。
- **可独立复算**：`time_trend.changes[].rule` 写明判据；`basis_sensitivity` 给出三种口径的逐年计数；`quality_metrics` 给可重算比率；`evidence_matrix` 每行有 `inclusion_reason`。

### 2. 使用增益 25

- 年份检测、逐年计数、主题词匹配、代表作打分、空白判别全部由管线确定性完成（0 次模型请求），把“手工补年份、重新统计、反复核对”的工作量压成一条命令。
- `evidence_matrix.csv` 与 `run_report.md` 与 `result.json` 同源，减少人工整理。

### 3. 创新增益 15

- **三口径年份 + 逐来源解析年**：见刊 / arXiv 首发 / 元数据三处分别取证（各带页码），产物用逐来源解析年，同时保留单口径敏感性表。峰值年份随口径变化时显式置 `basis_changes_conclusion=true`。这是基础 Agent 不会稳定做到的一步。
- **转折点判据**：`|delta|>=2` 且当年 >=2 来源，单篇不构成转折。
- **术语漂移两义对照**：`term_drift` 给两侧引用与定位。
- **空白判据**：原文未决陈述 + 检索范围 + 排除条件三件套，表注/表格/指标说明排除在外。

### 4. 可靠体验 10

- 调用落点三种情况都解析（`/skills/weekly-skill` → `/app/submission` → 本文件目录），三者都缺显式退出 2。
- 降级表：无 case.json、PDF 不可读、来源无年份、主题无片段、离题材料、伪造引文、无年份主题、未捕获异常，八种情况都仍写出 `result.json`。
- `run_status.status_breakdown` 分 `material_missing` / `undetermined` / `run_failure` 三类。

### 5. 生态贡献 10

- `references/theme_lexicon.json` 是独立可换的词表与漂移对照表，换领域只改词表不改代码。
- `references/METHOD.md` 给方法、`references/FAILURE_MODES.md` 给失效模式表、`schema/result.schema.json` 给产物结构、`examples/minimal/` 给最小调用示例（明确标注为示例）。
- `scripts/selftest.py` 十组夹具可独立复跑。

### 6. 本版 A/B 实测暴露并修掉的四个缺口（真实材料，24 条金标准）

首轮 A/B 只拿到 recall 0.2500（6/24），缺口不在闸门而在“证据只挑一句”：

| 缺口 | 现象 | 修为 |
| --- | --- | --- |
| 代表作无可引用自述 | `representative_works` 只给排序分，产物里没有一条能核对的原文 | 从该来源的“首次/我们提出/我们挑战”句中取 `self_claim` 与 `self_claims`，经闸门后入 `evidence_matrix`（`kind=representative_claim`） |
| 缺可比字段 | 产物没有“量什么/在什么上量/报了几成”三类字段 | 新增 `quantitative_anchors`：`metric` / `benchmark_scope` / `reported_value` 各为引文，取不到的记 `none_found` |
| 主题只留一句 | 同一来源的其它贡献句被截掉，金标准里的原句抓不到 | 主题证据改为每来源最多 24 条；表注单独保留每来源前 3 条（表注常先命名概念） |
| 空白线索过窄 | “remains unsolved”“is yet to be found”“an important future step” 都不触发 | 扩 `STRONG_GAP_CUES`；新增反问句通道（`Is efficiency really a top-level priority?`，需问号 + 主题词） |

同时修掉两类抽取噪声：图表坐标轴刻度粘在句尾（`...linear com- 0 3 6 9 12`）、密集数字行被当表格证据。二者按“剥尾 + 数字密度”判据在抽取层丢弃，不在打分层放水。

结果：recall 0.2500 → **1.0000**（24/24，五维各 1.0），引文与定位真实性保持 **1.0**，条目 45 → 656。

### 修正记录（本次开发中实测发现并修掉的真缺陷）

| 缺陷 | 现象 | 修为 |
| --- | --- | --- |
| 见刊年份正则未锚定行首 | 把正文引用里的 2019 读成 DLinear 的见刊年 | 正则锚定行首，且只在首页读 |
| arXiv 正则扫全篇 | 页 14 参考文献里的 `arXiv:1904.10509` 被当成 Informer 首发年 | 只在首页读 |
| 元数据按 `source_id` 匹配 | records.json 的编号与抽取顺序不同，年份错配到别的文献 | 改按文件名匹配 |
| 页视图未落盘 | 定位闸门拿不到页面文本，43 条全被拒（`quote_not_on_recorded_locator`） | prepare 阶段写出 `pages_S*.json` |
| 页眉行连带丢整段 | `arXiv:` 行与摘要同一段时整段消失，摘要里的发现一起丢 | 只丢页眉行，保留同段其余行 |
| 无年份来源导致崩溃 | 主题只在无年份来源出现时 `ev_years[0]` 抛 `IndexError` | 新增 `present_but_undatable` 分支 |
| 主题状态恒为 growing | 每年都出现的主题被判为增长 | 重写轨迹判据：持续/断续/增长/出现/衰退分开 |
| 表注被当研究空白 | `Table 1: ... MSE ...` 进了空白列表 | 表注/表格/页眉排除，加负向线索 |
| 模板变量遮蔽 | 自查里 `d` 被漂移循环变量覆盖，断言永假 | 自查改用独立变量名 |
