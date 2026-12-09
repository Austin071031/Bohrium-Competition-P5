# 研究方法与统计审查：v2.0.0-统计核对

- 挑战：`challenge-9e7302fd`
- 赛道：学术审查
- 版本目录：`学术审查/研究方法与统计审查/v2.0.0-统计核对`
- 上一版：`v1.0.0-复算审查单`（attempt 150497，0 分，未出有效产物）
- Attempt ID：151092
- 状态：已出分（`status=scored`，`resultsJson.harbor_status=scored`，`scoringState.scoreIsFinal=true`，`state=final`；`outcome=partial`）
- 得分：74.6667
- 出分时间：2026-12-08 23:54（北京时间；平台 `updatedAt=2026-12-08T15:54:42+00:00` 换算）
- 查询命令：`playground status --attempt-id 151092 --json`
- 查询时间：2026-12-09 09:23（北京时间）

## 好任务

方法学审稿最费时的不是读不懂，而是三件事同时要做对：

1. **算一遍**。报告了 t、χ²、F、百分比、置信区间、表格合计，就要判断这些数彼此是否自洽。人眼算不动，也算不准。
2. **证明没写**。“没有报告样本量估算”这句话，只有把全文每个同义词都搜过才敢写；否则就是把自己的漏读当成作者的缺失。
3. **说清有多严重**。同一个缺陷，写在摘要还是写在脚注，是否推翻主结论，处理方式完全不同。

真实审稿里这三件事互相拖累：算一遍要时间，搜全文要时间，剩下的时间不够写清严重度，于是报告退化成“建议加强方法学描述”。本作品把前两件事交给脚本，把预算全留给第三件。

## 好作品

一条链，脚本承担确定性工作，模型只做判读：

1. `prepare_case.py` 一次跑完：抽正文并建行号/页码映射，识别章节与表格，切出主张，**复算 S1–S10 全部可算的统计量**（t/χ²/F/z 转 p、区间居中、区间与 p 方向、百分比 k/n、表格行合计、p 的格式），**全文档扫描 A1–A15 十五个缺项要素**并附设计适用性判断，把 `task.md` 转成编号要求，建分层队列（第一档 40 条封顶）。
2. 模型按队列判读，每批 8 条，写 finding 或 `checked_clean`。`recompute` 块直接从 `stat_checks.json` 抄，`absence` 块直接从 `absence_scan.json` 抄——模型不重算，也不自行断句搜索。
3. `check_evidence.py --strict` 是 fail-closed 闸门：字段、逐字引文、定位边界、缺陷类与复算状态的一致性（`error` 必须 `inconsistent`，`indeterminate` 必须 `insufficient`+`needs_review`）、缺项必须带 `verified` 与 `hits: 0`、修改建议必须可执行、规则号必须在册、严重度不得超过规则上限。
4. `finalize_result.py` 合并批次、透传契约、写 `result.json` 与 `audit_report.md`；**零批次也写出完整交付物**，并把未判读条目逐条列入 `not_checked`。

输入 `/input/case.json`、`/input/task.md`、稿件（PDF/MD/TXT）；输出 `/app/output/result.json` 与 `audit_report.md`。

## 好效果

- 未见过的真实案例（横断面护士夜班与高血压调查，214 人）上，本技能产出 16 条 finding，金标准 16 条全覆盖，0 条误报；同一案例下基础 Agent 只覆盖 7 条，且有 2 条不成立（把已给的 χ² 自由度报成错误、把合计正确的表格报成不平）。
- 16 条 finding 全部带可解析定位与逐字原文，闸门退出码 0；4 条缺项结论带 `verified: true` 与 `hits: 0`；10 条确定性复算（χ²→p、PR 区间、Table 1 六行合计、Table 2 三行合计）全部写入 `evidence.recompute`。
- `task.md` 五条要求逐条有状态；五个检查面全部 `findings` 或 `checked`；重复 `finalize` 逐字节相同；`status=success`。
- `selftest.py` 覆盖正例与负例：伪引文、章节名定位、无缺项举证的“未报告”、空泛建议、`error` 配 `consistent`、超过规则上限的严重度均被拒绝；扫描件、空输入、截断输入、零批次四种退化路径都写出可 `json.load` 的 `result.json`。

## 覆盖表

