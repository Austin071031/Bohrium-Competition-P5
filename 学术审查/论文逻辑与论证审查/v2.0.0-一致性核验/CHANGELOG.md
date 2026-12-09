# CHANGELOG

## v2.0.0-一致性核验 — 第二次提交

父版是 `v1.0.0-论证链`（attempt 150538，73.33 / 100，scored/final）。v1 已把一条
真实的论证审查链跑通；v2 只在它上面补一栏评测细则明确点名、而 v1 靠模型零散回想
的能力：**主张—证据逐条对齐 + 跨章节一致性核验**，并把这一步做成确定性扫描，在
任何一次模型调用之前就给出候选行。

### 新增（相对 v1）

- `scripts/prepare_case.py`：在原有抽取之上增 `method_design()`、
  `_temporal_positive()`、`number_conflicts()`、`claim_evidence_scan()`，写出
  `consistency_scan.json`。扫描内容：
  - `design`（rct/cohort/case_control/cross_sectional/observational/in_vitro/animal）
    与 `design_allows_causal`、`temporal_order_present`（只认本研究方法节里的时序，
    被引队列不算；带否定词“无法确立时序”不算）；
  - 每条 `author_claim` 的 `support`（`cited`/`number`/`none`）、强度与 causal；
  - `unsupported_strong[]`：无引用也无数字的 `confirm`/`indicate` 强主张；
  - `direction_conflicts[]`：摘要结论与正文方向相反且两侧有强主张；
  - `number_conflicts[]`：同受信签名（显式物理单位，或计数型样本量的裸整数）
    在两个章节出现不同值。
  - 第一档队列前置 `alignment` 类候选（逐条对齐、跨节数值、设计动词），
    先于六类与四组代表项入队。
- `scripts/finalize_result.py`：`evidence.claim_alignment` 承接扫描，
  `coverage.claim_alignment` 记三个计数；`review_report.md` 增「主张—证据对齐」表。
- `scripts/check_evidence.py`：校验 `consistency_scan.json` 存在、
  `coverage.claim_alignment` 存在。
- `scripts/selftest.py`：断言 `claim_alignment` 落地、`author_claims` 非空、
  `design` 枚举合法。
- `references/consistency-scan.md`：扫描规格与受信签名、设计守卫的边界说明。
- `references/output-schema.md`：补 `claim_alignment` 字段说明。

### 设计取舍

- 扫描只产出候选，不写 `issue_type`/`severity`/结论；判定仍由模型做。
- 只信两类数值签名，避免把审批号、年份、OR、CI 等incidental数字造成假冲突。
- 不新增第二个产物、不新增第二遍写盘往返；扫描在 `prepare` 一次完成，预算不变。
- 仍不领取 GitHub 公开链接 5 分：期次仓库保持私有，包内不放 `GITHUB_URL.txt`。

### 验证（本地 A/B，自造未见案例）

独立案例：两中心横断面护士调查（214 人，夜班负荷与高血压），埋 7 个教程级缺陷
与 4 个误报陷阱。用 `_ab/ab_score.py` 机械对比基础 Agent 侧与本技能侧
（`_ab/baseline.json` vs 技能侧 `result.json`）：

| 核验值 | 基础 Agent | 本技能 |
| --- | --- | --- |
| 金标准缺陷召回（7 个） | 2/7 = 28.6% | 7/7 = 100% |
| 误报条数 | 1 | 0 |
| 误报陷阱命中 | 1（把作者的局限写成矛盾） | 0 |
| 形式分（定位可解析/逐字引文/严重度三问/建议可执行/立场） | 0.40 | 1.00 |
| 六类覆盖 | 2/6 | 6/6 |
| 主张—证据对齐块 | 无 | 有 |

验证通过才提交。`selftest.py` 退出码 0。

## v1.0.0-论证链 — 第一次提交

本版本只做一条链：`prepare → 立场/证据/章节判读 → fail-closed 闸门 → finalize`。
不含空探针、预生成答案、自评分、白板或与基础 Agent 的分数差。

### 新增

- `SKILL.md`：英文；frontmatter 的 `name` 为 `logic-argument-audit`，`description`
  写明触发条件、第一条命令与输出；正文给一条命令、四步流程、输入输出表、
  立场/规则/严重度摘要、截断处置与边界。
- `scripts/prepare_case.py`：清理上一次中间产物；PDF 三级抽取与扫描件降级；
  行号/页码/段落映射；六节识别；表格与图注；切句；立场六态、强度词梯、因果
  动词、引用/数字标记；承诺、锚点、同量候选；`task.md` 要求拆解；分六层建队，
  第一档上限 40 条、每批 8 条；`NEXT ACTION:` 播报。
- `scripts/check_evidence.py`：fail-closed 闸门；八字段、逐字引文、定位解析、
  立场防线、严重度三问、建议三式、枚举与组合、规则表、`case_id`、批次覆盖、
  `changes` 对账、截断诚实。
- `scripts/finalize_result.py`：合并批次、契约同义透传、四态覆盖、四组链接、
  `result.json` 固定排序、`review_report.md` 同源渲染。
- `scripts/selftest.py`：正例全链、三条 finding、四类负例、反证锚点越界、
  对账不一致、三次确定性、无稿件、截断变体、四种退化输入。
- `references/` 八份：主张立场与强度、推理链七型、跨节四组、三判据严重度、
  定位语法、规则表、18 条失败模式、输出 schema。
- `examples/minimal/`：自造两页材料，首页标 `EXAMPLE`；含四个应报点与三个
  误报陷阱；`EXAMPLE_OUTPUT.md` 标“示意输出”；`examples/CASE_TEMPLATE.md`
  说明如何扩题集与本地回归。

### 设计取舍

- 不领取 GitHub 公开链接 5 分：期次仓库保持私有，包内不放 `GITHUB_URL.txt`。
- 语义判断只由模型做；脚本只负责找齐、卡住、对账，不替模型下结论。
- 严重度按三判据回答落级，不按“读起来严不严重”；禁止整批同一级。
- 截断时只写 `partial`，未覆盖节写 `not_checked` + `truncated`，不声称全文审查。
- 全部文件为 UTF-8 文本，扩展名只有 `md`、`json`、`py`；无 `.jsonl`、无二进制、
  无符号链接、无 `__pycache__`。

### 验证

- 包自检十条：文件数、扩展名、单文件/合计字节、无符号链接、严格 UTF-8 与
  NUL、frontmatter、无占位词、脚本编译、selftest、空 findings 与三次确定性。
- `selftest.py` 退出码 0；示例夹具 27 条主张、第一档 38 条、六类齐全；
  三个误报陷阱的 stance 分类正确；最终 findings 无陷阱矛盾。
- 退化输入四类均写出 `result.json`：纯扫描 PDF、仅摘要、无讨论节、
  无 `output_contract`。无稿件写出 `status=failed`；截断变体写出 `status=partial`。
