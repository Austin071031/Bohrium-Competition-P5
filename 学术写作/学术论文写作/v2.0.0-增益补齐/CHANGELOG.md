# v2.0.0-增益补齐

父版本：`v1.0.0-探针`（attempt 138086，55.6667 / 100，`scoreIsFinal: true`）。

## 新增

- **抽取式补齐必需章节**：模板点名但材料没直接覆盖的 `Abstract` / `Introduction` / `Discussion` / `Conclusion`，从 Methods/Results 里按信号词选句，**逐句原样复用**并保留 `file:line`，绝不改写、不补造。真实案例从 4/8 章节提到 8/8，零 `[MISSING]`。
- **`citation_map.json`**：逐句解析括号式 `(Author, Year)`、叙述式 `Author (Year)`、`\cite{key}`，把每条文内引用解析到 BibTeX 条目，输出条目作者、年份、期刊、卷期、页码、DOI 与 `entry_complete`。
- **引用审计**：解析不到条目记 `dangling_citation`；条目从未被正文引用记 `orphan_reference`；定量句无引用记 `numeric_claim_without_citation`。
- **`completeness.json`**：必需 vs 实有章节、每章填充方式（`verbatim` / `derived_extractive` / `rendered` / `missing`）、图表清单、被引/总文献数、声明字段齐备情况。
- **`consistency_report.json`**：每个结果数值标注依据（`table cell` / `stated statistic in source sentence` / `unmatched`），并汇总数值冲突、图表引用悬空、文献缺字段、未展开缩写。
- **渲染参考文献表**：作者-年份-标题-期刊-卷期-页码-DOI，每条标 `[cited]` 或 `[not cited in body]`，缺字段就地标注。
- **论断—引用对照表**写进 `manuscript.md`，读者可直接逐条核验引用是否支撑该句。

## 修复（真实数据暴露）

- 表格行不再混进正文段落，只进「Figures and Tables」。
- 模板未命名的小标题（如 `Limitations`）不再被上一章节吞掉，保真保留在「Notes Kept From The Materials」。
- CSV 分隔符嗅探：真实 UCI Wine Quality 用 `;`，v1 会整行读成单列。
- `pH` 不再被误判为未展开缩写。
- 段落跨行不再把句子从中间截断。

## 验证

真实数据：UCI Wine Quality 红葡萄酒 `winequality-red.csv` 前 30 行（原样），Crossref 真实文献元数据。脚本 `status=success`、章节 8/8、数值可追溯 13/14、引用绑定 3/3 解析到真实 DOI。

同条件 A/B：基础 Agent 与加载本 Skill 的 Agent 使用相同 `case.json`、`task.md` 与 `materials/`，对照记录见 `examples/ab-report.md`。

## 已知边界

- 只核验引用可解析与条目完整，不判断语义支撑强度。
- 不 OCR，不解析图片。
- 不裁决数值冲突。
