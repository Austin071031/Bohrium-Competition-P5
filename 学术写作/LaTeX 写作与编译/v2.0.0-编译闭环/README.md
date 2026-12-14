# latex-compile-loop（v2.0.0-编译闭环）

LaTeX 写作与编译的可运行 Skill。给 Agent 一条命令，做**静态全树分析 → 有界修复 → 编译核验闭环 → 契约预填**，把每个阻塞错误定位到 `file:line` 与根因，交付可编辑源码树和 `/app/output/result.json`。

父版本 `v1.0.0-探针`（attempt 138017，51 / 100，`scoreIsFinal: true`）。v1 只盘点工程、复制源码，不做错误根因、不做交叉引用审计、不做可复现清单。本版补齐这四类评分点。

## 适用

输入是 `/input/case.json`、`/input/task.md` 以及案例里的 `.tex` / `.bib` / `.cls` / `.sty` / 图片。不要用领域标签编造正文、数字或文献；不要相信 `.tex` 里的注释声明，要读实际文件。

## 调用

技能安装目录一般为 `/skills/weekly-skill`。

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /input --work /app/work --output /app/output
```

本地夹具把三个目录换成对应路径即可。命令退出码 0 且写出 `result.json` 即为主产物落盘。没有 TeX 引擎时仍做静态分析，`status` 为诚实的 `partial`，并写明编译未验证。

自检（自带临时夹具，不需要正式案例，不需要引擎）：

```bash
python3 /skills/weekly-skill/scripts/selftest.py
```

## 为什么是根因，而不是第一条报错

TeX 日志停在第一条致命错误，却常把根因藏起来：缺一个 `\end{document}` 会报“environment document ended by \end{document}”；多行 `\caption` 里少一个 `}` 会报“File ended while scanning use of \caption”；4 列表格里出现 3 个单元格的行会报“Extra alignment tab has been changed to \cr”。本 Skill 从两处独立取证再合并：

1. **静态全树分析**（`latexlib.py`）——负责*根因*：环境栈、跨行括号深度、数学定界符、表格行/列计数、跨文件引用。它指出缺陷在哪个文件的哪一行，而日志很少给。
2. **引擎日志解析**（`parse_compile_log`）——负责*引擎实际所见*，映射到同一套错误码，二者对得上。

产出是一张 `error_taxonomy`，每个发现一个稳定错误码、严重度、一行根因、一个有界修复建议，而不是一条报错链。

## 方法

1. 分类案例：读 `case.json` 与 `task.md`，解析材料路径（文件或目录），找不到再扫输入树；主文件优先取含 `\documentclass` 的 `.tex`（名为 `main`/`paper`/`ms` 者优先）。
2. 解析全树：逐文件建立结构模型——导言区、`\usepackage`、`\begin`/`\end` 栈、跨行括号深度、数学定界符、`\label`/`\ref`/`\cite`/`\includegraphics`、表格列式。
3. 跨文件审计：`\ref` 无 `\label`、`\label` 重复、`\cite` 无 `.bib` 条目、条目从未被引、文献缺 author/title/year，以及**被引条目**缺刊物/DOI、`\includegraphics` 文件不存在（认 `\graphicspath`）、命令所需宏包既不在项目也不在模板类里加载（读 `.cls`/`.sty` 的 `\RequirePackage`）、表格行单元格数与列式不符、`\documentclass`/`\bibliographystyle`/`\bibliography` 点名的文件不在树里。
4. 事实与引用核验：定位正文里每个数字，标为 `citation`（同句有 `\cite`）、`material`（同值出现在材料文件里）、`internal`（同值在正文别处复现，即表/正文互证）或 `unattributed`（其余）；被引条目的刊物/DOI 缺失单列。不补造来源，缺口留给人核对。有界修复后再复审一次治愈后的源码树，把「已修复 / 仍残留」分别计数并逐条列 `file:line`（`post_heal_audit`、`diagnostics_post_heal`）。
5. 有界修复（`bounded_heal`）：只在 artifacts 副本里做语义安全的修复——补 `\end{document}`、去 UTF-8 BOM。其余全部报告，不静默改写。不擅自加宏包、改公式、重排表格。
6. 编译核验闭环（`run_engine`）：有引擎就按引擎所需轮次运行（`pdflatex`/`xelatex` 两遍，`tectonic` 一遍），记录每轮命令与退出码，解析日志，把 PDF 与 `compile.log` 收进 artifacts。没有引擎就如实说明，绝不伪造 PDF 或编译结果。
7. 契约预填，再交付核验（JSON 可解析、必填字段齐全、`target_artifact.main_tex` 确实在盘上），然后落盘。

## 产物

| 文件 | 含义 |
| --- | --- |
| `/app/output/result.json` | `case_id`、全部 `output_contract` 字段、`status`、`sources`、`uncertainty`、`change_records`、`diagnostics`、`diagnostics_post_heal`、`post_heal_audit`、`error_taxonomy`、`cross_references`、`fact_verification`、`compile`、`reproducibility_manifest` |
| `/app/output/diagnostics.json` | 扁平诊断表，每条含错误码、严重度、`file:line`、根因、有界修复 |
| `/app/output/cross_references.json` | 标签、未解析引用、未解析引用键、孤儿文献条目、解析比率 |
| `/app/output/fact_verification.json` | 每个数字的定位与来源分类（`citation`/`material`/`internal`/`unattributed`） |
| `/app/output/reproducibility.json` | 逐输入 sha256、模板类版本、引擎路径、Python 版本、确定性标记 |
| `/app/output/artifacts/` | 可编辑工程树（主文件 + 章节 + `.bib` + 类文件），相对布局保留；跑过引擎时附 `compile.log` 与 PDF |

## 边界

- 只做语义安全的机械修复；其余进 `version_boundary.human_confirmation` 与 `uncertainty`。
- `success` 需要真实引擎产出 PDF 且无剩余阻塞错误；否则 `partial`，无 LaTeX 源码时 `refused`。
- 技能包不携带 TeX 发行版。缺引擎、编译失败、缺类文件或字体时如实记录，不伪造 PDF。
- 案例未给出的数值、DOI、作者列表不补造，只在 `limits` 与 `uncertainty` 里标注。

## 文件

- `SKILL.md`：英文说明与调用方式（frontmatter `name` 为 `latex-compile-loop`）
- `scripts/run.py`：六段管线
- `scripts/latexlib.py`：静态分析器与错误分类学
- `scripts/selftest.py`：自带夹具的断言自检
- `references/audit-rules.md`：错误码含义、状态判定、修复白名单与失败处置
- `assets/checklist.md`：交付前核验清单
- `examples/`：示意输入与输出（非正式案例）
