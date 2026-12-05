# CHANGELOG

## v1.3.0-内容编译

- 主线：把内容层交给运行时模型，脚本只做模板编译与核验，保留自动兜底地板。代码父本 v1.2.0-增益套用（attempt 140602，61），评分父本 v1.1.0-补齐主产物（attempt 140040，62.3333）。
- **新增 `prepare`**：`collect_sources` 抽全部材料（pdftotext `-layout` 全部页；无文本层→tesseract OCR 全部页，限时 ≤120 秒，超时记 limits/uncertainty，来源标 `ocr-all-pages`）；写 `work/source_text.md`（每文件 `## relpath` + `[[page N]]` 全文）、`work/inventory.json`（case_id/brief/bounds/output_contract_keys/template{path,sha256,theme_fonts,theme_colors,layouts}/starting_deck{path,slides_summary}/sentences/figures/gaps）、`work/corpus.txt`；**立即调用自动 deliver 落盘完整兜底 deck.pptx + 全部记录 + result.json（content_mode=autopilot）**，退出 0。
- **新增 `compile --plan`**：按 `schemas/slide_plan.schema.json` 与七道守卫校验（case_id/语言、页数 bounds、title→close 覆盖、数字逐字在语料、证据 quote 子串解析到 inventory 句、行内数字⊆证据数字、figure_refs⊆图号注册表且引用↔放置一致）。任一 error→写 check_report.json、不覆盖已有 deck/result、退出码 2。全过→计划映射成引擎 plan（role/title/lines/notes/evidence/images/charts/tables），`apply_template` 字节忠实编译，行距→字号阶梯，只有物理放不下的行才进备注，标题对齐，导出 PDF/PNG，batch_checks，图号注册表核验，逐页 coverage，pdffonts 字体替换检测；写全部记录 + result.json（content_mode=model-plan、plan_validation={passed,iterations,checks}、figure_registry 摘要），复制 deck.base.pptx，退出 0。
- **删除 `cap_page_lines` 及 deliver 中的调用**（已证减分：62.3333→61）。brief（audience/minutes/slide_count_requested）仍实测写入 slides.json/result.json/inventory.json，只作记录与设计参考，不再据此删行/移行；`lines_per_slide_cap` 字段移除。
- **放宽 contiguous source text 约束**：模型计划页上文字可以是忠实转述的主张；每个数字逐字来自材料，每条主张挂 inventory 证据，转述不改事实、不把相关改因果。引擎对模型计划不再强制子串匹配，改由 compile 校验计划自带证据。
- **图号注册表**：`build_figure_registry` 按材料出现顺序编 图1..图N（en Fig1..FigN），起始稿媒体/图表/表格纳入；compile 把 figure_refs 解析成图片/图表/表格放置，evidence_map 记图→source_locator，check_report 标 figure_mismatch。
- **OCR 全页**：扫描 PDF 不再只前 3 页；来源与不确定如实记录。
- **导出字体替换检测**：render_previews 调 pdffonts（若有）列导出 PDF 实际字体，写 render_report.fonts_in_pdf；与主题 Latin 字体比对，替换写 font_substituted warning。
- **finalize**：保留数字守卫还原；重盖 result 状态与诚实 content_mode（compiled deck 在→model-plan；有计划尝试但兜底为最终→autopilot-fallback；从未尝试→autopilot）。
- **确定性编译**：write_zip 固定时间戳（1980-01-01）与外部属性，同计划同 deck 字节，支撑三重复收敛。
- **selftest 新增**：计划校验拒绝编造数字/未解析证据/图号错位（退出 2 且 deck/result 不覆盖）；compile 从夹具计划产出主张标题；无计划时 run 兜底与 prepare 兜底字节一致；brief 夹具 6 分钟/8 页/科普一页 4 行全留页上（收束已删）。原有断言全保留。
- 保留 v1.2.0 的行距阶梯与同版式标题对齐；保留全部引擎不变量（主题/母版/版式字节、contain/noChangeAspect、表格/图表移植、页脚日期页码、字号下限、后备框、先 pptx 后导出、导出失败 partial 退出 0、数字守卫、契约字段）。
- 文档：SKILL.md 改编号工作流 + 内联 EXAMPLE 计划样例 + 预算纪律（≤12 请求、修复 ≤2 轮）；新增 references/plan-authoring.md、schemas/slide_plan.schema.json；README 补模板准备规范/参数含义/导出设置/字体要求/失败处理/限制维护/自查；examples/mini 增 slide_plan.json（EXAMPLE ONLY）。

