# latex-template-heal（v2.2.0-模板宏包自愈）

LaTeX 写作与编译的可运行 Skill。给 Agent 一条命令：**全树诊断 → 宏包依赖序与模板自愈 → 自适应编译核验 → 复现清单与残留清单**。

父版本 `v2.0.0-编译闭环`（attempt 162721，63.6667 / 100）。同期的 `v2.1.0-编译收敛`（54.6667）方向已废弃：它的任务必填项硬报错、无条件 bibtex 回合和过严的公式检查造成了回退。本版换方向，只做高确定性的模板/宏包修复与编译闭环。

## 本版新增（相对 v2.0.0）

1. **宏包加载顺序冲突**：`E-PKG-ORDER` 检测 `xcolor`→`tikz`、`amsmath`→`amssymb`、`hyperref`→`cleveref` 等次序颠倒；有界修复把整行 `\usepackage` 前移（不改选项）。
2. **缺宏包自动注入**：`E-PKG-MISSING` 从只报升级为按安全顺序注入（`xcolor`/`graphicx`/`amsmath`/`amssymb`/`booktabs`/`siunitx`/`natbib`/`mhchem`/`hyperref`/`cleveref`），并把 `natbib`→`numbers`、`mhchem`→`version=4` 作为默认选项；类文件 `\RequirePackage` 仍计入可用宏包。
3. **模板元数据审计**：`template_compliance` 逐项报告 `documentclass`/`begin/end document`/`maketitle`/`title`/`author`/`bibliographystyle`/`.bib` 是否存在；缺 `\author` 等只报告不编造；`\bibliography` 缺 `\bibliographystyle` 时补 `plain`。
4. **引擎日志真正落到 `file:line`**：所有引擎加 `-file-line-error`，不再用 `-halt-on-error`；解析 `./sections/a.tex:5: ...` 行并去重；`LaTeX Warning: Reference/Citation ... undefined`、`! Undefined control sequence`、缺宏包文件、缺字体、孤立 `\item` 都映射为稳定错误码。
5. **自适应 bibtex**：主机引擎先跑第一遍，只有 `.aux` 同时含 `\bibdata` 与 `\citation` 才跑 `bibtex`，再按日志里的 `rerun`/未解析引用决定是否补两遍。`latexmk`/`tectonic` 仍一次调用。
6. **引擎选择**：检测到 CJK 文本或 `ctex`/`xeCJK`/`fontspec` 时自动切 `-xelatex`；`kpsewhich` 缓存解析已安装的 `.cls`/`.bst`，避免把系统模板误报为缺失。
7. **可复现增强**：`reproducibility_manifest` 新增 `engine_version`、`packages`（每个已加载宏包的 `\ProvidesPackage` 版本串）与 `fonts_in_log`。
8. **残留行动清单**：`next_actions.json` 为每个残留阻塞项给出定位、修复建议与近似键候选（只建议，不自动改）；`cross_references.json` 增加 `ref_candidates`/`cite_candidates`。
9. **完整性账本**：`completeness` 汇总发现/修复/残留、警告数、PDF、回合数、修复种类；`task_checklist` 把 `task.md` 的显式要求映射到证据（不满足只列缺口，不再作为阻塞错误）。
10. **鲁棒性**：修掉 Python 3.8 上 `write_text(newline=)` 崩溃；引擎输出按字节读取再解码，非 UTF-8 源码不再让整个管线崩溃；空目录/坏 `case.json`/缺声明材料都写出 `result.json`。

## 调用

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --input /input --work /app/work --output /app/output
```

自检（自带临时夹具，无 TeX 引擎也可跑）：

```bash
python3 /skills/weekly-skill/scripts/selftest.py
```

## 限制

- 无引擎时只做静态判定，`status` 不高于 `partial`，绝不伪造 PDF。
- 只做语义安全的机械修复：不改公式、不改表格数值、不猜引用键、不编造成员/作者/数字。
- `\bibliographystyle{plain}` 只是让 BibTeX 可运行的兜底；模板要求专属 `.bst` 时以模板为准，`template_compliance` 会如实列出。
