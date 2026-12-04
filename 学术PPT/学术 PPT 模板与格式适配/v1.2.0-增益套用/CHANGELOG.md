# CHANGELOG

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