## v1.2.0-增益套用

- 相对父版本 v1.1.0-补齐主产物（attempt 140040，62.3333），本份只做三处会改变 `deck.pptx` 正文/行距/标题坐标的行为，方向对准题面「使用增益」「创新增益」两格：
  1. **听众与时长收束页内行数**：新增 `brief_of` 从 `case.json`/`task.md` 读 `audience`/`listeners`/`minutes`/`duration` 及「N 分钟/听众/组会/同行/科普」。有分钟和页数时，每页正文行数上限为 `max(2, min(6, round(分钟/页数*2)))`；科普/非专业/public 再减 1（下限 2），组会/同行/expert 用原上限。新增 `cap_page_lines` 在 `cap_plans` 之后、套模板之前，把超上限的行原样移入该页备注，不删、不改写、不新造句子。无分钟且无听众时不收束。
  2. **先收行距再降字号**：`text_fits` 增加行高系数参数；`fit_lines` 改为先保持原字号按 1.35→1.20→1.05 试行距，仍放不下再走 90%/80% 字号，字号下限不变。选中的行距写入段落 `a:lnSpc`（`spcPct`），不只改估算函数。`change_log.json` 在 `font_steps` 旁增加 `spacing_steps`（形状、from、to）。
  3. **同一版式标题纵坐标对齐**：新增 `align_titles`，在写出 pptx 之前把同一版式上漂移 >20000 EMU 的标题 `y` 收到该版式标题占位符的 `y`，只改幻灯片形状，不动母版/版式/主题；对齐后超出页面就放弃并记入 `change_log.json`，无漂移记 `title_align: []`。
- 记录性增强：`slides.json` 与 `result.json` 写入实测 `brief`；`render_report.json` 增加 `pages[]`（slide_index、可见词覆盖比例、缺失词≤8、PNG 是否存在），实测非评分。
- 其余行为不变：主题/母版/版式字节继承、占位符原地替换、字号下限（标题 20pt/正文 14pt）、溢出进备注、图片 contain/noChangeAspect、原生表格移植、页脚日期页码保留、evidence_map 带 file:line、PDF/PNG 渲染与记录、先写 pptx 再导出、导出失败 status=partial 且退出码 0。
- 第四期六个单点（页码、空白模板、占位符、图片继承、媒体防撞、POTX）与「只移植表格」不并进本份。

## v1.1.0-补齐主产物

- 相对父版本 v1.0.1-打包修复（与 74063 字节同源），新写进主产物的行为只有一条：**起始稿里的原生表格（`a:tbl`）移植**。
  - `deck_plans` 捕获起始稿里 `<p:graphicFrame>` 内的 `<a:tbl>`，放进 `plan["tables"]`。
  - 新增 `transplant_tables`，把表格 graphicFrame 按 contain 放进模板页的图位，重新编号 `cNvPr` id，行、列、单元格数字原样保留，不压平为文本、不另画。
  - `place_images` 在图表移植之后调用 `transplant_tables`。
  - `selftest` 增加一个含原生表格的用例，断言 `a:tbl` 与表格内唯一数字 `0.427` 保留。
- 其余行为不变：主题/母版/版式字节继承、占位符原地替换、字号阶梯与溢出进备注、图片 contain/noChangeAspect、页脚日期页码保留、evidence_map 带 file:line、PDF/PNG 渲染与记录。
