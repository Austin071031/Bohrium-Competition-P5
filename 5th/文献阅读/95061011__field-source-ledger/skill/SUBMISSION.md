# SUBMISSION

## 好任务

多篇论文即使研究同一问题，格子里的数字也必须来自它标注的那一篇。字段对不齐或取值串篇，比较表就不能复核。

## 好作品

`field-source-ledger` 读取 `/input/comparison-workorder.json` 和真实语料，按统一字段抽出比较矩阵。每个已报告单元格保留 `source_document_id`、`paragraph_id` 和原文引文。运行：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

输出是 `/app/output/result.json`。

## 好效果

合成示例里 DOC-A 的结论保留 `92%`，DOC-C 的预算保持 unreported，且不做跨染料合并。这是本地合成自检，不是平台分数。
