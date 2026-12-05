# v1.3.0-内容编译（模型写计划 + 脚本编译模板 + 自动兜底地板）

学术 PPT 模板与格式适配，Skill `academic-ppt-template`。代码父本 v1.2.0-增益套用（attempt 140602），评分父本 v1.1.0-补齐主产物（attempt 140040，第五期最高终分 62.3333）。本版第一次改动评委真正比较的**内容层**：

1. **内容编译层**——`prepare` 抽取全部材料并立即落盘完整兜底整册；Agent 读真实材料写 `slide_plan.json`（页级主张标题、主线、证据、图号引用、讲解备注）；`compile` 按 schema + 七道守卫校验计划，通过后字节忠实地编译进模板。计划被拒（退出码 2）不覆盖兜底产物。
2. **删除行数收束**——v1.2.0 的 `cap_page_lines`（按分钟/页数/听众把放得下的行赶进备注）已删除。brief 仍实测记录，只作设计参考。只有物理放不下的行才进备注。
3. **保留版式增益**——行距先于字号阶梯（1.35→1.20→1.05 写 `a:lnSpc`，再 90%/80%，下限标题 20pt/正文 14pt）与同版式标题纵坐标对齐（漂移 >20000 EMU 才收）原样保留。
4. **图号注册表**——材料出现顺序编 图1..图N（en Fig1..FigN），起始稿媒体/图表/表格纳入；引用↔放置同源，修「图号与正文引用错位」。
5. **OCR 全页 + 导出字体检测**——扫描 PDF 全页 OCR（≤120 秒，超时如实记录）；`pdffonts`（若有）实测导出 PDF 字体，替换写 `render_report.fonts_in_pdf` 与 warning。

守成不变量（父本已做对）：主题/母版/版式/`p:sldSz` 字节继承、占位符原地替换、图片 contain/`noChangeAspect`、SVG 引用不光栅化、原生表格/图表原样移植、页脚日期页码不动、缺正文占位符→主题字体+高对比色对后备框、数字逐字守卫、先写 pptx 再尽力导出、导出失败 `status=partial` 退出码 0、`result.json` 带 case_id 与全部 output_contract 字段。

## 目录

| 文件 | 说明 |
|---|---|
| `SKILL.md` | 技能本体：编号工作流、死命令、内联 EXAMPLE 计划样例、预算纪律 |
| `scripts/adapt_deck.py` | `prepare` / `compile` / `run` / `finalize` / `selftest`，Python ≥ 3.9 标准库，零第三方依赖 |
| `references/layout-rules.md` | 继承、行距/字号阶梯、标题对齐、contain、后备框对比色、内容编译守卫 |
| `references/plan-authoring.md` | 可复用的计划写作指南：主张标题、证据规则、图号引用、主线模板、听众适配 |
| `schemas/slide_plan.schema.json` | Agent 计划的 JSON Schema |
| `schemas/result.schema.json` | `result.json` 字段（含 content_mode / plan_validation / figure_registry） |
| `examples/mini/` | 合成示例（case/task/materials/slide_plan），标明 EXAMPLE ONLY，不得写入真实 deck |
| `skill-dependencies.json` | Python ≥ 3.9，无第三方包；可选外部命令清单 |
| `CHANGELOG.md` | 本版变更 |
| `SUBMISSION.md` | 覆盖表、夹具退出码、归因表与出分卡 |

## 完整调用步骤

```bash
ROOT=/skills/weekly-skill   # 其次 /app/submission，其次本文件目录
# 1. 抽取材料 + 立即落盘兜底整册（early partial deliverable）
python3 "$ROOT/scripts/adapt_deck.py" prepare --input /input --work /app/work --output /app/output
# 2. Agent 读 /app/work/source_text.md 与 inventory.json，写 /app/work/slide_plan.json（见 SKILL.md 第 3 步）
# 3. 校验并编译计划；退出码 2 = 计划被拒（读 check_report.json 修计划，最多 2 轮）
python3 "$ROOT/scripts/adapt_deck.py" compile --plan /app/work/slide_plan.json --input /input --work /app/work --output /app/output
# 4. 数字守卫复核 + 盖诚实状态
python3 "$ROOT/scripts/adapt_deck.py" finalize --input /input --work /app/work --output /app/output
# 自动兜底（不写计划时等价于 prepare 的 deck）：
python3 "$ROOT/scripts/adapt_deck.py" run --input /input --work /app/work --output /app/output
# 自查（临时夹具，非竞赛案例）：
python3 "$ROOT/scripts/adapt_deck.py" selftest
```

