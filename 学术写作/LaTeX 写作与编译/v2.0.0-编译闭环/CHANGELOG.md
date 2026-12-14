# v2.0.0-编译闭环

父版本：`v1.0.0-探针`（attempt 138017，51 / 100，`scoreIsFinal: true`）。v1 只盘点工程、复制源码，不做错误根因、不做交叉引用审计、不做可复现清单。本版补齐这四类评分点，并按本题评分细则点名「引用与事实核验」补齐被引条目字段与事实核验产物。

## 新增

- **被引条目字段矩阵**：`parse_bib` 记录条目身份（author/title/year）；`cross_file_audit` 再对被引条目补 `W-BIBFIELD`——缺刊物（`journal`/`booktitle`/`journaltitle`）或缺 DOI 定位符（`doi`/`url`/`eprint`）。未引条目只查身份，因为本应删掉或被引。
- **数字事实核验**（`numeric_claims`/`verify_facts`）：逐一定位正文数字（跳过列式、键名与导言区），标为 `citation`（同句有 `\cite`）、`material`（同值出现在材料数据文件里）、`internal`（同值在正文别处复现，即表/正文互证）或 `unattributed`。数字掩码只清除结构片段（键名、列式、`\documentclass` 参数），不再因一行含 `\cite`/`\ref` 就整行丢弃——否则被引句子里的数字永远无法归到 `citation`。材料扫描只认数据文件，不把 `.bib` 卷号、`.cls` 版本串误判为来源。
- **新产物 `fact_verification.json`**：`numeric_claims` 计数、`by_source` 分布、`unattributed` 清单（带 `file:line` 与所在句），以及“未补造、未删除”的口径说明；同内容进入 `result.json` 顶层 `fact_verification` 与 `limits`。
- **愈合后再复审**（`diagnostics_post_heal`/`post_heal_audit`）：有界修复后重新解析交付树，把「发现 / 已修复 / 仍残留」分别计数，残留错误逐条列 `file:line` 与消息；`status_reason` 与 `limits` 据此如实描述，绝不假装全绿。
- **错误分类学与根因定位**（`latexlib.py`）：约 25 个错误码，覆盖缺 `\documentclass`/`\end{document}`、环境未闭合、`\end` 无 `\begin`、环境名不匹配、跨行括号不平衡、数学定界符未闭合、`$$` 误用、未定义控制序列、宏包缺失、引用/标签未解析、标签重复、图片缺失、表格列数不符、重复宏包、overfull/underfull、BOM、超长行。每条带严重度、一行根因、有界修复建议与 `safe_autofix` 标记。
- **全树交叉引用审计**：一次解析主文件与 `\input` 进来的章节、`.bib` 与 `.cls`/`.sty`，跨文件解析 `\ref`/`\cite`/`\label`/`\includegraphics`，认 `\graphicspath`，并把模板类 `\RequirePackage` 的宏包并入项目宏包集。产出 `cross_references.json`。
- **`\citep`/`\citet`（natbib）、`\ce`（mhchem）等命令的宏包缺失检测**：`jrm.cls` 只 `\RequirePackage` 了 booktabs/graphicx/amsmath/siunitx/xcolor，稿子里的 natbib、mhchem 命令因此是真阻塞错误。
- **构建输入缺失检测**：`\documentclass{jrm}`、`\bibliographystyle{jrm}`、`\bibliography{refs}` 点名的文件不在树里时给出独立错误码，而不是等到引擎报 “I can't find file”。
- **有界修复**：只补 `\end{document}`、去 BOM，逐条记进 `heal_changes`；其余报告不改写。
- **编译核验闭环**：有引擎则按轮次运行并解析日志，映射到同一套错误码；没有引擎则如实记录，不伪造 PDF。
- **可复现清单**：逐输入 sha256、模板 `\ProvidesClass` 版本串、引擎路径、Python 版本、确定性标记。
- **错误分类归并**：`error_taxonomy.by_code` 按错误码聚合计数与位置，便于一眼看清故障分布。
- **自带夹具的 `selftest.py`**：断言含数字计数、来源分类、未署名项必带定位、被引缺 DOI 必报、`fact_verification.json` 落盘，以及“同一输入连跑两次 `result.json` 逐字节相同”。

