# v1.4.0-保真主线（模板继承 + 逐字原文主线）

学术PPT模板与格式适配，Skill `academic-ppt-template`。底稿是评分/代码父本 **v1.1.0-补齐主产物**（attempt 140040，第五期最高终分 62.3333）。本版唯一改变 deck 内容的地方是**保真叙事重组**：句子按材料原文顺序排列，按目标页数均分，标题逐字取自原文，消灭空壳补页；其余引擎行为与父本一致。

## 目录

| 文件 | 说明 |
|---|---|
| `SKILL.md` | 技能本体（三步工作流；不需要 Agent 起草内容） |
| `scripts/adapt_deck.py` | `run` / `finalize` / `selftest` |
| `references/layout-rules.md` | 继承、文字、图表与分页规则 |
| `schemas/result.schema.json` | `result.json` 字段 |
| `examples/mini/` | 合成示例，标明 EXAMPLE ONLY，不得写入真实 deck |
| `skill-dependencies.json` | Python ≥ 3.9，无第三方包 |
| `CHANGELOG.md` | 本版变更 |
| `SUBMISSION.md` | 覆盖表与出分卡 |

## 使用

```bash
python3 scripts/adapt_deck.py run --input /input --work /app/work --output /app/output
python3 scripts/adapt_deck.py selftest
```

## 模板准备与参数

- 模板是真实的 pptx：有母版、版式与 `p:sldSz`。脚本只用模板自己的主题/母版/版式字节，不重写它们。
- `case.json` 可用字段：`case_id`、`language`（zh/en）、`title`、`authors`/`venue`/`year`、`template`、`starting_deck`、`slide_count`/`min_slides`/`max_slides`、`audience`、`minutes`、`output_contract`。
- 页数：`slide_count`（exact）优先；只有 `max_slides` 时取不超过材料句数的 max；都没有时按 3 句/页自然页数。`task.md` 里的「保持 N 页」「N-M 页」「不超过 N」也会被读取。

## 导出设置

先写 `deck.pptx` 与 `result.json`，再尽力导出 `deck.pdf` 与 `preview-*.png`（`soffice` + `pdftoppm`）。导出失败只把原因写进 `limits`，退出码仍为 0，`status=partial`。

## 字体要求

字号阶梯 100% → 90% → 80%，标题下限 20pt、正文下限 14pt，放不下的行进备注。主题字体缺失会在 `render_report.json` 与 `uncertainty` 里记录，文件仍写主题字体名。

## 限制与维护

- Python 3.9+ 与标准库足够写 pptx；`pdftotext`/`soffice`/`pdftoppm`/`fc-list`/`tesseract` 为可选导出与抽取工具。
- 扫描 PDF 无文本层时走 OCR（前 3 页）；没有 `tesseract` 就如实留空，不编造 OCR 文本。
- 维护入口：`scripts/adapt_deck.py` 的 `plans_from_sources`（分页与标题）、`fill_slide`（字号与溢出）、`place_images`/`transplant_tables`（图表）、`selftest`（回归）。