### 参数含义

| 参数 | 含义 |
|---|---|
| `--input` | 案例目录（默认探测 /input、/app/input、input），含 `case.json`、`task.md`、材料、模板/起始稿 |
| `--work` | 工作目录（默认 /app/work）：source_text.md、inventory.json、corpus.txt、slide_plan.json、deck.base.pptx、compile_attempts.json |
| `--output` | 产物目录（默认 /app/output）：deck.pptx、result.json、slides.json、evidence_map.json、speaker_notes.md、template_report.json、change_log.json、render_report.json、check_report.json，能导出再写 deck.pdf、preview-*.png |
| `--plan` | 仅 compile：Agent 写好的 slide_plan.json 路径 |

## 模板准备规范

- 模板是**真实母版/版式**的可编辑 `.pptx`（或 `.potx`）：含 `ppt/slideMasters/`、`ppt/slideLayouts/`、`ppt/theme/`，版式带 title/body/picture 占位符。脚本从模板包出发克隆最近版式的样页，主题/母版/版式字节不改。
- `case.json` 用 `template`/`template_path` 指名模板；未指名时按占位符比例与文件名启发式选择并记录。`starting_deck`/`draft` 指名起始稿（需要改编时提供）。
- 主题字体：Latin 与 East Asian 分开声明（`a:latin`/`a:ea`）。后备文本框分别使用两者；颜色取主题色对中对比度更高者（dk1/lt1、dk2/lt1、lt1/dk1、dk1/lt2）。
- 页脚/日期/页码占位符每页保留不动。

## 导出设置与字体要求

- 导出链：`soffice`/`libreoffice --headless --convert-to pdf`（180 秒超时）→ `pdftotext -layout` 取文本层 → `pdftoppm -png -r 72` 出逐页预览（≤30 页）→ `pdffonts`（若有）列实际嵌入字体。
- 字体检测：`fc-list <name> family` 查主题字体是否安装；未安装写 warning（文件仍写主题字体名）。导出后 `render_report.fonts_in_pdf` 与主题 Latin 字体比对，替换写 `font_substituted` warning。
- 环境缺任一工具：pptx 照写，`limits`/`render_report.error` 记原因，退出码不变。

## 失败处理

| 情况 | 处置 |
|---|---|
| 计划校验失败 | `check_report.json` errors 明细，退出码 2，兜底 deck/result 不覆盖；修计划重 compile ≤2 轮 |
| 缺模板 | 内置后备版式整册，`limits` 记「没有模板文件」，status=partial，退出 0 |
| 缺版式/占位符 | 克隆样页+从版式补占位符；缺正文占位符→后备文本框（主题字体+高对比色对） |
| 扫描 PDF | 全页 OCR ≤120 秒；超时记 `ocr-all-pages-timeout(n/m)` 与 uncertainty；无 tesseract 则如实记缺口，不编文字 |
| 图文件缺失/SVG | 引用保留、记 limits，不另画、不光栅化 |
| 导出失败 | status=partial、limits 记原因、退出 0 |
| 手改 deck 出现材料外数字 | finalize 还原 deck.base.pptx，status=partial |
| 预算不足 | 保留兜底 deck，finalize 盖诚实 content_mode=autopilot / autopilot-fallback |

## 限制与维护

- 内容质量取决于 Agent 计划；脚本只校验可证伪守卫（数字/证据/图号/页数/角色），不评审科学正确性。
- 自动兜底仍是「角色分桶 + 每 3 句一页」的机械内容，只作地板，不作质量主张。
- OCR 文字可能有识别误差，逐字数字守卫以 OCR 结果为准时需在 uncertainty 里说明（已自动记录）。
- 维护：改引擎先跑 `selftest`（父本与新版都必须退出 0）；改守卫同步更新 `schemas/slide_plan.schema.json` 与 `references/plan-authoring.md`；版式规则改动同步 `references/layout-rules.md`。
- 自查方法：`template_report.json.inherited`（字节继承）、`check_report.json.counts.errors`、`render_report.json.pages[]`（逐页覆盖）、`result.json.content_mode/plan_validation`。

## 生态复用

`references/plan-authoring.md`（证据约束的计划写作规则）、`schemas/*.json`（计划/结果契约）、`references/layout-rules.md`（行距/字号/对齐/contain 规则）、`scripts/adapt_deck.py` 的校验与编译函数均可独立复用；`examples/mini/` 提供最小接口示例（EXAMPLE ONLY）。