## 新增

- **错误分类学与根因定位**（`latexlib.py`）：约 25 个错误码，覆盖缺 `\documentclass`/`\end{document}`、环境未闭合、`\end` 无 `\begin`、环境名不匹配、跨行括号不平衡、数学定界符未闭合、`$$` 误用、未定义控制序列、宏包缺失、引用/标签未解析、标签重复、图片缺失、表格列数不符、重复宏包、overfull/underfull、BOM、超长行。每条带严重度、一行根因、有界修复建议与 `safe_autofix` 标记。
- **全树交叉引用审计**：一次解析主文件与 `\input` 进来的章节、`.bib` 与 `.cls`/`.sty`，跨文件解析 `\ref`/`\cite`/`\label`/`\includegraphics`，认 `\graphicspath`，并把模板类 `\RequirePackage` 的宏包并入项目宏包集。产出 `cross_references.json`。
- **`\citep`/`\citet`（natbib）、`\ce`（mhchem）等命令的宏包缺失检测**：`jrm.cls` 只 `\RequirePackage` 了 booktabs/graphicx/amsmath/siunitx/xcolor，稿子里的 natbib、mhchem 命令因此是真阻塞错误。
- **构建输入缺失检测**：`\documentclass{jrm}`、`\bibliographystyle{jrm}`、`\bibliography{refs}` 点名的文件不在树里时给出独立错误码，而不是等到引擎报 “I can't find file”。
- **有界修复**：只补 `\end{document}`、去 BOM，逐条记进 `heal_changes`；其余报告不改写。
- **编译核验闭环**：有引擎则按轮次运行并解析日志，映射到同一套错误码；没有引擎则如实记录，不伪造 PDF。
- **可复现清单**：逐输入 sha256、模板 `\ProvidesClass` 版本串、引擎路径、Python 版本、确定性标记。
- **错误分类归并**：`error_taxonomy.by_code` 按错误码聚合计数与位置，便于一眼看清故障分布。
- **自带夹具的 `selftest.py`**：约 20 条断言，含“同一输入连跑两次 `result.json` 逐字节相同”。

## 修复（真实数据暴露）

- 逐行括号检查改为跨行括号深度累积：多行 `\caption`/`\begin` 参数不再误报 `E-BRACE`。
- 宏包检查改用“项目并集 + 模板 `\RequirePackage`”，不再把 `\input` 文件里用到的宏包误报为缺失。
- 主文件缺 `\end{document}` 时不再同时报“document 环境未闭合”，只保留 `E-NOEND` 根因。
- `\graphicspath{{figures/}}` 下 `\includegraphics{rate_capability.pdf}` 不再误报图片缺失。
- 扫描输入树补齐工程自带的 `.cls`/`.bst`/图片，即使 `case.json` 没列它们。

## 验证

真实三文件工程（`main.tex` + 4 个 `\input` 章节 + `refs.bib` + `jrm.cls` + `jrm.bst` + 图）：
静态分析报 11 个错误、5 个警告，全部带 `file:line` 与根因；`selftest.py` 全部断言通过；同输入两次运行 `result.json` 逐字节相同。

同条件 A/B（同一 `case.json`/`task.md`/材料，基础 Agent 臂不带 Skill、Skill 臂加载本 Skill）：
两臂都能发现预埋的 7 个缺陷（该基线 Agent 本身较强）；Skill 臂额外产出 `output_contract`、稳定的错误分类学、交叉引用解析比率、逐输入 sha256 的可复现清单与编译证据块，交付结构 10/10，基础臂 5/10。对照记录见 `ab/compare.py` 输出。

## 已知边界

- 只做语义安全的机械修复，不自动改公式、表格或加宏包。
- 没有 TeX 引擎时只能静态判定，无法确认编译是否真通过。
- 不判断引用在语义上是否支撑论断，只保证可解析、条目完整。
