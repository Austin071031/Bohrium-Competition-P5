# v4.0.0-句级准入

父版本：`v3.0.0-准入闸门`（attempt 165919，65 / 100，scored/final）。

## 相对 v3 的改动

- **句级准入**：v3 以段落块为单位，段落里只要有一句新增数字、因果或缺失引用，整段被 hold；v4 拆到句子级，逐句决定 admit/hold，同一段落里的合规句子保留，违规句子单独列入 Evidence Map。这是本轮影响成稿完整性与保留率的主要修复。
- **去除重复句**：同一句同时出现在初稿与来源材料时，优先保留非初稿来源，另一条标 `deduplicate`，避免正文重复。
- **抽取式补齐缺章节**：v3 在材料未直接给 Abstract/Introduction/Discussion/Conclusion 时写 `[MISSING]`；v4 仅复用已 admit 的材料原句补齐（标 `derived_extractive`，保留 locator），仍缺才写 `[MISSING]`。v3 在锂电池合成示例上 4/8 章节，v4 为 8/8。
- **渲染参考文献**：不再把原始 BibTeX 贴进正文，改为作者-年份-标题-期刊-卷期-页码-DOI 列表，标注 `[cited]`/`[not cited in body]` 与缺失字段；解析 `\cite{}`、叙述式与括号多引用。
- **图表与 PDF**：整行 Figure/Table 图注按 `file:line` 或 `file:pN:Ln` 捕获；CSV 多表保持独立；DOCX 标题样式与表格从 `word/document.xml` 读取；正文引用缺失图表报 dangling。
- **可核验产物**：新增 `fact_source_map.json`、`evidence_map.json`、`citation_map.json`、`completeness.json`、`consistency_report.json`、`verify_report.json`，正文保留逐句 `<!-- S1 -->` 与 Evidence Map 表。
- **`--verify` 审计模式**：对 Agent 改写后的稿件逐句核查数字、引用、因果与缺章节，返回 PASS/FAIL 与退出码 0/1/2；SKILL.md 给出“默认构建 → 可选润色 → 必须 verify”的闭环。
- **异常处理**：坏 `case.json`、缺 `task.md`、空表、缺 `pdftotext`、图片/不支持类型均写入 gaps/uncertainty，仍产出 partial 结果，不崩溃。

## 本地验证

- `python3 scripts/selftest.py` → PASS all regression checks。
- 合成修订/冲突示例：180 mAh/g、因果句、未收录 Kim (2019) 被 hold；151 与 149 同时保留并标 `[CONFLICT]`；标题无空行、比例/摩尔浓度、多引用、多 CSV、纯文本标题回归通过。
- 合成方法-结果示例：8/8 必需章节、CSV 表、BibTeX 渲染引用、`verify_report.json` PASS。
- 句级准入回归：同段好句保留、坏句 `999 mAh/g because magic` 单独 hold，重复句去重。
- PDF 图注、DOCX 标题+表格、坏 case.json、`--verify` 注入错误捕获均通过。

## 已知边界

- 图片不做 OCR；扫描版 PDF 无文本层时明确记入 gap。
- 不判断引用是否语义支撑论断，只核条目存在、作者-年份可解析与 DOI 是否给出。
- 不替用户裁决冲突值。
- 抽取式 Discussion/Conclusion 可能复述结果句；SKILL.md 允许 Agent 润色，但润色稿必须通过 `--verify`。
