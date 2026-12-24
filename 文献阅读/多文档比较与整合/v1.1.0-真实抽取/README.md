# field-source-ledger

上游数据真实性方向：从真实论文按统一字段抽取比较矩阵。先读带标签的行，没有标签时再读章节标题和含线索的原句。每个已报告单元格必须带 `source_document_id`、`paragraph_id` 和原文引文，取值必须是该段原文的子串。PDF 定位保留页码。填完矩阵后检查 task、metric、units、material、pollutant、budget 是否可比，不可比条件保留，不做跨论文定量合并。

相对 175846，研究者不用再把无标签论文里的结论句手工填进比较表。

运行：

```bash
python3 scripts/run.py
python3 scripts/selfcheck.py
```

合成示例见 `examples/synthetic/`，不是正式评测案例。
