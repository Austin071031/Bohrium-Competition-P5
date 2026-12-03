# CHANGELOG

## v1.1.0-补齐主产物

- 相对父版本 v1.0.1-打包修复（与 74063 字节同源），新写进主产物的行为只有一条：**起始稿里的原生表格（`a:tbl`）移植**。
  - `deck_plans` 捕获起始稿里 `<p:graphicFrame>` 内的 `<a:tbl>`，放进 `plan["tables"]`。
  - 新增 `transplant_tables`，把表格 graphicFrame 按 contain 放进模板页的图位，重新编号 `cNvPr` id，行、列、单元格数字原样保留，不压平为文本、不另画。
  - `place_images` 在图表移植之后调用 `transplant_tables`。
  - `selftest` 增加一个含原生表格的用例，断言 `a:tbl` 与表格内唯一数字 `0.427` 保留。
- 其余行为不变：主题/母版/版式字节继承、占位符原地替换、字号阶梯与溢出进备注、图片 contain/noChangeAspect、页脚日期页码保留、evidence_map 带 file:line、PDF/PNG 渲染与记录。
