# 审计规则与字段说明

本文件解释 `scripts/run.py` 产出的三份报告怎么读、每个字段什么含义、失败怎么处置。字段名与代码一致。

## citation_map.json

每条文内引用一行。

| 字段 | 含义 |
| --- | --- |
| `claim_id` | `K` + 序号，仅在本次运行内唯一 |
| `sentence` | 引用所在的原句（已把跨行折平） |
| `locator` | 该句在材料中的位置，`file:line`（PDF 为 `file:page:line`） |
| `section` | 该句被放进的章节 |
| `citation_raw` | 原始引用写法，如 `(Cortez et al., 2009)` / `Smith (2020)` / `\cite{Smith2020}` |
| `citation_style` | `parenthetical` / `narrative` / `latex` |
| `bib_key` | 解析到的 BibTeX 键 |
| `bib_author` | 该条目第一作者姓氏 |
| `bib_year` / `bib_journal` / `bib_doi` | 用于人工核对作者、年份、期刊、DOI |
| `entry_completeness` | `entry_complete` 为 false 时，缺失字段列在 `consistency_report.bibliography_incomplete` |

解析顺序：先按键（`\cite{}`），再按「姓氏 + 年份」匹配第一作者，最后退回按键包含姓氏。都匹配不到 → `dangling_citation`。

## consistency_report.json

| 字段 | 含义 | 处置 |
| --- | --- | --- |
| `numeric_claims` | Results 里检出的结果数值总数 | — |
| `numeric_traceable_to_table` | 能对上某个表格单元格的数量 | 越接近总数越好 |
| `numeric_traceable_overall` | 表格单元格 **或** 源句已述统计量（mean/sd/correlation/retention…）的数量 | 这是「写得实」的主指标 |
| `numeric_untraced` | `traceable=false` 的条目（最多 40 条），每条带 `basis` 与 `sentence` | 逐条人工核对，或补材料 |
| `value_conflicts` | 同单位同条件下的多值冲突 | 只标记不裁决，交人工确认 |
| `citation_issues` | `dangling_citation` / `orphan_reference` / `numeric_claim_without_citation` | 前两类必须改稿；第三类按学科惯例判断 |
| `figure_table_issues` | 正文引用了 Figure N / Table N 但没有对应题注 | 补题注或删引用 |
| `bibliography_incomplete` | 条目缺 author/year/title/journal/doi | 补全后重跑 |
| `abbreviations_without_expansion` | 首次出现即用、材料里没有展开的缩写 | 首次出现处补全称，或确认是通用缩写 |

## completeness.json

| 字段 | 含义 |
| --- | --- |
| `sections_present` / `sections_missing` | 必需章节的实有与缺失 |
| `section_modes` | 每章怎么来的：`verbatim`（材料原段）、`derived_extractive`（抽取式复用材料句）、`rendered`（参考文献表）、`missing` |
| `figures` / `tables` | 图表清单与来源定位 |
| `references_total` / `references_cited` | 文献总数与被正文引用数 |
| `declarations_present` / `declarations_missing` | 声明类字段（如 Data Availability） |
| `score_inputs` | 便于对照评分细则的三个计数值 |

## 状态判定

- `success`：全部必需章节都有材料支撑（原段或抽取式复用），且主产物写出。
- `partial`：有章节缺材料支撑，或有交付项缺失；`limits` 逐条列明。
- `failed`：无可用材料段落（如 `case.json` 缺失且材料目录为空）；`result.json` 仍写出。

`outcome` 与 `status` 同值。契约里的 `status` 字段同步更新。

## 常见失败与处置

| 现象 | 原因 | 处置 |
| --- | --- | --- |
| 某章节 `[MISSING]` | 材料里没有任何句子支撑该章 | 补材料，或人工补写；不要放开抽取阈值硬凑 |
| `numeric_untraced` 非空 | 数值来自计算但源句没写明统计口径 | 在材料里把该数值的口径写清楚后重跑 |
| `dangling_citation` | 正文引用了文献表里没有的条目 | 补条目或改引用 |
| `orphan_reference` | 条目列了但正文没引 | 正文补引用，或从文献表删除 |
| 全表 `unmatched` | CSV 分隔符不是逗号且嗅探失败 | 检查首行是否含表头分隔符；必要时转成标准 CSV |
| PDF 无文字层 | 扫描件 | 脚本记 material_gap，不 OCR；需先外部 OCR |