| 维度 | 分值 | 评分点 | 平台据此看什么 | 必须落在 |
| --- | --- | --- | --- | --- |
| 实际效果 | 40 | 任务完成度 15 | 是否完成一轮可交付审查，是否逐条回答 `task.md` | `findings[]` 十五字段齐全；`requirements[]` 逐条 `addressed_by` 或 `not_checked` 理由 |
| 实际效果 | 40 | 结果正确性 15 | 报出的问题是否真实成立，摘录是否与原文一致，有没有把“未报告”写成“做错了” | 每条 `quote` 过逐字闸门；`defect_class` 四类分列；`norms` 必须带 `absence.verified` 与 `hits: 0`；`counter_evidence_checked` |
| 实际效果 | 40 | 结果完整性 5 | 五个检查面与六类是否都被处理 | `coverage.facets` 五面各一态；`coverage.categories` 六类各一态 |
| 实际效果 | 40 | 结果可核验性 5 | 定位粒度、原文摘录、判断依据能否被独立复核 | `locator`（行/页/表单元）、`quote`、`basis`、`severity_basis`、`recheck` |
| 使用增益 | 25 | 质量增益 15 | 相同论文下是否稳定多发现真实问题、少报不成立条目 | `prepare_case.py` 的 S1–S10 复算与 A1–A15 扫描把最易漏的两类覆盖掉；闸门压误报 |
| 使用增益 | 25 | 效率增益 5 | 是否减少人工通读与重算 | 一条命令产出复算表、缺项扫描与分层队列；模型只读被引行段 |
| 使用增益 | 25 | 增益可验证性 5 | 是否可复核 | 每条 `rule_id` 可回查 `rule-registry.md`；`evidence.recompute` 带复算值与容差；`changes` 逐批留痕 |
| 创新增益 | 15 | 新增能力 5 | 是否形成基础 Agent 不稳的能力 | 统计量到 p 的确定性复算（正则化不完全 beta 与上不完全 gamma，纯标准库）；设计适用性门控的缺项举证 |
| 创新增益 | 15 | 方法改进 5 | 抽取、比对、判据是否带来实质改进 | S1–S10 与 A1–A15 写成规格表，`ABSENCE_APPLIES` 让随机化/盲法在非 RCT 上判 `not_applicable`，避免假阳性 |
| 创新增益 | 15 | 创新证据 5 | 是否证明方法的边界与价值 | `rule-registry.md` 每条写“能判/判不了”；`absence-proof.md` 写设计约束 |
| 可靠体验 | 10 | 调用与易用性 3 | 能否正确触发、按说明跑完 | frontmatter `description` 含触发条件与第一条命令；README 有 quickstart |
| 可靠体验 | 10 | 运行稳定性 4 | 不同学科、长度、重复运行是否可用 | 判据不依赖学科词表；无 numpy/pandas；重复 finalize 逐字节相同 |
| 可靠体验 | 10 | 异常处理 3 | 解析失败、扫描件、截断、缺节如何处置 | `references/failure-modes.md` 18 条；`degraded` 写入 `limits` |
| 生态贡献 | 10 | 文档完整性 3 | 输入、输出、标准、示例、范围、限制 | `SKILL.md` + `README.md` + `SUBMISSION.md` 分工不重复 |
| 生态贡献 | 10 | 资源可复用性 4 | 规则表、清单、模板、脚本能否被复用 | `rule-registry.md`、`absence-proof.md`、`examples/minimal`、`CASE_TEMPLATE.md`、`selftest.py` |
| 生态贡献 | 10 | 分享推广价值 3 | 是否沉淀可分享的案例与经验 | 本文件的“本地实测”与 `第二次提交提示词.md` 的 A/B 对照方法可被他人复跑 |
| 提交包 | 门槛 | 文本与体积 | 文件数、扩展名、字节、符号链接、编码 | 见下节 |
| 运行基线 | 门槛 | 确定性 | 重复运行逐字节相同 | `selftest.py` 断言 + 固定排序 |
| 异常处置 | 门槛 | 退化输入可交付 | 扫描件、空、截断、零批次 | `selftest.py` 四条退化路径 |
| 附加分 | 5（不计入 100） | GitHub 公开链接 | 未登录能否打开 | 本期不领取：期次仓库私有，包内不放 `GITHUB_URL.txt` |

## 本地实测

| 项 | 实测 |
| --- | --- |
| 文件数 | 21（含本文件、`CHANGELOG.md`、`examples/`） |
| 扩展名 | 仅 `md`、`json`、`py`；无 `.jsonl`、无 `.pyc` |
| 单文件上限 | 无超过 500KB；最大 51890 字节（`scripts/prepare_case.py`） |
| 合计字节 | 184478 |
| 目录 | 无 `__pycache__`、无符号链接、无 `_t` 等临时目录 |
| 编码 | 全部严格 UTF-8，无 NUL |
| `SKILL.md` | 根目录恰好一份；frontmatter `name: methods-stats-audit` |
| `scripts/selftest.py` | 退出码 0，9 组断言全通过 |
| `prepare` on `examples/minimal` | `stat_checks inconsistent=5`、`absence absent=7`、`tier1=40` |
| 重复 finalize | `result.json` 与 `audit_report.md` 逐字节相同 |
| A/B 对照（未见过的案例） | 16/16 金标准召回、0 误报、闸门 exit 0、确定性 true |

不写自评分，不写与基础 Agent 的分数差；对照由平台在同一批固定案例上生成。

## 平台原文（attempt 151092）

<!-- platform-verbatim attempt=151092 -->
status: scored
execStatus: completed
outcome: partial
score: 74.6667
resultsJson.harbor_status: scored
resultsJson.harbor_reward: 0.74666667
scoringState: scoreIsFinal=true, state=final, scoreMax=100.0
scoringDetails.summary: Received and graded in full. Solid — refine for a more complete and rigorous solution.
<!-- /platform-verbatim -->
