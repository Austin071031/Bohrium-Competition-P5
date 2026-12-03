# CHANGELOG

## v1.0.0-初版

- 首份初版：新建 `SKILL.md`（英文，frontmatter `name: scientific-data-cleaning`）与 `scripts/run.py`。
- 一条运行命令 `python3 "$SKILL/scripts/run.py"` 完成五段职责：分类（BOM/编码/分隔符/材料定位）、有界机械修复（缺失值分类不填补、单位别名与换算、科学计数法与千位分隔符、日期归一、越界打标、主键去重）、交付核验（报告数字从清洗表重算）、契约预填（`case_id` + 全部 `output_contract` 字段，未知字段 `null` 并标 `draft`）、单命令收口。
- 自带 `examples/minimal/` 示例夹具（BOM + CRLF、latin-1 乱码单位、`-999`/空格/`未检测` 缺失、真值 0、科学计数法、千位分隔符、`mg/L`→`μg/L` 换算、越界值、精确与近似重复行），本地跑通并产出 `result.json`。
- 输出 `cleaned_table.csv`、`quality_report.json`/`.md`、`change_log.json`、`rules_applied.json`、`result.json`，证据带 `file:line`。
