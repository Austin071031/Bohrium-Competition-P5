# LaTeX 编译闭环 2.1.0

答「学术写作 / LaTeX 写作与编译」（`product-arena-07-865de7e4`）。父版本 `v2.0.0-编译闭环`，attempt `162721`，63.6667。

## 好任务

题面要的是同一份源码树：编译得通、改得对、交得可用、复现得了。上一版已经能按文件和行号给出根因，并只做不改文意的修复。它的编译计划在有参考文献时只跑两遍 pdflatex，不跑 bibtex，引用编号不会收敛。题面点名的章节和命令也没有逐条对着 `task.md` 核对。

## 好作品

一条命令：

```bash
python3 /skills/weekly-skill/scripts/run.py --input /input --work /app/work --output /app/output
```

有 `\bibliography` 时配方是 `pdflatex`、`bibtex`、`pdflatex`、`pdflatex`，写在 `compile.recipe`。`latexmk` 和 `tectonic` 各跑一次。没有引擎就不声称 PDF，`status` 为 `partial`。`result.json` 含 `case_id` 和 `output_contract` 的全部字段。

必填项只读 `task.md` 里的 Required sections / 必填章节、Required commands / 必填命令。公式里的 `&`、未配对的 `\left`、浮动体外的标题只报告，不改写公式。

## 好效果

`examples/synthetic/` 是合成示例，不是平台案例。自检 `scripts/selftest.py` 断言：缺 Methods、equation 里的 `&`、未配对 `\left`、浮动体外标题、标题前标签，以及 bibtex 在配方的第二步。同一输入跑两次，`result.json` 逐字节相同。

## 提交登记

| 项 | 值 |
| --- | --- |
| Attempt ID | `163899` |
| 状态 | 已提交，排队中（`score` 0 不是终分） |
| 提交时间（北京时间） | 2026-12-15 14:35 |
| 包 | `bundle-clean.zip`，sha256 `670d019c67ee566ecebc470b8ac45b35a02476ec493f23023a29e7296952c83c`，47795 字节，27 条 |
| 查询命令 | `playground status --attempt-id 163899 --json` |
