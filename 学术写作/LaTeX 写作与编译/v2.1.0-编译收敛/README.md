# LaTeX 编译闭环 2.1.0

父版本 `v2.0.0-编译闭环`（attempt `162721`，63.6667）。本版仍是同一条命令：全树诊断、有界修复、编译核验、契约预填。

新增的是编译回合和题面覆盖，不是另一道题：

- 有 `\bibliography` 时，记录并执行 `pdflatex` → `bibtex` → `pdflatex` → `pdflatex`。`latexmk` / `tectonic` 仍各跑一次，因为它们自己完成这个循环。没有 `-halt-on-error`，第一遍才能写下 aux。机器上没有 bibtex/biber 时，该回合记为未跑，不伪造 `.bbl`。
- `task.md` 里写明的必填章节和必填命令逐条核对，缺的留下 `file:line`，不补写正文。
- `equation` 里的 `&`、没有 `\right` 的 `\left`、浮动体外的 `\caption`、标题前的 `\label` 各自有错误码。

`examples/synthetic/` 是合成示例。无 TeX 引擎时 `status` 保持 `partial`。
