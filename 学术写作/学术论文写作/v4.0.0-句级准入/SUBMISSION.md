# v4.0.0-句级准入

| 项 | 内容 |
| --- | --- |
| 挑战 ID | `challenge-308a6fdc` |
| Attempt ID | `168470` |
| 父版本 | `v3.0.0-准入闸门`（attempt 165919，65 / 100，scored/final） |
| 状态 | scored（已出分，`harbor_status: scored`，`scoreIsFinal: true`，`state: final`，`outcome: partial`） |
| 得分 | 69.6667 / 100 |
| 提交时间（北京时间） | 2026-12-18 10:38 |
| 查询命令 | `playground status --attempt-id 168470 --json` |
| 评语 | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 方向 | 句级来源准入：逐句 admit/hold、抽取式补齐、参考文献渲染、`--verify` 闭环 |
| 查询时间（北京时间） | 2026-12-21 14:35 |
| 出分时间（北京时间） | 2026-12-21 14:33 |

<!-- platform-verbatim attempt=168470 -->
```
评语：Received and graded in full. Solid — refine for a more complete and rigorous solution.
execLog：（空）
```


## 好任务

学术写作里，基础 Agent 会在初稿里补上材料没有的数字、单位和因果，或者把一整段有效内容连同个别违规句一起丢掉。题目要的是一份还能继续改的章节稿，同时每个数字和引用都能回到给定材料。v3 的段落级准入在这道题上从 58.6667 提到 65，但段落级惩罚会误伤同段合规句，且未直接给章节时只写 `[MISSING]`，正文 References 仍是原始 BibTeX。

## 好作品

`scripts/admit.py`（`scripts/run.py` 同参数转发）默认读取 `/input/case.json`、`task.md` 和材料，按句子做准入决定：

- 材料原句：引用可解析、不涉及未决冲突则 `admit`；否则 `hold`。
- 初稿句子：数字必须出现在来源材料、表格单元或可重算统计中；引用必须能解析到本地题录；因果措辞必须是来源原句；否则只 hold 该句，不连带丢掉同段其他句子。
- 冲突：同一表 id 与列出现两个数值时，原文并列在 `[CONFLICT]`，不选边、不求平均。
- 章节：缺章节只用已 admit 的原句抽取式补齐并标 `derived_extractive`，无材料才写 `[MISSING]`；References 渲染成作者-年份-标题-期刊-卷期-页码-DOI。
- 图表/PDF/DOCX：整行图注带 `file:line` 或 `file:pN:Ln`，CSV/TSV 多表分表，DOCX 标题与表格读取；正文引用缺失图表记 dangling。
- 可核验：`manuscript.md` 带逐句 `<!-- S1 -->` 与 Evidence Map；输出 `result.json` 及 `fact_source_map.json`、`evidence_map.json`、`admission_ledger.json`、`citation_map.json`、`completeness.json`、`consistency_report.json`、`verify_report.json`。
- Agent 闭环：SKILL.md 允许 Agent 润色正文，但交付前必须运行 `admit.py --verify manuscript.md`；未通过项逐句列出，修到 PASS 再交。
- 异常：坏 `case.json`、缺 `task.md`、空表、缺 `pdftotext`、图片或不支持类型写入 gaps/uncertainty，仍产出 partial 结果，不崩。

## 好效果

本地合成对照（不是平台隐藏案例，也不冒充平台分数）：

| 检查 | v3 段落级 | v4 句级 |
| --- | --- | --- |
| 锂电池合成示例必需章节 | 4/8（Abstract、Introduction、Discussion、Conclusion 为 `[MISSING]`） | 8/8（缺失章节由材料原句抽取式补齐，标 `derived_extractive`） |
| 同段一好一坏初稿句 | 整段 hold，好句丢失 | 好句保留，坏句 `999 mAh/g because magic` 单独 hold |
| 初稿与来源重复句 | 可能重复 | 去重，优先来源句 |
|  manuscripts References | 原始 BibTeX | 渲染条目 + cited/not cited + DOI/缺字段 |
| PDF 图注 / DOCX 表 | 未捕获 | `figure_caption.pdf:p1:L1`、DOCX 表格行 |

`python3 scripts/selftest.py` 全部回归通过：合成修订/冲突、8/8 章节与 `verify_report.json` PASS、句级 hold、PDF 图注、DOCX 标题与表格、坏 `case.json`、无空行标题、比例/摩尔浓度、多引用、多 CSV、`--verify` 注入错误捕获。

未在平台正式案例上运行前，不声称新的平台分数；本地结果只证明上述确定性行为。
