合成示例，不是平台固定案例，也不是正式答案。

从技能目录执行：

```bash
python3 scripts/run.py \
  --input examples/synthetic \
  --work /tmp/latex-compile-loop-work \
  --output /tmp/latex-compile-loop-out
```

本目录故意留下：缺 `\end{document}`、表格少一格、`equation` 里的 `&`、浮动体外的 `\caption`、题面要求但稿件里没有的 Methods、被引条目缺 DOI。
