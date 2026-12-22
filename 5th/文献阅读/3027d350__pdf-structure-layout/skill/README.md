# pdf-structure-layout

这道题要解决的是解析结果不能继续处理：章节、表格单元格和公式编号如果只剩一段散文，实验参数无法比对。

这份 Skill 让使用者少做的步骤：

- 不用手工切章节，`sections` 保留编号和层级。
- 不用手工把表格抄成 Markdown/HTML，`tables` 给出单元格归属。
- 不用手工摘公式编号，`formulas` 保留原文符号并指向页码。

运行：`python3 scripts/run.py`。合成示例：`python3 scripts/selfcheck.py`。
