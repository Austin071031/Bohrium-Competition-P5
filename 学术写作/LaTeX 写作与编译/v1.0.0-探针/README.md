# latex-write-compile（v1.0.0-探针）

LaTeX 写作与编译的最小可运行骨架。给 Agent 一条命令，盘点输入中的 TeX 工程，把可编辑源码拷到 `/app/output/artifacts`，若环境里有编译器则做有界编译，并预填带 `case_id`、`output_contract` 字段、事实来源映射和运行状态的 `/app/output/result.json`。

## 适用

输入是 `/input/case.json`、`/input/task.md` 以及案例里的 `.tex` / `.bib` / 模板文件。不要用领域标签编造正文、数字或文献。本探针不加期刊模板迁移、公式正斜体检查、表格重排、参考文献样式规范化，也不做编译错误方向分类。

## 调用

技能安装目录一般为 `/skills/weekly-skill`。

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --case /input/case.json \
  --input-root /input \
  --work /app/work \
  --output /app/output/result.json
```

本地夹具把 `/input`、`/app/work`、`/app/output` 换成对应目录即可。命令退出码 0 且写出 `result.json` 即为主产物落盘。源码已交付但编译未验证时，`status` 为 `partial`，并在 `limits` 里说明缺什么。

## 方法

1. 分类：解析 `case.json` 中的材料路径，找不到时再扫描输入目录里的 `.tex`，然后是 `.bib` / `.cls` / `.sty` / `.bst`。主文件优先取含 `\documentclass` 的 `.tex`。
2. 有界机械修复：把工程拷到工作目录和 `artifacts`。主文件若缺少 `\end{document}` 只补这一行。不擅自加宏包、改公式或迁模板。PATH 上若有 `latexmk` / `pdflatex` / `xelatex` / `lualatex` 就做有界编译并保留日志；没有编译器就如实记录。
3. 契约预填：写入题面要求的输入标识、目标产物、事实与来源映射、版本与边界、证据、运行状态；案例 `output_contract` 里多出来的字段标 `draft`。
4. 交付核验：检查必填字段和 JSON，然后落盘。
5. 一条运行命令：即上面的 `run.py`。

## 限制

- 技能包不携带 TeX 发行版。缺编译器、编译失败、缺类文件或字体时，不伪造 PDF。
- 数字、引用键和标签只从给定文件抽取，并带 `file:line`。材料缺口写入 `uncertainty` 或 `limits`，不补造科学数据。
- 下面的示意输出只作接口示例，不是正式案例答案。

## 最小调用示例（示例，非正式案例）

输入：`case.json` 中 `case_id` 为 `fixture-probe-001`，材料为 `main.tex` 与 `refs.bib`，任务是整理为可编辑源码并尝试编译。

调用：上述 `run.py` 命令。

示意输出（节选，示例）：`status` 为 `partial`；`target_artifact.main_tex` 指向 `artifacts/main.tex`；`fact_source_map` 列出源码中的数值与 `\cite` 键；若环境没有 TeX 引擎，`limits` 写明编译未验证。完整模板适配和错误修复不在本探针范围内。

## 文件

- `SKILL.md`：英文说明与调用方式（frontmatter `name` 为 `latex-write-compile`）
- `scripts/run.py`：上述五段职责
- 本 README：中文使用说明
