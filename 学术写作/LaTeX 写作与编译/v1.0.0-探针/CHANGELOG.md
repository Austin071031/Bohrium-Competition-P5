# CHANGELOG

## v1.0.0-探针

本版本是 LaTeX 写作与编译的最小可运行骨架，不加期刊模板迁移、公式正斜体检查、表格重排、参考文献样式规范化或编译错误方向分类。

- 一条命令从 `/input/case.json` 解析材料路径，盘点 `.tex` / `.bib` / 模板文件，并把可编辑源码拷到 `/app/output/artifacts`。
- 主文件若缺少 `\end{document}` 只补这一行；PATH 上若有 TeX 引擎则做有界编译并保留日志，没有编译器就如实记录，不伪造 PDF。
- 在 `/app/output/result.json` 预填 `case_id`、`output_contract` 字段、目标产物、事实与来源映射、版本与边界、证据、运行状态和不确定性。
- 编译未验证或方向检查未做时，结果为诚实的 `partial`，并写明缺什么。
- 父版本：无。
