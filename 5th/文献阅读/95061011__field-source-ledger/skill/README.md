# field-source-ledger

上游数据真实性方向：从真实论文按统一字段抽取比较矩阵。每个已报告单元格必须带 `source_document_id`、`paragraph_id` 和原文引文，取值必须是该段原文的子串。未报告字段保持未报告，不做跨论文定量合并。

运行：

```bash
python3 scripts/run.py
python3 scripts/selfcheck.py
```

合成示例见 `examples/synthetic/`，不是正式评测案例。
